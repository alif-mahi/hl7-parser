"""
HL7 SIU S12 Appointment Parser

A robust Python parser for HL7 SIU S12 messages that converts legacy healthcare
scheduling data into structured JSON appointments.

This package provides:
- HL7Parser: Main parser class for SIU S12 messages
- Data models: Appointment, Patient, Provider classes
- Custom exceptions: Detailed error handling
- CLI interface: Command-line parsing tool
"""

from .parser import HL7Parser
from .models import Appointment, Patient, Provider
from .exceptions import (
    HL7ParsingError,
    ValidationError,
    SegmentNotFoundError,
    FieldNotFoundError,
    ComponentNotFoundError,
    TimestampFormatError,
    FileParsingError,
    MultipleMessageError
)

__version__ = "1.0.0"
__author__ = "Alif Jawad Mahi"
__email__ = "mahi.alifjawad@gmail.com"

__all__ = [
    # Main parser
    'HL7Parser',
    
    # Data models
    'Appointment',
    'Patient',
    'Provider',
    
    # Exceptions
    'HL7ParsingError',
    'ValidationError',
    'SegmentNotFoundError',
    'FieldNotFoundError',
    'ComponentNotFoundError',
    'TimestampFormatError',
    'FileParsingError',
    'MultipleMessageError',
]