"""
Utility functions for HL7 parsing, normalization, and data transformation.

This module provides reusable helper functions for common HL7 parsing tasks
including timestamp normalization, field extraction, name parsing, and data
formatting. All functions are designed to be pure (no side effects) and
handle edge cases gracefully.

Key functions:
- normalize_hl7_datetime: Convert HL7 timestamps to ISO 8601
- parse_hl7_name: Extract components from HL7 name fields
- safe_get_field: Safely extract fields from HL7 segments
- safe_get_component: Safely extract components from HL7 fields
"""

import re
from datetime import datetime
from typing import Optional, Tuple, List, Dict
from .exceptions import TimestampFormatError


# HL7 timestamp patterns for validation and parsing
HL7_TIMESTAMP_PATTERNS = {
    "full": r"^\d{14}$",                     # YYYYMMDDHHMMSS
    "datetime_no_seconds": r"^\d{12}$",      # YYYYMMDDHHMM
    "date_only": r"^\d{8}$",                 # YYYYMMDD
    "year_month": r"^\d{6}$",                # YYYYMM
    "year_only": r"^\d{4}$",                 # YYYY
    "with_timezone": r"^\d{14}[+-]\d{4}$",   # YYYYMMDDHHMMSS±ZZZZ
}


def normalize_hl7_datetime(hl7_timestamp: Optional[str]) -> Optional[str]:
    """
    Convert HL7 timestamp to ISO 8601 format.
    
    HL7 supports various timestamp formats with different precision levels.
    This function handles all common formats and returns a complete ISO 8601
    datetime string with UTC timezone indicator (Z).
    
    Supported HL7 formats:
    - YYYYMMDDHHMMSS[±ZZZZ]  (full datetime with optional timezone)
    - YYYYMMDDHHMM           (datetime without seconds)
    - YYYYMMDD               (date only)
    - YYYYMM                 (year and month)
    - YYYY                   (year only)
    
    Args:
        hl7_timestamp: Raw HL7 timestamp string
        
    Returns:
        ISO 8601 formatted datetime string with UTC timezone (YYYY-MM-DDTHH:MM:SSZ),
        or None if input is empty/whitespace
        
    Raises:
        TimestampFormatError: If timestamp cannot be parsed or contains invalid components
        
    Example:
        >>> normalize_hl7_datetime("20250502131530")
        '2025-05-02T13:15:30Z'
        >>> normalize_hl7_datetime("20250502")
        '2025-05-02T00:00:00Z'
    """
    if not hl7_timestamp or hl7_timestamp.strip() == "":
        return None
    
    timestamp = hl7_timestamp.strip()
    
    # Remove timezone offset if present (we'll normalize to UTC)
    # HL7 timezone format: ±ZZZZ (e.g., +0500, -0800)
    timezone_match = re.search(r'([+-]\d{4})$', timestamp)
    if timezone_match:
        # For now, we strip timezone and treat as UTC
        # In a production system, we would want to convert timezones
        timestamp = timestamp[:-5]  # Remove timezone suffix
    
    # Validate basic format - must start with 4+ digits
    if not re.match(r'^\d{4}', timestamp):
        raise TimestampFormatError(
            invalid_timestamp=hl7_timestamp,
            expected_formats=list(HL7_TIMESTAMP_PATTERNS.keys())
        )
    
    # Parse components using regex
    # Pattern captures year, month, day, hour, minute, second groups
    # Enforce strict matching to end of string to catch invalid suffixes
    match = re.match(r'^(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?(\d{2})?$', timestamp)
    
    if not match:
        raise TimestampFormatError(
            invalid_timestamp=hl7_timestamp,
            expected_formats=list(HL7_TIMESTAMP_PATTERNS.keys())
        )
    
    # Extract components with defaults for missing parts
    groups = match.groups()
    year = groups[0]
    
    # Default missing components to minimal values
    month = groups[1] or "01"
    day = groups[2] or "01"
    hour = groups[3] or "00"
    minute = groups[4] or "00"
    second = groups[5] or "00"
    
    # Validate date components are valid
    try:
        # Create datetime object to validate components
        dt = datetime(
            year=int(year),
            month=int(month),
            day=int(day),
            hour=int(hour),
            minute=int(minute),
            second=int(second)
        )
    except ValueError as e:
        # Provide specific error message for invalid date
        error_msg = f"Invalid date components: {str(e)}"
        raise TimestampFormatError(
            invalid_timestamp=hl7_timestamp,
            expected_formats=list(HL7_TIMESTAMP_PATTERNS.keys()),
            segment=None,
            field_index=None,
            details=error_msg
        ) from e
    
    # Return ISO 8601 format with UTC indicator
    return dt.isoformat() + "Z"


def parse_hl7_name(xcn_field: Optional[str], component_separator: str = '^') -> Tuple[Optional[str], Optional[str]]:
    """
    Parse an HL7 name field (XPN format) into first and last name components.
    
    Standard XPN format: FamilyName^GivenName^MiddleName...
    
    Args:
        xcn_field: Raw HL7 field string
        component_separator: Delimiter for components (default '^')
        
    Returns:
        Tuple of (first_name, last_name). Either or both may be None.
    """
    if not xcn_field or not isinstance(xcn_field, str):
        return None, None
    
    components = xcn_field.split(component_separator)
    
    # Extract last name (Family Name) - component 0
    last_name = components[0].strip() if len(components) > 0 and components[0].strip() else None
    
    # Extract first name (Given Name) - component 1
    first_name = components[1].strip() if len(components) > 1 and components[1].strip() else None
    
    return first_name, last_name


def looks_like_timestamp(value: str) -> bool:
    """
    Check if a string resembles an HL7 timestamp format.
    
    HL7 timestamps follow YYYYMMDD[HHmmss] format. This heuristic
    validates the minimum required structure: 8-digit date portion.
    
    Args:
        value: String to check
        
    Returns:
        True if value looks like HL7 timestamp, False otherwise
        
    Examples:
        >>> looks_like_timestamp("20110617084500")
        True
        >>> looks_like_timestamp("20110617")
        True
        >>> looks_like_timestamp("^^^20110617084500")
        False
        >>> looks_like_timestamp("ABC")
        False
    """
    if not value or not isinstance(value, str):
        return False
    
    # Need at least YYYY (4 digits)
    if len(value) < 4:
        return False
    
    # Check if starts with year-like pattern (19XX or 20XX)
    if not (value.startswith('19') or value.startswith('20')):
        return False
    
    # For timestamps less than 8 digits, just check if numeric
    if len(value) < 8:
        return value[:len(value)].isdigit()
    
    # For full timestamps, check YYYYMMDD portion
    year_month_day = value[:8]
    return year_month_day.isdigit()


def safe_get_field(segment: Optional[str], field_index: int, default: Optional[str] = None, separator: str = '|') -> Optional[str]:
    """
    Safely extract a field from an HL7 segment by index.
    
    HL7 segments are pipe-delimited strings. This function handles:
    - Missing fields (index out of bounds)
    - Empty fields (whitespace only)
    - Invalid segment format
    
    Args:
        segment: HL7 segment string (e.g., "PID|1|12345^^^HOSP^MR|...")
        field_index: 0-based field index within the segment
        default: Default value to return if field is missing or empty
        separator: Delimiter for fields (default '|')
        
    Returns:
        Field value as string, or default if field doesn't exist or is empty
        
    Example:
        >>> safe_get_field("PID|1|12345||DOE^JOHN", 2)
        '12345'
        >>> safe_get_field("PID|1", 5, "default")
        'default'
    """
    if not segment or not isinstance(segment, str):
        return default
    
    # Split segment by HL7 field delimiter
    fields = segment.split(separator)
    
    # Check if field index exists
    if field_index >= len(fields):
        return default
    
    # Get field value and check if it's non-empty
    value = fields[field_index]
    if not value or value.strip() == "":
        return default
    
    return value


def safe_get_component(field: Optional[str], component_index: int, default: Optional[str] = None, separator: str = '^') -> Optional[str]:
    """
    Safely extract a component from an HL7 composite field.
    
    HL7 composite fields use '^' as component delimiter (default). This function handles:
    - Missing components (index out of bounds)
    - Empty components (whitespace only)
    - None or empty field input
    
    Args:
        field: HL7 composite field string (e.g., "12345^^^HOSP^MR")
        component_index: 0-based component index within the field
        default: Default value to return if component is missing or empty
        separator: Delimiter for components (default '^')
        
    Returns:
        Component value as string, or default if component doesn't exist or is empty
        
    Example:
        >>> safe_get_component("12345^^^HOSP^MR", 0)
        '12345'
        >>> safe_get_component("12345^^^HOSP^MR", 3)
        'HOSP'
    """
    if not field or not isinstance(field, str):
        return default
    
    # Split field by HL7 component delimiter
    components = field.split(separator)
    
    # Check if component index exists
    if component_index >= len(components):
        return default
    
    # Get component value and check if it's non-empty
    value = components[component_index]
    if not value or value.strip() == "":
        return default
    
    return value


def build_provider_name(
    last_name: Optional[str],
    first_name: Optional[str],
    prefix: Optional[str]
) -> Optional[str]:
    """
    Build a properly formatted provider name from HL7 components.
    
    Args:
        last_name: Provider's last name (Family Name)
        first_name: Provider's first name (Given Name)
        prefix: Professional title prefix (e.g., "Dr.", "Prof.")
        
    Returns:
        Formatted provider name string, or None if no name components available
    """
    name_parts = []
    
    # Add prefix if present
    if prefix and prefix.strip():
        name_parts.append(prefix.strip())
    
    # Add first name if present
    if first_name and first_name.strip():
        name_parts.append(first_name.strip())
    
    # Add last name if present
    if last_name and last_name.strip():
        name_parts.append(last_name.strip())
    
    # Return formatted name if we have any parts
    return " ".join(name_parts) if name_parts else None


def parse_phone_number(phone_field: Optional[str]) -> Optional[str]:
    """
    Parse and format HL7 phone number field.
    
    HL7 phone format typically uses component delimiter '^' with structure:
    [area code]^[local number]^[extension]^[use code]^[equipment type]^...
    
    This function extracts the most common components and formats them
    for display in North American format: (XXX) XXX-XXXX
    
    Args:
        phone_field: Raw HL7 phone field string
        
    Returns:
        Formatted phone number string, or None if no valid phone data
        
    Example:
        >>> parse_phone_number("415^5551234^^^")
        '(415) 555-1234'
    """
    if not phone_field or phone_field.strip() == "":
        return None
    
    components = phone_field.split('^')
    
    # Extract area code and local number (most common components)
    area_code = components[0].strip() if len(components) > 0 else ""
    local_number = components[1].strip() if len(components) > 1 else ""
    extension = components[2].strip() if len(components) > 2 else ""
    
    # If we have both area code and local number, format nicely
    if area_code and local_number:
        # Ensure local number is at least 7 digits for formatting
        if len(local_number) >= 7:
            # Format as (XXX) XXX-XXXX
            formatted = f"({area_code}) {local_number[:3]}-{local_number[3:7]}"
            
            # Check for extension in component 2 OR embedded in local number
            if extension:
                formatted += f" x{extension}"
            elif len(local_number) > 7:
                # Add extension if present in local number (legacy handling)
                formatted += f" x{local_number[7:]}"
            return formatted
        else:
            # Simple concatenation for non-standard numbers
            return f"({area_code}) {local_number}"
    
    # Return just the local number if we have it
    elif local_number:
        return local_number
    
    # Return just the area code if that's all we have
    elif area_code:
        return area_code
    
    return None


def clean_hl7_value(value: Optional[str]) -> Optional[str]:
    """
    Clean and normalize HL7 field values.
    
    Removes surrounding whitespace and converts empty strings to None.
    Also handles HL7 escape sequences (basic implementation).
    
    Args:
        value: Raw HL7 field value
        
    Returns:
        Cleaned value, or None if value is empty/whitespace
    """
    if not value or not isinstance(value, str):
        return None
    
    # Remove surrounding whitespace
    cleaned = value.strip()
    
    # Return None for empty strings
    if cleaned == "":
        return None
    
    # Basic HL7 escape sequence handling
    # In production, we would want more comprehensive escape handling
    cleaned = cleaned.replace("\\F\\", "|")    # Field separator
    cleaned = cleaned.replace("\\S\\", "^")    # Component separator
    cleaned = cleaned.replace("\\T\\", "&")    # Subcomponent separator
    cleaned = cleaned.replace("\\R\\", "~")    # Repetition separator
    cleaned = cleaned.replace("\\E\\", "\\")   # Escape character
    cleaned = cleaned.replace("\\.br\\", "\n") # Line break
    
    return cleaned


def split_hl7_messages(content: str) -> List[str]:
    """
    Split content containing multiple HL7 messages into individual messages.
    
    Identifies message boundaries by looking for "MSH|" patterns.
    Handles various line endings and whitespace patterns.
    
    Args:
        content: String containing one or more HL7 messages
        
    Returns:
        List of individual HL7 message strings
        
    Example:
        >>> split_hl7_messages("MSH|...\rMSH|...")
        ['MSH|...', 'MSH|...']
    """
    if not content:
        return []
    
    # Normalize line endings to simplify parsing
    content = content.replace('\r\n', '\r').replace('\n', '\r')
    
    # Split by MSH segment starts (positive lookahead for "MSH|")
    # This preserves the MSH delimiter in each message
    messages = re.split(r'(?=MSH\|)', content)
    
    # Filter out empty strings, whitespace-only messages, and non-messages (e.g. comments)
    return [msg.strip() for msg in messages if msg.strip() and msg.strip().startswith('MSH')]


from typing import Iterator, TextIO

def stream_hl7_messages(file_handle: TextIO, buffer_size: int = 4096) -> Iterator[str]:
    """
    Generator that streams individual HL7 messages from a file handle.
    
    Reads the file in chunks to efficiently handle large files without loading
    the entire content into memory. Supports standard HL7 message boundaries
    (MSH segment starts).
    
    Args:
        file_handle: Open file object (text mode)
        buffer_size: Size of chunks to read (default 4KB)
        
    Yields:
        Individual HL7 message strings
    """
    buffer = ""
    
    while True:
        chunk = file_handle.read(buffer_size)
        if not chunk:
            break
            
        buffer += chunk
        
        while True:
            # Look for MSH start
            # If buffer doesn't start with MSH (e.g. initial garbage), we might skip it?
            # Standard: buffer should start with first MSH eventually.
            
            # First, clean up leading whitespace/garbage if buffer isn't starting with MSH
            stripped_start = buffer.lstrip()
            if not stripped_start:
                # Buffer is just whitespace, clear it and break inner loop to read more
                buffer = ""
                break
            
            # If we stripped something, update buffer
            if len(buffer) != len(stripped_start):
               buffer = stripped_start
               
            if not buffer.startswith("MSH|"):
                msh_idx = buffer.find("MSH|")
                if msh_idx > 0:
                    buffer = buffer[msh_idx:]
                elif msh_idx == -1:
                    # No MSH found yet, keep reading unless buffer is getting huge?
                    # For safety, if buffer is huge > 10MB and no MSH, maybe flush?
                    # For now, just break to read more
                    break
            
            # Now buffer starts with MSH|
            # MSH|... (message content) ... MSH| (next msg)
            # Find the NEXT MSH| to end current message.
            # Start search from index 4 to skip current MSH|
            next_msh_idx = buffer.find("MSH|", 4)
            
            if next_msh_idx != -1:
                # We have a complete message from 0 to next_msh_idx
                message = buffer[:next_msh_idx].strip()
                
                buffer = buffer[next_msh_idx:] # Advance buffer to next message
                if message:
                     # Normalize line endings to \r (standard HL7) before yielding
                    message = message.replace('\r\n', '\r').replace('\n', '\r')
                    yield message
            else:
                # No next MSH yet, need more data
                break
    
    final_message = buffer.strip()
    if final_message and final_message.startswith("MSH|"):
        final_message = final_message.replace('\r\n', '\r').replace('\n', '\r')
        yield final_message