"""
Custom exceptions for HL7 parsing with rich error information.

This module defines a hierarchy of exceptions for different types of parsing
errors. Each exception includes contextual information to aid debugging and
provides structured output for logging systems.

Exceptions follow this hierarchy:
HL7ParsingError (base)
├── ValidationError
├── SegmentNotFoundError
├── FieldNotFoundError
├── ComponentNotFoundError
├── TimestampFormatError
├── FileParsingError
└── MultipleMessageError
"""

from datetime import datetime, timezone
from typing import Optional, Dict, Any, List


class HL7ParsingError(Exception):
    """
    Base exception for all HL7 parsing errors.
    
    Provides rich context including the problematic segment, field, component,
    and raw value. All exceptions in this hierarchy should inherit from this
    class to ensure consistent error handling.
    
    Attributes:
        message: Human-readable error description
        segment: The HL7 segment where error occurred
        field_index: 0-based index of the field within the segment
        component_index: 0-based index of the component within the field
        raw_value: The raw value that caused the error
        timestamp: When the error occurred (UTC)
        error_type: Class name of the exception for easy filtering
    """
    
    def __init__(
        self,
        message: str,
        segment: Optional[str] = None,
        field_index: Optional[int] = None,
        component_index: Optional[int] = None,
        raw_value: Optional[str] = None
    ):
        """
        Initialize the exception with contextual information.
        
        Args:
            message: Human-readable error description
            segment: The HL7 segment where error occurred
            field_index: 0-based field index within segment
            component_index: 0-based component index within field
            raw_value: Raw value that caused the error
        """
        self.message = message
        self.segment = segment
        self.field_index = field_index
        self.component_index = component_index
        self.raw_value = raw_value
        self.timestamp = datetime.now(timezone.utc)
        self.error_type = self.__class__.__name__
        
        # Build informative error message with all available context
        error_parts = [f"{self.error_type}: {message}"]
        
        if segment:
            # Truncate long segments for readability while preserving key info
            segment_display = segment
            if len(segment) > 100:
                # Keep segment type and first part of content
                segment_type = segment[:3]
                segment_preview = segment[3:100]
                segment_display = f"{segment_type}{segment_preview}..."
            error_parts.append(f"Segment: {segment_display}")
        
        if field_index is not None:
            # Convert 0-based to 1-based for HL7 convention display
            if isinstance(field_index, int):
                hl7_field_num = field_index + 1
            else:
                hl7_field_num = field_index
                
            field_info = f"HL7 Field: {hl7_field_num}"
            
            if component_index is not None:
                # Components are also 1-based in HL7
                hl7_comp_num = component_index + 1
                field_info += f".{hl7_comp_num}"
            
            error_parts.append(field_info)
        
        if raw_value:
            # Show raw value, truncated if too long
            value_display = raw_value if len(raw_value) <= 50 else f"{raw_value[:50]}..."
            error_parts.append(f"Raw value: '{value_display}'")
        
        # Join all parts with separator for readability
        super().__init__(" | ".join(error_parts))
    
    def to_dict(self) -> Dict[str, Any]:
        """
        Convert exception to dictionary for structured logging or JSON output.
        
        Returns:
            Dictionary containing all error details in a structured format.
            Useful for logging systems, API responses, or debugging tools.
        """
        return {
            "error_type": self.error_type,
            "message": self.message,
            "segment": self.segment,
            "field_index": self.field_index,
            "component_index": self.component_index,
            "raw_value": self.raw_value,
            "timestamp": self.timestamp.isoformat()
        }
    
    def __str__(self) -> str:
        """Return string representation with all context."""
        return super().__str__()


class ValidationError(HL7ParsingError):
    """
    Raised when message validation fails.
    
    Used for message-level validation errors such as incorrect message type,
    missing required segments, or schema violations.
    """
    
    def __init__(
        self,
        message: str,
        message_type: Optional[str] = None,
        actual_type: Optional[str] = None,
        message_control_id: Optional[str] = None
    ):
        """
        Initialize validation error.
        
        Args:
            message: Error description
            message_type: Expected message type (e.g., "SIU^S12")
            actual_type: Actual message type received
            message_control_id: MSH-10 value for message identification
        """
        self.expected_message_type = message_type
        self.actual_message_type = actual_type
        self.message_control_id = message_control_id
        
        # Build specific message with comparison if both types are provided
        full_message = message
        if message_type and actual_type:
            full_message = f"{message}. Expected '{message_type}', got '{actual_type}'"
        elif message_type:
            full_message = f"{message}. Expected message type: '{message_type}'"
        
        # Add message control ID for traceability if available
        if message_control_id:
            full_message += f" (Message Control ID: {message_control_id})"
        
        super().__init__(full_message)


class SegmentNotFoundError(HL7ParsingError):
    """
    Raised when a required segment is not found in the message.
    
    Used when a segment expected by the parsing logic is missing from the
    HL7 message. Provides information about what segments were available.
    """
    
    def __init__(
        self,
        segment_type: str,
        message_control_id: Optional[str] = None,
        available_segments: Optional[List[str]] = None
    ):
        """
        Initialize segment not found error.
        
        Args:
            segment_type: Type of segment that was not found (e.g., "SCH", "PID")
            message_control_id: MSH-10 value for message identification
            available_segments: List of segments that were found in the message
        """
        self.segment_type = segment_type
        self.message_control_id = message_control_id
        self.available_segments = available_segments or []
        
        # Build error message
        message = f"Required segment '{segment_type}' not found"
        
        if message_control_id:
            message += f" in message {message_control_id}"
        
        # Provide helpful hint about what segments were available
        if self.available_segments:
            # Extract unique segment types from available segments
            segment_types = sorted(set([seg[:3] for seg in self.available_segments if len(seg) >= 3]))
            if segment_types:
                message += f". Available segments: {', '.join(segment_types)}"
        
        super().__init__(message)


class FieldNotFoundError(HL7ParsingError):
    """
    Raised when a required field within a segment is not found or is empty.
    
    Used when a specific field index within a segment is missing or contains
    no data, but the field is required by the parsing logic.
    """
    
    def __init__(
        self,
        segment_type: str,
        field_index: int,
        hl7_field_number: Optional[int] = None,
        segment_content: Optional[str] = None
    ):
        """
        Initialize field not found error.
        
        Args:
            segment_type: Type of segment containing the field
            field_index: 0-based index of the missing field
            hl7_field_number: 1-based HL7 field number (defaults to field_index + 1)
            segment_content: Full content of the segment for debugging
        """
        self.segment_type = segment_type
        self.field_index = field_index
        self.hl7_field_number = hl7_field_number or (field_index + 1)
        self.segment_content = segment_content
        
        message = (f"Required field {self.hl7_field_number} "
                  f"in segment {segment_type} not found or empty")
        
        super().__init__(
            message=message,
            segment=segment_content,
            field_index=field_index
        )


class ComponentNotFoundError(HL7ParsingError):
    """
    Raised when a required component within a field is not found.
    
    Used when a specific component within a composite field (separated by '^')
    is missing or empty, but is required by the parsing logic.
    """
    
    def __init__(
        self,
        segment_type: str,
        field_index: int,
        component_index: int,
        field_content: Optional[str] = None
    ):
        """
        Initialize component not found error.
        
        Args:
            segment_type: Type of segment containing the field
            field_index: 0-based index of the field within segment
            component_index: 0-based index of the component within field
            field_content: Full content of the field for debugging
        """
        self.segment_type = segment_type
        self.field_index = field_index
        self.component_index = component_index
        self.field_content = field_content
        
        # Convert to HL7 1-based numbering for user-friendly display
        hl7_field_num = field_index + 1
        hl7_comp_num = component_index + 1
        
        message = (f"Required component {hl7_comp_num} in field {hl7_field_num} "
                  f"of segment {segment_type} not found")
        
        super().__init__(
            message=message,
            field_index=field_index,
            component_index=component_index,
            raw_value=field_content
        )


class TimestampFormatError(HL7ParsingError):
    """
    Raised when an HL7 timestamp cannot be normalized to ISO 8601 format.
    
    Used for datetime parsing errors. Includes the invalid timestamp and
    expected format patterns to help users correct their data.
    """
    
    def __init__(
        self,
        invalid_timestamp: str,
        expected_formats: Optional[List[str]] = None,
        segment: Optional[str] = None,
        field_index: Optional[int] = None,
        details: Optional[str] = None
    ):
        """
        Initialize timestamp format error.
        
        Args:
            invalid_timestamp: The timestamp string that failed parsing
            expected_formats: List of acceptable HL7 timestamp formats
            segment: Segment containing the timestamp
            field_index: Field index within the segment
        """
        self.invalid_timestamp = invalid_timestamp
        self.expected_formats = expected_formats or [
            "YYYYMMDDHHMMSS",    # Full datetime with seconds
            "YYYYMMDDHHMM",      # Datetime without seconds
            "YYYYMMDD",          # Date only
            "YYYYMM",            # Year and month
            "YYYY"               # Year only
        ]
        
        message = f"Invalid timestamp format: '{invalid_timestamp}'"
        
        if self.expected_formats:
            formats_str = ", ".join(self.expected_formats)
            message += f". Expected formats: {formats_str}"
        
        if details:
            message += f". {details}"
        
        super().__init__(
            message=message,
            segment=segment,
            field_index=field_index,
            raw_value=invalid_timestamp
        )


class FileParsingError(HL7ParsingError):
    """
    Raised when file-level parsing operations fail.
    
    Used for errors related to file I/O, encoding, or multi-message file
    processing issues.
    """
    
    def __init__(
        self,
        file_path: str,
        error: str,
        line_number: Optional[int] = None
    ):
        """
        Initialize file parsing error.
        
        Args:
            file_path: Path to the file that failed to parse
            error: Description of what went wrong
            line_number: Line number where error occurred (if applicable)
        """
        self.file_path = file_path
        self.line_number = line_number
        
        message = f"Failed to parse file '{file_path}': {error}"
        if line_number:
            message += f" at line {line_number}"
        
        super().__init__(message)


class MultipleMessageError(HL7ParsingError):
    """
    Raised when multiple messages in a file fail to parse.
    
    Used in batch processing scenarios where some messages succeed and
    others fail. Aggregates individual errors for comprehensive reporting.
    """
    
    def __init__(
        self,
        errors: List[HL7ParsingError],
        total_messages: int
    ):
        """
        Initialize multiple message error.
        
        Args:
            errors: List of individual parsing errors
            total_messages: Total number of messages processed
        """
        self.errors = errors
        self.total_messages = total_messages
        self.successful_messages = total_messages - len(errors)
        
        # Build summary message
        message = (f"Failed to parse {len(errors)} out of {total_messages} messages. "
                  f"Successful: {self.successful_messages}, Failed: {len(errors)}")
        
        # Include preview of first few errors
        if errors:
            error_previews = []
            for i, err in enumerate(errors[:3], 1):
                error_previews.append(f"{i}. {str(err)}")
            
            if len(errors) > 3:
                error_previews.append(f"... and {len(errors) - 3} more errors")
            
            message += f"\nFirst errors:\n" + "\n".join(error_previews)
        
        super().__init__(message)