"""
Unit tests for HL7Parser class and core parsing logic.

Tests cover:
- Basic SIU S12 message parsing
- Edge cases and error conditions
- Strict vs. lenient parsing modes
- Multi-message file parsing
- Field extraction correctness
"""

import pytest
from pathlib import Path
import tempfile
import json

from src.parser import HL7Parser
from src.models import Appointment, Patient, Provider
from src.exceptions import (
    ValidationError,
    SegmentNotFoundError,
    FieldNotFoundError,
    TimestampFormatError,
    FileParsingError,
    HL7ParsingError,
)


class TestHL7Parser:
    """Test suite for HL7Parser class."""
    
    @pytest.fixture
    def valid_siu_s12_message(self) -> str:
        """Fixture providing a valid SIU S12 message."""
        return (
            "MSH|^~\\&|SCHED|MAIN_HOSPITAL|||202501101430||SIU^S12|MSG001|P|2.5\r"
            "SCH||123456^^^HOSPITAL^APPT|NEW|||202505021300||60|MIN|^CONSULTATION\r"
            "PID|1||P12345^^^HOSPITAL^MR|P12345|DOE^JOHN||19850210|M\r"
            "PV1|1|O|CLINIC A||||D67890^SMITH^JANE^^^DR"
        )
    
    @pytest.fixture
    def parser(self) -> HL7Parser:
        """Fixture providing a default parser instance."""
        return HL7Parser(strict_mode=False)
    
    @pytest.fixture
    def strict_parser(self) -> HL7Parser:
        """Fixture providing a strict mode parser instance."""
        return HL7Parser(strict_mode=True)
    
    def test_parse_valid_message(self, parser: HL7Parser, valid_siu_s12_message: str):
        """Test parsing a valid SIU S12 message."""
        appointment = parser.parse_message(valid_siu_s12_message)
        
        # Verify core appointment data
        assert appointment.appointment_id == "123456"
        assert appointment.appointment_datetime == "2025-05-02T13:00:00Z"
        assert appointment.reason == "CONSULTATION"
        assert appointment.location == "CLINIC A"
        
        # Verify patient data
        assert appointment.patient is not None
        assert appointment.patient.id == "P12345"
        assert appointment.patient.first_name == "JOHN"
        assert appointment.patient.last_name == "DOE"
        assert appointment.patient.dob == "1985-02-10T00:00:00Z"
        assert appointment.patient.gender == "M"
        
        # Verify provider data
        assert appointment.provider is not None
        assert appointment.provider.id == "D67890"
        assert appointment.provider.name == "DR JANE SMITH"
        
        # Verify metadata
        assert appointment.message_control_id == "MSG001"
        assert appointment.message_type == "SIU^S12"
        assert appointment.parsed_timestamp is not None
    
    def test_parse_message_wrong_type(self, parser: HL7Parser):
        """Test parsing a non-SIU S12 message."""
        invalid_message = (
            "MSH|^~\\&|SCHED|HOSPITAL|||202501101430||ADT^A01|MSG001|P|2.5\r"
            "SCH||123456|NEW|||202505021300\r"
            "PID|1||||DOE^JOHN"
        )
        
        with pytest.raises(ValidationError) as exc_info:
            parser.parse_message(invalid_message)
        
        assert "SIU^S12" in str(exc_info.value)
        assert "ADT^A01" in str(exc_info.value)
    
    def test_parse_message_missing_segments_non_strict(self, parser: HL7Parser):
        """Test parsing message with missing segments in non-strict mode."""
        message_without_pid = (
            "MSH|^~\\&|SCHED|HOSPITAL|||202501101430||SIU^S12|MSG001|P|2.5\r"
            "SCH||123456|NEW|||202505021300"
        )
        
        appointment = parser.parse_message(message_without_pid)
        
        # Should parse successfully without PID
        assert appointment.appointment_id == "123456"
        assert appointment.patient is None
        assert appointment.patient is None
        assert len(appointment.parsing_warnings) > 0
        assert "patient information" in appointment.parsing_warnings[0]
    
    def test_parse_message_missing_segments_strict(self, strict_parser: HL7Parser):
        """Test parsing message with missing segments in strict mode."""
        message_without_pid = (
            "MSH|^~\\&|SCHED|HOSPITAL|||202501101430||SIU^S12|MSG001|P|2.5\r"
            "SCH||123456||||202505021300"
        )
        
        with pytest.raises(SegmentNotFoundError) as exc_info:
            strict_parser.parse_message(message_without_pid)
        
        assert "PID" in str(exc_info.value)
    
    def test_parse_message_missing_required_fields_strict(self, strict_parser: HL7Parser):
        """Test parsing message with missing required fields in strict mode."""
        message_no_appointment_id = (
            "MSH|^~\\&|SCHED|HOSPITAL|||202501101430||SIU^S12|MSG001|P|2.5\r"
            "SCH|||||||202505021300\r"
            "PID|1||DOE^JOHN"
        )
        
        with pytest.raises(FieldNotFoundError) as exc_info:
            strict_parser.parse_message(message_no_appointment_id)
        
        assert "SCH" in str(exc_info.value)
        assert "field" in str(exc_info.value).lower()
    
    def test_timestamp_normalization_various_formats(self, parser: HL7Parser):
        """Test parsing various HL7 timestamp formats."""
        test_cases = [
            ("20250502", "2025-05-02T00:00:00Z"),            # Date only
            ("202505021315", "2025-05-02T13:15:00Z"),        # Date + time
            ("20250502131530", "2025-05-02T13:15:30Z"),      # Full datetime
            ("2025", "2025-01-01T00:00:00Z"),                # Year only
            ("202503", "2025-03-01T00:00:00Z"),              # Year + month
            ("20250315", "2025-03-15T00:00:00Z"),            # YYYYMMDD
            ("2025031514", "2025-03-15T14:00:00Z"),          # YYYYMMDDHH
            ("202503151430", "2025-03-15T14:30:00Z"),        # YYYYMMDDHHMM
        ]
        
        for hl7_ts, expected_iso in test_cases:
            message = f"""MSH|^~\\&|SCHED|HOSPITAL|||202501101430||SIU^S12|MSG001|P|2.5
SCH||123456||||{hl7_ts}
PID|1||||DOE^JOHN"""
            message = message.replace('\n', '\r')
            
            appointment = parser.parse_message(message)
            assert appointment.appointment_datetime == expected_iso, \
                f"Failed for {hl7_ts}: expected {expected_iso}, got {appointment.appointment_datetime}"
    
    def test_invalid_timestamp_non_strict(self, parser: HL7Parser):
        """Test handling invalid timestamp in non-strict mode."""
        message = (
            "MSH|^~\\&|SCHED|HOSPITAL|||202501101430||SIU^S12|MSG001|P|2.5\r"
            "SCH||123456||||INVALID_DATE\r"
            "PID|1||||DOE^JOHN"
        )
        
        appointment = parser.parse_message(message)
        
        # Should not raise, but appointment datetime should be None
        assert appointment.appointment_datetime is None
        assert any("timestamp" in warning.lower() for warning in appointment.parsing_warnings)
    
    def test_invalid_timestamp_strict(self, strict_parser: HL7Parser):
        """Test handling invalid timestamp in strict mode."""
        message = (
            "MSH|^~\\&|SCHED|HOSPITAL|||202501101430||SIU^S12|MSG001|P|2.5\r"
            "SCH||123456||||INVALID_DATE\r"
            "PID|1||||DOE^JOHN"
        )
        
        with pytest.raises(FieldNotFoundError) as exc_info:
            strict_parser.parse_message(message)
        
        # In adaptive mode, if no valid timestamp is found in any candidate field, it raises FieldNotFoundError
        assert "Required field 6/7/11" in str(exc_info.value)
    
    def test_name_parsing_various_formats(self, parser: HL7Parser):
        """Test parsing various HL7 name field formats."""
        test_cases = [
            ("DOE^JOHN", ("JOHN", "DOE")),
            ("SMITH^JANE^MARIE", ("JANE", "SMITH")),
            ("JOHNSON", (None, "JOHNSON")),
            ("^JOHN", ("JOHN", None)),
            ("DOE^", (None, "DOE")),
            ("", (None, None)),
        ]
        
        for name_field, (expected_first, expected_last) in test_cases:
            message = f"""MSH|^~\\&|SCHED|HOSPITAL|||202501101430||SIU^S12|MSG001|P|2.5
SCH||123456||||202505021300
PID|1||||{name_field}"""
            message = message.replace('\n', '\r')
            
            appointment = parser.parse_message(message)
            assert appointment.patient.first_name == expected_first
            assert appointment.patient.last_name == expected_last
    
    def test_phone_number_parsing(self, parser: HL7Parser):
        """Test parsing and formatting HL7 phone numbers."""
        message = (
            "MSH|^~\\&|SCHED|HOSPITAL|||202501101430||SIU^S12|MSG001|P|2.5\r"
            "SCH||123456|||||202505021300\r"
            "PID|1||||DOE^JOHN||||||||415^5551234^^^"
        )
        
        appointment = parser.parse_message(message)
        
        assert appointment.patient is not None
        assert appointment.patient.phone == "(415) 555-1234"
    
    def test_provider_name_building(self, parser: HL7Parser):
        """Test building provider names from HL7 components."""
        message = (
            "MSH|^~\\&|SCHED|HOSPITAL|||202501101430||SIU^S12|MSG001|P|2.5\r"
            "SCH||123456|||||202505021300\r"
            "PID|1||||DOE^JOHN\r"
            "PV1|1|O|||||D123^SMITH^JANE^^^DR"
        )
        
        appointment = parser.parse_message(message)
        
        assert appointment.provider is not None
        assert appointment.provider.name == "DR JANE SMITH"
    
    def test_parse_file_single_message(self, parser: HL7Parser, tmp_path: Path):
        """Test parsing a file with single message."""
        hl7_content = """MSH|^~\\&|SCHED|HOSPITAL|||202501101430||SIU^S12|MSG001|P|2.5
SCH||123456|||||202505021300
PID|1||||DOE^JOHN"""
        hl7_content = hl7_content.replace('\n', '\r')
        
        file_path = tmp_path / "test.hl7"
        file_path.write_text(hl7_content, encoding='utf-8')
        
        appointments = parser.parse_file(str(file_path))
        
        assert len(appointments) == 1
        assert appointments[0].patient.last_name == "DOE"
    
    def test_parse_file_multiple_messages(self, parser: HL7Parser, tmp_path: Path):
        """Test parsing a file with multiple messages."""
        hl7_content = """MSH|^~\\&|SCHED|HOSPITAL|||202501101430||SIU^S12|MSG001|P|2.5
SCH||123456|||||202505021300
PID|1||||DOE^JOHN

MSH|^~\\&|SCHED|HOSPITAL|||202501101435||SIU^S12|MSG002|P|2.5
SCH||789012|||||202505031400
PID|1||||SMITH^JANE"""
        hl7_content = hl7_content.replace('\n', '\r')
        
        file_path = tmp_path / "test.hl7"
        file_path.write_text(hl7_content, encoding='utf-8')
        
        appointments = parser.parse_file(str(file_path))
        
        assert len(appointments) == 2
        assert appointments[0].patient.last_name == "DOE"
        assert appointments[1].patient.last_name == "SMITH"
    
    def test_parse_file_mixed_message_types(self, parser: HL7Parser, tmp_path: Path):
        """Test parsing file with mixed SIU and non-SIU messages."""
        hl7_content = """MSH|^~\\&|SCHED|HOSPITAL|||202501101430||SIU^S12|MSG001|P|2.5
SCH||123456|||||202505021300
PID|1||||DOE^JOHN

MSH|^~\\&|SCHED|HOSPITAL|||202501101435||ADT^A01|MSG002|P|2.5
EVN|A01|202501101435

MSH|^~\\&|SCHED|HOSPITAL|||202501101440||SIU^S12|MSG003|P|2.5
SCH||789012|||||202505031400
PID|1||||SMITH^JANE"""
        hl7_content = hl7_content.replace('\n', '\r')
        
        file_path = tmp_path / "test.hl7"
        file_path.write_text(hl7_content, encoding='utf-8')
        
        # In non-strict mode, non-SIU messages should be skipped
        appointments = parser.parse_file(str(file_path))
        
        assert len(appointments) == 2  # Only SIU S12 messages
        assert appointments[0].patient.last_name == "DOE"
        assert appointments[1].patient.last_name == "SMITH"
    
    def test_parse_file_nonexistent(self, parser: HL7Parser):
        """Test parsing nonexistent file."""
        with pytest.raises(FileParsingError) as exc_info:
            parser.parse_file("/nonexistent/path/file.hl7")
        
        assert "not found" in str(exc_info.value).lower()
    
    def test_appointment_to_dict_default(self, parser: HL7Parser, valid_siu_s12_message: str):
        """Test default appointment dictionary conversion."""
        appointment = parser.parse_message(valid_siu_s12_message)
        result = appointment.to_dict()
        
        # Check required structure
        assert "appointment_id" in result
        assert "appointment_datetime" in result
        assert "patient" in result
        assert "provider" in result
        assert "location" in result
        assert "reason" in result
        
        # Check patient substructure
        patient_dict = result["patient"]
        assert "id" in patient_dict
        assert "first_name" in patient_dict
        assert "last_name" in patient_dict
        assert "dob" in patient_dict
        assert "gender" in patient_dict
        
        # Check provider substructure
        provider_dict = result["provider"]
        assert "id" in provider_dict
        assert "name" in provider_dict
        
        # Metadata should not be included by default
        assert "_metadata" not in result
        assert "_validation" not in result
    
    def test_appointment_to_dict_with_metadata(self, parser: HL7Parser, valid_siu_s12_message: str):
        """Test appointment dictionary conversion with metadata."""
        appointment = parser.parse_message(valid_siu_s12_message)
        result = appointment.to_dict(include_metadata=True)
        
        # Metadata should be included
        assert "_metadata" in result
        metadata = result["_metadata"]
        
        # Check metadata contents
        assert "message_control_id" in metadata
        assert "message_type" in metadata
        assert "parsed_timestamp" in metadata
    
    def test_appointment_to_dict_with_extended(self, parser: HL7Parser, valid_siu_s12_message: str):
        """Test appointment dictionary conversion with extended fields."""
        appointment = parser.parse_message(valid_siu_s12_message)
        result = appointment.to_dict(include_extended=True)
        
        # Check extended patient fields if available
        if appointment.patient.phone:
            assert "phone" in result["patient"]
        
        # Check extended provider fields if available
        if appointment.provider and appointment.provider.department:
            assert "department" in result["provider"]
    
    def test_appointment_validation(self, parser: HL7Parser, valid_siu_s12_message: str):
        """Test appointment validation."""
        appointment = parser.parse_message(valid_siu_s12_message)
        
        # Should be valid
        is_valid = appointment.validate()
        assert is_valid is True
        assert appointment.is_valid is True
        assert len(appointment.validation_errors) == 0
        
        # Test invalid appointment
        invalid_appointment = Appointment()
        is_valid = invalid_appointment.validate()
        assert is_valid is False
        assert appointment.is_valid is True  # Previous appointment still valid
        assert len(invalid_appointment.validation_errors) > 0
    
    def test_parsing_statistics(self, parser: HL7Parser, tmp_path: Path):
        """Test parsing statistics collection."""
        # Use strict concatenation to avoid indentation issues
        hl7_content = (
            "MSH|^~\\&|SCHED|HOSPITAL|||202501101430||SIU^S12|MSG001|P|2.5\r"
            "SCH||123456|NEW|||202505021300\r"
            "PID|1||||DOE^JOHN\r\r"
            "MSH|^~\\&|SCHED|HOSPITAL|||202501101435||ADT^A01|MSG002|P|2.5\r"
            "EVN|A01|202501101435\r\r"
            "MSH|^~\\&|SCHED|HOSPITAL|||202501101440||SIU^S12|MSG003|P|2.5\r"
            "SCH||789012|NEW|||202505031400\r"
            "PID|1||||SMITH^JANE"
        )
        hl7_content = hl7_content.replace('\n', '\r')
        
        file_path = tmp_path / "test.hl7"
        file_path.write_text(hl7_content, encoding='utf-8')
        
        # Parse file
        appointments = parser.parse_file(str(file_path))
        
        # Check statistics
        stats = parser.get_parsing_stats()
        
        assert stats['messages_processed'] == 3  # All messages attempted
        assert stats['appointments_parsed'] == 2  # Only SIU messages parsed
        assert stats['errors_encountered'] == 0   # No errors in non-strict mode
    
    def test_empty_message(self, parser: HL7Parser):
        """Test parsing empty message."""
        with pytest.raises(HL7ParsingError) as exc_info:
            parser.parse_message("")
        
        assert "empty" in str(exc_info.value).lower()
    
    def test_message_without_msh(self, parser: HL7Parser):
        """Test parsing message without MSH segment."""
        with pytest.raises(HL7ParsingError) as exc_info:
            parser.parse_message("SCH||123456|NEW|||202505021300\rPID|1||||DOE^JOHN")
        
        assert "MSH" in str(exc_info.value)
    
    def test_parse_message_custom_delimiters(self, parser: HL7Parser):
        """Test parsing a message with custom delimiters (MSH-defined)."""
        # Define message with '*' as field separator and '%' as component separator
        # MSH*%~\&*... -> MSH field 1 is '%~\&'. Delimiter specified at char 3 is '*'
        # Component separator is first char of encoding characters -> '%'
        
        message = (
            "MSH*%~\\&*App*Fac*App*Fac*20250101*Sec*SIU%S12*MSG001*P*2.5\r"
            "SCH**123456****202505021300\r"
            "PID***P12345**DOE%JOHN"
        )
        # SCH structure: SCH (0) * 1 * 2(ID) * 3 * 4 * 5 * 6(Date)
        # SCH**123456****2025... -> 0:SCH, 1:"", 2:"123456", 3:"", 4:"", 5:"", 6:"2025..."
        
        # PID structure: PID (0) * 1 * 2 * 3(ID) * 4 * 5(Name)
        # PID***P12345**DOE%JOHN -> 0:PID, 1:"", 2:"", 3:"P12345", 4:"", 5:"DOE%JOHN"
        
        appointment = parser.parse_message(message)
        
        assert appointment.appointment_id == "123456"
        assert appointment.patient.id == "P12345"
        assert appointment.patient.last_name == "DOE"
        assert appointment.patient.first_name == "JOHN"