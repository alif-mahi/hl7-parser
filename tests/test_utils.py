"""
Unit tests for utility functions in the HL7 parser.

Tests cover:
- Timestamp normalization
- Name parsing
- Field and component extraction
- Phone number formatting
- HL7 value cleaning
"""

import pytest
from datetime import datetime

from src.utils import (
    normalize_hl7_datetime,
    parse_hl7_name,
    safe_get_field,
    safe_get_component,
    build_provider_name,
    parse_phone_number,
    clean_hl7_value,
    split_hl7_messages,
)
from src.exceptions import TimestampFormatError


class TestTimestampNormalization:
    """Test suite for HL7 timestamp normalization."""
    
    def test_normalize_full_datetime(self):
        """Test normalization of full datetime with seconds."""
        hl7_ts = "20250502131530"
        result = normalize_hl7_datetime(hl7_ts)
        assert result == "2025-05-02T13:15:30Z"
    
    def test_normalize_datetime_no_seconds(self):
        """Test normalization of datetime without seconds."""
        hl7_ts = "202505021315"
        result = normalize_hl7_datetime(hl7_ts)
        assert result == "2025-05-02T13:15:00Z"
    
    def test_normalize_date_only(self):
        """Test normalization of date only."""
        hl7_ts = "20250502"
        result = normalize_hl7_datetime(hl7_ts)
        assert result == "2025-05-02T00:00:00Z"
    
    def test_normalize_year_month(self):
        """Test normalization of year and month only."""
        hl7_ts = "202505"
        result = normalize_hl7_datetime(hl7_ts)
        assert result == "2025-05-01T00:00:00Z"
    
    def test_normalize_year_only(self):
        """Test normalization of year only."""
        hl7_ts = "2025"
        result = normalize_hl7_datetime(hl7_ts)
        assert result == "2025-01-01T00:00:00Z"
    
    def test_normalize_with_timezone(self):
        """Test normalization with timezone offset (should be stripped)."""
        hl7_ts = "20250502131530+0500"
        result = normalize_hl7_datetime(hl7_ts)
        assert result == "2025-05-02T13:15:30Z"
    
    def test_normalize_none_input(self):
        """Test normalization with None input."""
        result = normalize_hl7_datetime(None)
        assert result is None
    
    def test_normalize_empty_string(self):
        """Test normalization with empty string."""
        result = normalize_hl7_datetime("")
        assert result is None
    
    def test_normalize_whitespace_string(self):
        """Test normalization with whitespace-only string."""
        result = normalize_hl7_datetime("   ")
        assert result is None
    
    def test_invalid_timestamp_format(self):
        """Test invalid timestamp format raises exception."""
        hl7_ts = "2025-05-02"  # Wrong format (dashes)
        
        with pytest.raises(TimestampFormatError) as exc_info:
            normalize_hl7_datetime(hl7_ts)
        
        assert "Invalid timestamp format" in str(exc_info.value)
        assert hl7_ts in str(exc_info.value)
    
    def test_invalid_date_components(self):
        """Test invalid date components raise exception."""
        hl7_ts = "20251301"  # Month 13 is invalid
        
        with pytest.raises(TimestampFormatError) as exc_info:
            normalize_hl7_datetime(hl7_ts)
        
        assert "Invalid date components" in str(exc_info.value)
    
    def test_partial_timestamp(self):
        """Test partial timestamp with missing components."""
        hl7_ts = "2025050213"  # Missing minutes
        result = normalize_hl7_datetime(hl7_ts)
        assert result == "2025-05-02T13:00:00Z"  # Should default missing parts


class TestNameParsing:
    """Test suite for HL7 name parsing."""
    
    @pytest.mark.parametrize("name_field,expected_first,expected_last", [
        ("DOE^JOHN", "JOHN", "DOE"),
        ("SMITH^JANE^MARIE", "JANE", "SMITH"),
        ("JOHNSON", None, "JOHNSON"),
        ("^JOHN", "JOHN", None),
        ("DOE^", None, "DOE"),
        ("", None, None),
        (None, None, None),
        ("  DOE  ^  JOHN  ", "JOHN", "DOE"),  # With whitespace
        ("O'CONNOR^SEAN", "SEAN", "O'CONNOR"),
        ("VAN DER BERG^PIETER", "PIETER", "VAN DER BERG"),
    ])
    def test_parse_hl7_name(self, name_field, expected_first, expected_last):
        """Test parsing various HL7 name formats."""
        first_name, last_name = parse_hl7_name(name_field)
        assert first_name == expected_first
        assert last_name == expected_last


class TestFieldExtraction:
    """Test suite for safe field and component extraction."""
    
    def test_safe_get_field_valid(self):
        """Test extracting valid field."""
        segment = "PID|1|12345^^^HOSP^MR|DOE^JOHN||19850210|M"
        # 0: PID, 1: 1, 2: 12345..., 3: DOE^JOHN, 4: "", 5: 1985..., 6: M
        
        assert safe_get_field(segment, 0) == "PID"
        assert safe_get_field(segment, 1) == "1"
        assert safe_get_field(segment, 2) == "12345^^^HOSP^MR"
        assert safe_get_field(segment, 3) == "DOE^JOHN"
        assert safe_get_field(segment, 5) == "19850210"
        assert safe_get_field(segment, 6) == "M"
    
    def test_safe_get_field_out_of_bounds(self):
        """Test extracting field that doesn't exist."""
        segment = "PID|1|12345"
        
        # Field exists
        assert safe_get_field(segment, 0) == "PID"
        assert safe_get_field(segment, 1) == "1"
        assert safe_get_field(segment, 2) == "12345"
        
        # Field doesn't exist - should return default
        assert safe_get_field(segment, 3) is None
        assert safe_get_field(segment, 10) is None
        assert safe_get_field(segment, 10, "default") == "default"
    
    def test_safe_get_field_empty_fields(self):
        """Test extracting empty fields."""
        segment = "PID|1||DOE^JOHN|||M"
        
        # Empty fields should return None
        assert safe_get_field(segment, 2) is None  # Empty field
        assert safe_get_field(segment, 4) is None  # Empty field
        assert safe_get_field(segment, 5) is None  # Empty field
        
        # Non-empty fields should return values
        assert safe_get_field(segment, 0) == "PID"
        assert safe_get_field(segment, 6) == "M"
    
    def test_safe_get_field_invalid_input(self):
        """Test extracting with invalid input."""
        assert safe_get_field(None, 0) is None
        assert safe_get_field("", 0) is None
        assert safe_get_field("  ", 0) is None
        
        # With custom default
        assert safe_get_field(None, 0, "default") == "default"
    
    def test_safe_get_component_valid(self):
        """Test extracting valid component."""
        field = "12345^^^HOSPITAL^MR"
        
        assert safe_get_component(field, 0) == "12345"
        assert safe_get_component(field, 3) == "HOSPITAL"
        assert safe_get_component(field, 4) == "MR"
    
    def test_safe_get_component_out_of_bounds(self):
        """Test extracting component that doesn't exist."""
        field = "12345^^^HOSPITAL"
        
        # Component exists
        assert safe_get_component(field, 0) == "12345"
        assert safe_get_component(field, 3) == "HOSPITAL"
        
        # Component doesn't exist
        assert safe_get_component(field, 4) is None
        assert safe_get_component(field, 10) is None
        assert safe_get_component(field, 10, "default") == "default"
    
    def test_safe_get_component_empty_components(self):
        """Test extracting empty components."""
        field = "12345^^^^MR"
        
        # Empty components should return None
        assert safe_get_component(field, 1) is None
        assert safe_get_component(field, 2) is None
        assert safe_get_component(field, 3) is None
        
        # Non-empty components should return values
        assert safe_get_component(field, 0) == "12345"
        assert safe_get_component(field, 4) == "MR"
    
    def test_safe_get_component_invalid_input(self):
        """Test extracting with invalid input."""
        assert safe_get_component(None, 0) is None
        assert safe_get_component("", 0) is None
        assert safe_get_component("  ", 0) is None
        
        # With custom default
        assert safe_get_component(None, 0, "default") == "default"


class TestProviderNameBuilding:
    """Test suite for provider name building."""
    
    @pytest.mark.parametrize("last_name,first_name,prefix,expected", [
        ("Smith", "Jane", "Dr.", "Dr. Jane Smith"),
        ("Johnson", "Bob", None, "Bob Johnson"),
        ("Williams", None, "Prof.", "Prof. Williams"),
        (None, "Mike", "Dr.", "Dr. Mike"),
        ("Davis", None, None, "Davis"),
        (None, None, "Dr.", "Dr."),
        (None, None, None, None),
        ("  Smith  ", "  Jane  ", "  Dr.  ", "Dr. Jane Smith"),  # Whitespace
    ])
    def test_build_provider_name(self, last_name, first_name, prefix, expected):
        """Test building provider names from components."""
        result = build_provider_name(last_name, first_name, prefix)
        assert result == expected


class TestPhoneNumberParsing:
    """Test suite for phone number parsing."""
    
    @pytest.mark.parametrize("phone_field,expected", [
        ("415^5551234", "(415) 555-1234"),
        ("415^5551234^123", "(415) 555-1234 x123"),  # With extension
        ("^5551234", "5551234"),  # No area code
        ("415^", "415"),  # No local number
        ("", None),  # Empty
        (None, None),  # None
        ("415^5551234^^^HOME", "(415) 555-1234"),  # Extra components
        ("415^5551234^^^CELL^PH", "(415) 555-1234"),  # Equipment type
    ])
    def test_parse_phone_number(self, phone_field, expected):
        """Test parsing various phone number formats."""
        result = parse_phone_number(phone_field)
        assert result == expected


class TestValueCleaning:
    """Test suite for HL7 value cleaning."""
    
    def test_clean_hl7_value_basic(self):
        """Test basic value cleaning."""
        assert clean_hl7_value("  value  ") == "value"
        assert clean_hl7_value("") is None
        assert clean_hl7_value("   ") is None
        assert clean_hl7_value(None) is None
    
    def test_clean_hl7_value_escape_sequences(self):
        """Test cleaning HL7 escape sequences."""
        # Field separator
        assert clean_hl7_value("field1\\F\\field2") == "field1|field2"
        # Component separator
        assert clean_hl7_value("comp1\\S\\comp2") == "comp1^comp2"
        # Subcomponent separator
        assert clean_hl7_value("sub1\\T\\sub2") == "sub1&sub2"
        # Repetition separator
        assert clean_hl7_value("rep1\\R\\rep2") == "rep1~rep2"
        # Escape character
        assert clean_hl7_value("text\\E\\more") == "text\\more"
        # Line break
        assert clean_hl7_value("line1\\.br\\line2") == "line1\nline2"
    
    def test_clean_hl7_value_mixed(self):
        """Test cleaning with mixed escape sequences."""
        result = clean_hl7_value("  Name\\S\\John\\F\\Doe  ")
        assert result == "Name^John|Doe"


class TestMessageSplitting:
    """Test suite for HL7 message splitting."""
    
    def test_split_single_message(self):
        """Test splitting single message."""
        content = "MSH|^~\\&|HOSPITAL|||20250110||SIU^S12\rPID|1||DOE^JOHN"
        messages = split_hl7_messages(content)
        
        assert len(messages) == 1
        assert messages[0] == "MSH|^~\\&|HOSPITAL|||20250110||SIU^S12\rPID|1||DOE^JOHN"
    
    def test_split_multiple_messages(self):
        """Test splitting multiple messages."""
        content = """MSH|^~\\&|HOSPITAL|||20250110||SIU^S12
PID|1||DOE^JOHN
MSH|^~\\&|HOSPITAL|||20250111||SIU^S12
PID|1||SMITH^JANE"""
        content = content.replace('\n', '\r')
        
        messages = split_hl7_messages(content)
        
        assert len(messages) == 2
        assert "DOE^JOHN" in messages[0]
        assert "SMITH^JANE" in messages[1]
    
    def test_split_messages_with_gaps(self):
        """Test splitting messages with gaps and whitespace."""
        content = """
        
        MSH|^~\\&|HOSPITAL|||20250110||SIU^S12
        PID|1||DOE^JOHN
        
        
        MSH|^~\\&|HOSPITAL|||20250111||SIU^S12
        PID|1||SMITH^JANE
        
        """
        content = content.replace('\n', '\r')
        
        messages = split_hl7_messages(content)
        
        assert len(messages) == 2
        assert "DOE^JOHN" in messages[0]
        assert "SMITH^JANE" in messages[1]
    
    def test_split_empty_content(self):
        """Test splitting empty content."""
        assert split_hl7_messages("") == []
        assert split_hl7_messages(None) == []
        assert split_hl7_messages("   \n  \r  ") == []
    
    def test_split_messages_with_comments(self):
        """Test splitting messages with comment lines."""
        content = """# This is a comment
MSH|^~\\&|HOSPITAL|||20250110||SIU^S12
PID|1||DOE^JOHN
# Another comment
MSH|^~\\&|HOSPITAL|||20250111||SIU^S12
PID|1||SMITH^JANE"""
        content = content.replace('\n', '\r')
        
        messages = split_hl7_messages(content)
        
        assert len(messages) == 2
        # Comments should be filtered out
        assert not any(msg.startswith('#') for msg in messages)
    
    def test_split_various_line_endings(self):
        """Test splitting with various line endings."""
        # Test with \r\n (Windows)
        content = "MSH|^~\\&|HOSPITAL|||20250110||SIU^S12\r\nPID|1||DOE^JOHN"
        messages = split_hl7_messages(content)
        assert len(messages) == 1
        
        # Test with \n (Unix)
        content = "MSH|^~\\&|HOSPITAL|||20250110||SIU^S12\nPID|1||DOE^JOHN"
        messages = split_hl7_messages(content)
        assert len(messages) == 1
        
        # Test with mixed
        content = "MSH|^~\\&|HOSPITAL|||20250110||SIU^S12\r\nPID|1||DOE^JOHN\nMSH|^~\\&|HOSPITAL|||20250111||SIU^S12\rPID|1||SMITH^JANE"
        messages = split_hl7_messages(content)
        assert len(messages) == 2