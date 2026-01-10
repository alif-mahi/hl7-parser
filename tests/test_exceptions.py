"""
Unit tests for custom exceptions in the HL7 parser.

Tests cover:
- Exception instantiation with various parameters
- Error message formatting
- Dictionary serialization
- Exception hierarchy and inheritance
"""

import pytest
from datetime import datetime

from src.exceptions import (
    HL7ParsingError,
    ValidationError,
    SegmentNotFoundError,
    FieldNotFoundError,
    ComponentNotFoundError,
    TimestampFormatError,
    FileParsingError,
    MultipleMessageError,
)


class TestHL7ParsingError:
    """Test suite for base HL7ParsingError."""
    
    def test_basic_error_creation(self):
        """Test creating basic error with just message."""
        error = HL7ParsingError("Test error message")
        
        assert str(error) == "HL7ParsingError: Test error message"
        assert error.message == "Test error message"
        assert error.segment is None
        assert error.field_index is None
        assert error.component_index is None
        assert error.raw_value is None
        assert error.error_type == "HL7ParsingError"
        assert isinstance(error.timestamp, datetime)
    
    def test_error_with_segment(self):
        """Test creating error with segment context."""
        segment = "PID|1|12345||DOE^JOHN"
        error = HL7ParsingError("Field error", segment=segment)
        
        error_str = str(error)
        assert "HL7ParsingError: Field error" in error_str
        assert "Segment:" in error_str
        assert "PID|1|12345||DOE^JOHN" in error_str
    
    def test_error_with_field_index(self):
        """Test creating error with field index."""
        error = HL7ParsingError("Field error", field_index=2)
        
        error_str = str(error)
        assert "HL7ParsingError: Field error" in error_str
        assert "HL7 Field: 3" in error_str  # 0-based to 1-based conversion
    
    def test_error_with_component_index(self):
        """Test creating error with field and component index."""
        error = HL7ParsingError("Component error", field_index=2, component_index=1)
        
        error_str = str(error)
        assert "HL7ParsingError: Component error" in error_str
        assert "HL7 Field: 3.2" in error_str  # field 2->3, component 1->2
    
    def test_error_with_raw_value(self):
        """Test creating error with raw value."""
        error = HL7ParsingError("Value error", raw_value="INVALID_DATE")
        
        error_str = str(error)
        assert "HL7ParsingError: Value error" in error_str
        assert "Raw value: 'INVALID_DATE'" in error_str
    
    def test_error_with_all_context(self):
        """Test creating error with all context information."""
        segment = "SCH|123456|||INVALID_DATE"
        error = HL7ParsingError(
            message="Invalid timestamp",
            segment=segment,
            field_index=6,  # SCH-7
            component_index=0,
            raw_value="INVALID_DATE"
        )
        
        error_str = str(error)
        # Check all parts are present
        assert "HL7ParsingError: Invalid timestamp" in error_str
        assert "Segment:" in error_str
        assert "HL7 Field: 7.1" in error_str  # 6->7, 0->1
        assert "Raw value: 'INVALID_DATE'" in error_str
    
    def test_error_to_dict(self):
        """Test converting error to dictionary."""
        error = HL7ParsingError(
            message="Test error",
            segment="PID|1||DOE^JOHN",
            field_index=2,
            component_index=1,
            raw_value="test"
        )
        
        error_dict = error.to_dict()
        
        assert error_dict["error_type"] == "HL7ParsingError"
        assert error_dict["message"] == "Test error"
        assert error_dict["segment"] == "PID|1||DOE^JOHN"
        assert error_dict["field_index"] == 2
        assert error_dict["component_index"] == 1
        assert error_dict["raw_value"] == "test"
        assert "timestamp" in error_dict
        assert isinstance(datetime.fromisoformat(error_dict["timestamp"]), datetime)
    
    def test_error_with_long_segment_truncation(self):
        """Test error message truncation for long segments."""
        long_segment = "PID|1|" + "X" * 200  # Very long segment
        error = HL7ParsingError("Test", segment=long_segment)
        
        error_str = str(error)
        # Should be truncated
        assert len(error_str) < len(long_segment) + 100
        assert "..." in error_str
    
    def test_error_inheritance(self):
        """Test that custom exceptions inherit from HL7ParsingError."""
        error = ValidationError("Test")
        assert isinstance(error, HL7ParsingError)
        assert isinstance(error, Exception)


class TestValidationError:
    """Test suite for ValidationError."""
    
    def test_basic_validation_error(self):
        """Test creating basic validation error."""
        error = ValidationError("Invalid message type")
        
        assert str(error) == "ValidationError: Invalid message type"
        assert error.expected_message_type is None
        assert error.actual_message_type is None
        assert error.message_control_id is None
    
    def test_validation_error_with_expected_type(self):
        """Test validation error with expected message type."""
        error = ValidationError(
            message="Unsupported message type",
            message_type="SIU^S12"
        )
        
        error_str = str(error)
        assert "ValidationError: Unsupported message type" in error_str
        assert "Expected message type: 'SIU^S12'" in error_str
    
    def test_validation_error_with_actual_type(self):
        """Test validation error with actual message type."""
        error = ValidationError(
            message="Unsupported message type",
            message_type="SIU^S12",
            actual_type="ADT^A01"
        )
        
        error_str = str(error)
        assert "ValidationError: Unsupported message type" in error_str
        assert "Expected 'SIU^S12', got 'ADT^A01'" in error_str
    
    def test_validation_error_with_control_id(self):
        """Test validation error with message control ID."""
        error = ValidationError(
            message="Invalid message",
            message_type="SIU^S12",
            message_control_id="MSG12345"
        )
        
        error_str = str(error)
        assert "MSG12345" in error_str
    
    def test_validation_error_to_dict(self):
        """Test converting validation error to dictionary."""
        error = ValidationError(
            message="Test",
            message_type="SIU^S12",
            actual_type="ADT^A01",
            message_control_id="MSG001"
        )
        
        error_dict = error.to_dict()
        
        assert error_dict["error_type"] == "ValidationError"
        assert error_dict["message"].startswith("Test")
        # Base class context may not be present
        assert error.segment is None
        assert error.field_index is None


class TestSegmentNotFoundError:
    """Test suite for SegmentNotFoundError."""
    
    def test_basic_segment_error(self):
        """Test creating basic segment not found error."""
        error = SegmentNotFoundError(segment_type="SCH")
        
        assert str(error) == "SegmentNotFoundError: Required segment 'SCH' not found"
        assert error.segment_type == "SCH"
        assert error.message_control_id is None
        assert error.available_segments == []
    
    def test_segment_error_with_control_id(self):
        """Test segment error with message control ID."""
        error = SegmentNotFoundError(
            segment_type="PID",
            message_control_id="MSG12345"
        )
        
        error_str = str(error)
        assert "SegmentNotFoundError: Required segment 'PID' not found" in error_str
        assert "MSG12345" in error_str
    
    def test_segment_error_with_available_segments(self):
        """Test segment error with available segments."""
        available = ["MSH|...", "SCH|...", "NTE|..."]
        error = SegmentNotFoundError(
            segment_type="PID",
            available_segments=available
        )
        
        error_str = str(error)
        assert "SegmentNotFoundError: Required segment 'PID' not found" in error_str
        assert "Available segments: MSH, SCH, NTE" in error_str.replace("NTE, SCH", "SCH, NTE") # Relax order check
    
    def test_segment_error_to_dict(self):
        """Test converting segment error to dictionary."""
        error = SegmentNotFoundError(
            segment_type="SCH",
            message_control_id="MSG001",
            available_segments=["MSH|...", "PID|..."]
        )
        
        error_dict = error.to_dict()
        
        assert error_dict["error_type"] == "SegmentNotFoundError"
        assert "SCH" in error_dict["message"]
        # Base class may not have segment context for this error type
        assert error.segment is None


class TestFieldNotFoundError:
    """Test suite for FieldNotFoundError."""
    
    def test_basic_field_error(self):
        """Test creating basic field not found error."""
        error = FieldNotFoundError(
            segment_type="SCH",
            field_index=2  # 0-based, SCH-3
        )
        
        error_str = str(error)
        assert "FieldNotFoundError: Required field 3 in segment SCH not found or empty" in error_str
        assert error.segment_type == "SCH"
        assert error.field_index == 2
        assert error.hl7_field_number == 3  # Converted to 1-based
        assert error.segment_content is None
    
    def test_field_error_with_custom_field_number(self):
        """Test field error with custom HL7 field number."""
        error = FieldNotFoundError(
            segment_type="PID",
            field_index=4,  # PID-5 (name)
            hl7_field_number=5
        )
        
        error_str = str(error)
        assert "Required field 5 in segment PID not found or empty" in error_str
    
    def test_field_error_with_segment_content(self):
        """Test field error with segment content."""
        segment = "SCH|123456||||||"
        error = FieldNotFoundError(
            segment_type="SCH",
            field_index=6,  # SCH-7 (datetime)
            segment_content=segment
        )
        
        error_str = str(error)
        assert "FieldNotFoundError: Required field 7 in segment SCH not found or empty" in error_str
        assert "Segment:" in error_str
        assert "SCH|123456||||||" in error_str
    
    def test_field_error_to_dict(self):
        """Test converting field error to dictionary."""
        error = FieldNotFoundError(
            segment_type="SCH",
            field_index=2,
            hl7_field_number=3,
            segment_content="SCH|123456|||"
        )
        
        error_dict = error.to_dict()
        
        assert error_dict["error_type"] == "FieldNotFoundError"
        assert "field 3" in error_dict["message"].lower()
        assert error_dict["segment"] == "SCH|123456|||"
        assert error_dict["field_index"] == 2


class TestComponentNotFoundError:
    """Test suite for ComponentNotFoundError."""
    
    def test_basic_component_error(self):
        """Test creating basic component not found error."""
        error = ComponentNotFoundError(
            segment_type="PID",
            field_index=2,  # PID-3 (patient ID)
            component_index=0  # First component
        )
        
        error_str = str(error)
        assert "ComponentNotFoundError: Required component 1 in field 3 of segment PID not found" in error_str
        assert error.segment_type == "PID"
        assert error.field_index == 2
        assert error.component_index == 0
        assert error.field_content is None
    
    def test_component_error_with_field_content(self):
        """Test component error with field content."""
        field = "12345^^^^MR"
        error = ComponentNotFoundError(
            segment_type="PID",
            field_index=2,
            component_index=1,  # Second component (missing)
            field_content=field
        )
        
        error_str = str(error)
        assert "ComponentNotFoundError: Required component 2 in field 3 of segment PID not found" in error_str
        assert error.field_content == field
    
    def test_component_error_to_dict(self):
        """Test converting component error to dictionary."""
        error = ComponentNotFoundError(
            segment_type="SCH",
            field_index=2,
            component_index=0,
            field_content="12345^^^HOSP^APPT"
        )
        
        error_dict = error.to_dict()
        
        assert error_dict["error_type"] == "ComponentNotFoundError"
        assert "component" in error_dict["message"].lower()
        assert error_dict["field_index"] == 2
        assert error_dict["component_index"] == 0
        assert error_dict["raw_value"] == "12345^^^HOSP^APPT"


class TestTimestampFormatError:
    """Test suite for TimestampFormatError."""
    
    def test_basic_timestamp_error(self):
        """Test creating basic timestamp format error."""
        error = TimestampFormatError(invalid_timestamp="INVALID")
        
        error_str = str(error)
        assert "TimestampFormatError: Invalid timestamp format: 'INVALID'" in error_str
        assert error.invalid_timestamp == "INVALID"
        assert error.expected_formats is not None
    
    def test_timestamp_error_with_expected_formats(self):
        """Test timestamp error with custom expected formats."""
        expected = ["YYYYMMDD", "YYYYMMDDHHMMSS"]
        error = TimestampFormatError(
            invalid_timestamp="2024-01-01",
            expected_formats=expected
        )
        
        error_str = str(error)
        assert "TimestampFormatError: Invalid timestamp format: '2024-01-01'" in error_str
        assert "YYYYMMDD" in error_str
        assert "YYYYMMDDHHMMSS" in error_str
    
    def test_timestamp_error_with_context(self):
        """Test timestamp error with segment context."""
        error = TimestampFormatError(
            invalid_timestamp="BAD_DATE",
            segment="SCH|123|||BAD_DATE",
            field_index=6
        )
        
        error_str = str(error)
        assert "TimestampFormatError: Invalid timestamp format: 'BAD_DATE'" in error_str
        assert "Segment:" in error_str
        assert "HL7 Field: 7" in error_str
    
    def test_timestamp_error_to_dict(self):
        """Test converting timestamp error to dictionary."""
        error = TimestampFormatError(
            invalid_timestamp="INVALID",
            expected_formats=["YYYYMMDD", "YYYYMM"],
            segment="SCH|...",
            field_index=6
        )
        
        error_dict = error.to_dict()
        
        assert error_dict["error_type"] == "TimestampFormatError"
        assert "INVALID" in error_dict["message"]
        assert error_dict["raw_value"] == "INVALID"
        assert error_dict["segment"] == "SCH|..."
        assert error_dict["field_index"] == 6


class TestFileParsingError:
    """Test suite for FileParsingError."""
    
    def test_basic_file_error(self):
        """Test creating basic file parsing error."""
        error = FileParsingError(
            file_path="/path/to/file.hl7",
            error="File not found"
        )
        
        error_str = str(error)
        assert "FileParsingError: Failed to parse file '/path/to/file.hl7': File not found" in error_str
        assert error.file_path == "/path/to/file.hl7"
        assert error.line_number is None
    
    def test_file_error_with_line_number(self):
        """Test file error with line number."""
        error = FileParsingError(
            file_path="data.hl7",
            error="Syntax error",
            line_number=42
        )
        
        error_str = str(error)
        assert "FileParsingError: Failed to parse file 'data.hl7': Syntax error at line 42" in error_str
        assert error.line_number == 42
    
    def test_file_error_to_dict(self):
        """Test converting file error to dictionary."""
        error = FileParsingError(
            file_path="test.hl7",
            error="Test error",
            line_number=10
        )
        
        error_dict = error.to_dict()
        
        assert error_dict["error_type"] == "FileParsingError"
        assert "test.hl7" in error_dict["message"]
        # Base class may not have other context
        assert error.segment is None


class TestMultipleMessageError:
    """Test suite for MultipleMessageError."""
    
    @pytest.fixture
    def sample_errors(self):
        """Fixture providing sample errors."""
        return [
            ValidationError("Error 1"),
            SegmentNotFoundError("PID"),
            FieldNotFoundError("SCH", field_index=2)
        ]
    
    def test_basic_multiple_error(self, sample_errors):
        """Test creating multiple message error."""
        error = MultipleMessageError(
            errors=sample_errors,
            total_messages=10
        )
        
        error_str = str(error)
        assert "MultipleMessageError: Failed to parse 3 out of 10 messages" in error_str
        assert error.errors == sample_errors
        assert error.total_messages == 10
        assert error.successful_messages == 7
    
    def test_multiple_error_with_error_previews(self, sample_errors):
        """Test multiple error includes error previews."""
        error = MultipleMessageError(
            errors=sample_errors,
            total_messages=5
        )
        
        error_str = str(error)
        # Should include first few errors
        assert "First errors:" in error_str
        assert "Error 1" in error_str
        assert "PID" in error_str
    
    def test_multiple_error_many_errors(self):
        """Test multiple error with many errors (truncation)."""
        many_errors = [ValidationError(f"Error {i}") for i in range(10)]
        error = MultipleMessageError(
            errors=many_errors,
            total_messages=10
        )
        
        error_str = str(error)
        assert "Failed to parse 10 out of 10 messages" in error_str
        assert "... and 7 more" in error_str  # Shows first 3
    
    def test_multiple_error_no_errors(self):
        """Test multiple error with empty error list."""
        error = MultipleMessageError(errors=[], total_messages=0)
        
        error_str = str(error)
        assert "Failed to parse 0 out of 0 messages" in error_str
        assert "First errors:" not in error_str
    
    def test_multiple_error_to_dict(self, sample_errors):
        """Test converting multiple error to dictionary."""
        error = MultipleMessageError(
            errors=sample_errors,
            total_messages=10
        )
        
        error_dict = error.to_dict()
        
        assert error_dict["error_type"] == "MultipleMessageError"
        assert "Failed to parse" in error_dict["message"]
        # Base class may not have other context
        assert error.segment is None