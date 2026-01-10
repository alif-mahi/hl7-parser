#!/usr/bin/env python3
"""
HL7 SIU S12 Parser - Command Line Interface

This module provides a command-line interface for parsing HL7 SIU S12 files
into structured JSON appointments. It handles file input, output formatting,
error handling, and provides various options for controlling parsing behavior.

The CLI supports:
- Parsing single or multiple HL7 messages in a file
- Configurable strict vs. lenient parsing modes
- JSON output with optional pretty printing
- Extended field inclusion for debugging
- Validation and metadata options
- Multiple output formats (stdout, file)
"""

import argparse
import json
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional

from src.parser import HL7Parser
from src.models import Appointment
from src.exceptions import (
    HL7ParsingError,
    ValidationError,
    SegmentNotFoundError,
    FieldNotFoundError,
    TimestampFormatError,
    FileParsingError,
)


class HL7ParserCLI:
    """
    Command Line Interface for HL7 SIU S12 Parser.
    
    Handles argument parsing, file processing, output formatting,
    and error handling for the HL7 parser.
    """
    
    def __init__(self):
        """Initialize the CLI with default settings."""
        self.parser = self._create_argument_parser()
    
    def _create_argument_parser(self) -> argparse.ArgumentParser:
        """
        Create and configure the argument parser.
        
        Returns:
            Configured ArgumentParser instance
        """
        parser = argparse.ArgumentParser(
            description='Parse HL7 SIU S12 messages into structured JSON appointments',
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog="""
Examples:
  %(prog)s data/sample.hl7                      # Basic parsing to stdout
  %(prog)s data/sample.hl7 --output appointments.json  # Save to file
  %(prog)s data/sample.hl7 --pretty            # Pretty-print JSON output
  %(prog)s data/sample.hl7 --strict            # Fail on parsing errors
  %(prog)s data/sample.hl7 --validate --include-metadata  # Full validation
  %(prog)s data/sample.hl7 --include-extended  # Include all available fields
            
Input File Format:
  - Must be plain text with .hl7 extension
  - Can contain one or more HL7 messages
  - Messages must be SIU^S12 type (others are skipped)
  - UTF-8 or Latin-1 encoding supported
            
Output Format:
  - Default: JSON array of appointment objects
  - Each appointment includes required fields per specification
  - Optional metadata and extended fields available via flags
            """
        )
        
        # Required arguments
        parser.add_argument(
            'input_file',
            type=str,
            help='Path to HL7 file (.hl7 extension expected)'
        )
        
        # Output options
        parser.add_argument(
            '--output', '-o',
            type=str,
            help='Output file path (default: print to stdout)'
        )
        
        parser.add_argument(
            '--pretty',
            action='store_true',
            help='Pretty print JSON output with indentation'
        )
        
        # Parsing mode options
        parser.add_argument(
            '--strict',
            action='store_true',
            help='Strict mode: fail on parsing errors and missing data'
        )
        
        # Feature flags
        parser.add_argument(
            '--include-metadata',
            action='store_true',
            help='Include parsing metadata and warnings in output'
        )
        
        parser.add_argument(
            '--include-extended',
            action='store_true',
            help='Include extended fields (phone, department, NPI, etc.)'
        )
        
        parser.add_argument(
            '--validate',
            action='store_true',
            help='Validate appointments and include validation results'
        )
        
        parser.add_argument(
            '--preserve-raw',
            action='store_true',
            help='Preserve raw HL7 data in metadata (future feature flag)'
        )
        
        # Debug and info options
        parser.add_argument(
            '--verbose', '-v',
            action='store_true',
            help='Verbose output: show parsing statistics and warnings'
        )
        
        parser.add_argument(
            '--debug',
            action='store_true',
            help='Debug mode: show full error tracebacks'
        )
        
        parser.add_argument(
            '--version',
            action='version',
            version='HL7 SIU S12 Parser v1.0.0'
        )
        
        return parser
    
    def validate_input_file(self, file_path: str) -> Path:
        """
        Validate the input file exists and has appropriate extension.
        
        Args:
            file_path: Path to input file
            
        Returns:
            Path object for validated file
            
        Raises:
            SystemExit: If file validation fails
        """
        input_path = Path(file_path)
        
        # Check file exists
        if not input_path.exists():
            self._error_exit(f"Error: File not found: {file_path}", 1)
        
        # Check file is readable
        if not input_path.is_file():
            self._error_exit(f"Error: Not a file: {file_path}", 1)
        
        # Warn about unexpected extensions (but don't fail)
        if not input_path.suffix.lower() == '.hl7':
            self._print_warning(f"Expected .hl7 file extension, got {input_path.suffix}")
        
        return input_path
    
    def run(self, args: List[str] = None) -> int:
        """
        Run the CLI with provided arguments.
        
        Args:
            args: Command line arguments (defaults to sys.argv[1:])
            
        Returns:
            Exit code (0 for success, non-zero for errors)
        """
        try:
            # Parse command line arguments
            parsed_args = self.parser.parse_args(args)
            
            # Validate input file
            input_path = self.validate_input_file(parsed_args.input_file)
            
            # Initialize parser with appropriate mode
            hl7_parser = HL7Parser(
                strict_mode=parsed_args.strict,
                preserve_raw=parsed_args.preserve_raw
            )
            
            # Parse the file
            appointments = self._parse_file(
                hl7_parser=hl7_parser,
                file_path=str(input_path),
                parsed_args=parsed_args
            )
            
            # Convert to JSON with requested options
            appointments_json = self._convert_to_json(
                appointments=appointments,
                parsed_args=parsed_args
            )
            
            # Output results
            self._output_results(
                json_output=appointments_json,
                output_path=parsed_args.output,
                pretty=parsed_args.pretty,
                verbose=parsed_args.verbose,
                stats=hl7_parser.get_parsing_stats()
            )
            
            return 0
            
        except SystemExit as e:
            # Re-raise argparse exit (e.g., --help, --version)
            raise e
        except Exception as e:
            self._handle_unexpected_error(e, parsed_args.debug if 'parsed_args' in locals() else False)
            return 1
    
    def _parse_file(
        self,
        hl7_parser: HL7Parser,
        file_path: str,
        parsed_args: argparse.Namespace
    ) -> List[Appointment]:
        """
        Parse HL7 file and handle errors appropriately.
        
        Args:
            hl7_parser: Initialized HL7Parser instance
            file_path: Path to HL7 file
            parsed_args: Parsed command line arguments
            
        Returns:
            List of parsed Appointment objects
            
        Raises:
            SystemExit: If parsing fails in strict mode
        """
        try:
            appointments = hl7_parser.parse_file(file_path)
            
            if not appointments:
                self._print_warning("No valid SIU S12 appointments found in file")
                return []
            
            return appointments
            
        except FileParsingError as e:
            self._error_exit(f"File parsing error: {e}", 100)
        except MultipleMessageError as e:
            if parsed_args.strict:
                self._error_exit(f"Multiple message errors: {e}", 101)
            else:
                self._print_warning(f"Some messages failed: {e}")
                # Try to continue with successful messages
                return []
        except ValidationError as e:
            self._error_exit(f"Validation error: {e}", 102)
        except SegmentNotFoundError as e:
            self._error_exit(f"Missing segment: {e}", 103)
        except FieldNotFoundError as e:
            self._error_exit(f"Missing field: {e}", 104)
        except TimestampFormatError as e:
            self._error_exit(f"Invalid timestamp: {e}", 105)
        except HL7ParsingError as e:
            self._error_exit(f"Parsing error: {e}", 110)
    
    def _convert_to_json(
        self,
        appointments: List[Appointment],
        parsed_args: argparse.Namespace
    ) -> List[Dict[str, Any]]:
        """
        Convert Appointment objects to JSON-serializable dictionaries.
        
        Args:
            appointments: List of Appointment objects
            parsed_args: Parsed command line arguments
            
        Returns:
            List of dictionaries ready for JSON serialization
        """
        appointments_json = []
        
        for appointment in appointments:
            # Validate if requested
            if parsed_args.validate:
                appointment.validate()
            
            # Convert to dictionary with requested options
            appointment_dict = appointment.to_dict(
                include_metadata=parsed_args.include_metadata,
                include_extended=parsed_args.include_extended
            )
            
            # Add validation results if requested
            if parsed_args.validate:
                appointment_dict["_validation"] = {
                    "is_valid": appointment.is_valid,
                    "errors": appointment.validation_errors
                }
            
            appointments_json.append(appointment_dict)
        
        return appointments_json
    
    def _output_results(
        self,
        json_output: List[Dict[str, Any]],
        output_path: Optional[str],
        pretty: bool,
        verbose: bool,
        stats: Dict[str, int]
    ) -> None:
        """
        Output parsing results to file or stdout.
        
        Args:
            json_output: JSON-serializable data
            output_path: Path to output file (None for stdout)
            pretty: Whether to pretty-print JSON
            verbose: Whether to show verbose output
            stats: Parsing statistics dictionary
        """
        # Format JSON
        if pretty:
            json_str = json.dumps(json_output, indent=2)
        else:
            json_str = json.dumps(json_output)
        
        # Output to file or stdout
        if output_path:
            output_file = Path(output_path)
            try:
                output_file.write_text(json_str, encoding='utf-8')
                if verbose:
                    print(f"Successfully parsed {len(json_output)} appointments", file=sys.stderr)
                    print(f"Output written to: {output_path}", file=sys.stderr)
            except IOError as e:
                self._error_exit(f"Failed to write output file: {e}", 2)
        else:
            # Output to stdout
            print(json_str)
            
            if verbose:
                # Verbose info to stderr so it doesn't interfere with JSON output
                print(f"\nParsed {len(json_output)} appointments", file=sys.stderr)
        
        # Show statistics if verbose
        if verbose:
            self._print_statistics(stats)
    
    def _print_statistics(self, stats: Dict[str, int]) -> None:
        """
        Print parsing statistics.
        
        Args:
            stats: Statistics dictionary from parser
        """
        print("\nParsing Statistics:", file=sys.stderr)
        print(f"  Messages processed:     {stats.get('messages_processed', 0)}", file=sys.stderr)
        print(f"  Appointments parsed:    {stats.get('appointments_parsed', 0)}", file=sys.stderr)
        print(f"  Warnings generated:     {stats.get('warnings_generated', 0)}", file=sys.stderr)
        print(f"  Errors encountered:     {stats.get('errors_encountered', 0)}", file=sys.stderr)
        
        if stats.get('messages_processed', 0) > 0:
            success_rate = (stats.get('appointments_parsed', 0) / 
                          stats.get('messages_processed', 1)) * 100
            print(f"  Success rate:          {success_rate:.1f}%", file=sys.stderr)
    
    def _print_warning(self, message: str) -> None:
        """Print warning message to stderr."""
        print(f"Warning: {message}", file=sys.stderr)
    
    def _error_exit(self, message: str, exit_code: int) -> None:
        """
        Print error message and exit with specified code.
        
        Args:
            message: Error message to display
            exit_code: Exit code to return
        """
        print(message, file=sys.stderr)
        sys.exit(exit_code)
    
    def _handle_unexpected_error(self, error: Exception, debug: bool) -> None:
        """
        Handle unexpected errors with optional debug output.
        
        Args:
            error: Exception that was raised
            debug: Whether to show full traceback
        """
        print(f"Unexpected error: {type(error).__name__}: {error}", file=sys.stderr)
        
        if debug:
            import traceback
            traceback.print_exc()
        
        print("\nFor help, run with --help", file=sys.stderr)


def main() -> None:
    """
    Main entry point for the CLI application.
    
    Creates and runs the HL7ParserCLI, exiting with appropriate code.
    """
    cli = HL7ParserCLI()
    exit_code = cli.run()
    sys.exit(exit_code)


if __name__ == '__main__':
    main()