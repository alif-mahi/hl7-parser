"""
Unit tests for data models in the HL7 parser.

Tests cover:
- Patient, Provider, Appointment model creation
- Validation logic
- Dictionary serialization
- Business rule enforcement
"""

import pytest
from datetime import datetime, timezone

from src.models import Patient, Provider, Appointment


class TestPatientModel:
    """Test suite for Patient model."""
    
    def test_patient_creation_default(self):
        """Test creating patient with default values."""
        patient = Patient()
        
        assert patient.id is None
        assert patient.first_name is None
        assert patient.last_name is None
        assert patient.dob is None
        assert patient.gender is None
        assert patient.phone is None
        assert patient.email is None
        assert patient.medical_record_number is None
    
    def test_patient_creation_with_values(self):
        """Test creating patient with specific values."""
        patient = Patient(
            id="P12345",
            first_name="John",
            last_name="Doe",
            dob="1985-02-10",
            gender="M",
            phone="(555) 123-4567",
            email="john.doe@example.com",
            medical_record_number="MRN12345"
        )
        
        assert patient.id == "P12345"
        assert patient.first_name == "John"
        assert patient.last_name == "Doe"
        assert patient.dob == "1985-02-10"
        assert patient.gender == "M"
        assert patient.phone == "(555) 123-4567"
        assert patient.email == "john.doe@example.com"
        assert patient.medical_record_number == "MRN12345"
    
    def test_patient_to_dict_default(self):
        """Test converting patient to dictionary (default)."""
        patient = Patient(
            id="P12345",
            first_name="John",
            last_name="Doe",
            dob="1985-02-10",
            gender="M"
        )
        
        result = patient.to_dict()
        
        assert result == {
            "id": "P12345",
            "first_name": "John",
            "last_name": "Doe",
            "dob": "1985-02-10",
            "gender": "M"
        }
        # Extended fields should not be included by default
        assert "phone" not in result
        assert "email" not in result
        assert "medical_record_number" not in result
    
    def test_patient_to_dict_with_extended(self):
        """Test converting patient to dictionary with extended fields."""
        patient = Patient(
            id="P12345",
            first_name="John",
            last_name="Doe",
            dob="1985-02-10",
            gender="M",
            phone="(555) 123-4567",
            email="john.doe@example.com",
            medical_record_number="MRN12345"
        )
        
        result = patient.to_dict(include_extended=True)
        
        assert result == {
            "id": "P12345",
            "first_name": "John",
            "last_name": "Doe",
            "dob": "1985-02-10",
            "gender": "M",
            "phone": "(555) 123-4567",
            "email": "john.doe@example.com",
            "medical_record_number": "MRN12345"
        }
    
    def test_patient_to_dict_partial_extended(self):
        """Test converting patient with only some extended fields."""
        patient = Patient(
            id="P12345",
            first_name="John",
            last_name="Doe",
            dob="1985-02-10",
            gender="M",
            phone="(555) 123-4567"
            # No email or MRN
        )
        
        result = patient.to_dict(include_extended=True)
        
        # Should include phone but not email or MRN
        assert "phone" in result
        assert result["phone"] == "(555) 123-4567"
        assert "email" not in result
        assert "medical_record_number" not in result
    
    def test_patient_has_minimal_data(self):
        """Test patient minimal data validation."""
        # Patient with ID only - should be valid
        patient1 = Patient(id="P12345")
        assert patient1.has_minimal_data() is True
        
        # Patient with name only - should be valid
        patient2 = Patient(first_name="John", last_name="Doe")
        assert patient2.has_minimal_data() is True
        
        # Patient with both ID and name - should be valid
        patient3 = Patient(id="P12345", first_name="John", last_name="Doe")
        assert patient3.has_minimal_data() is True
        
        # Patient with only first name - should be invalid
        patient4 = Patient(first_name="John")
        assert patient4.has_minimal_data() is False
        
        # Patient with only last name - should be invalid
        patient5 = Patient(last_name="Doe")
        assert patient5.has_minimal_data() is False
        
        # Patient with no data - should be invalid
        patient6 = Patient()
        assert patient6.has_minimal_data() is False
    
    def test_patient_get_full_name(self):
        """Test getting patient's full name."""
        # Full name
        patient1 = Patient(first_name="John", last_name="Doe")
        assert patient1.get_full_name() == "John Doe"
        
        # Last name only
        patient2 = Patient(last_name="Smith")
        assert patient2.get_full_name() == "Smith"
        
        # First name only
        patient3 = Patient(first_name="Jane")
        assert patient3.get_full_name() == "Jane"
        
        # No name
        patient4 = Patient()
        assert patient4.get_full_name() is None
        
        # With whitespace
        patient5 = Patient(first_name="  John  ", last_name="  Doe  ")
        assert patient5.get_full_name() == "John Doe"


class TestProviderModel:
    """Test suite for Provider model."""
    
    def test_provider_creation_default(self):
        """Test creating provider with default values."""
        provider = Provider()
        
        assert provider.id is None
        assert provider.name is None
        assert provider.department is None
        assert provider.npi_number is None
        assert provider.specialty is None
    
    def test_provider_creation_with_values(self):
        """Test creating provider with specific values."""
        provider = Provider(
            id="D67890",
            name="Dr. Jane Smith",
            department="Cardiology",
            npi_number="1234567890",
            specialty="Cardiologist"
        )
        
        assert provider.id == "D67890"
        assert provider.name == "Dr. Jane Smith"
        assert provider.department == "Cardiology"
        assert provider.npi_number == "1234567890"
        assert provider.specialty == "Cardiologist"
    
    def test_provider_to_dict_default(self):
        """Test converting provider to dictionary (default)."""
        provider = Provider(
            id="D67890",
            name="Dr. Jane Smith"
        )
        
        result = provider.to_dict()
        
        assert result == {
            "id": "D67890",
            "name": "Dr. Jane Smith"
        }
        # Extended fields should not be included by default
        assert "department" not in result
        assert "npi_number" not in result
        assert "specialty" not in result
    
    def test_provider_to_dict_with_extended(self):
        """Test converting provider to dictionary with extended fields."""
        provider = Provider(
            id="D67890",
            name="Dr. Jane Smith",
            department="Cardiology",
            npi_number="1234567890",
            specialty="Cardiologist"
        )
        
        result = provider.to_dict(include_extended=True)
        
        assert result == {
            "id": "D67890",
            "name": "Dr. Jane Smith",
            "department": "Cardiology",
            "npi_number": "1234567890",
            "specialty": "Cardiologist"
        }
    
    def test_provider_to_dict_partial_extended(self):
        """Test converting provider with only some extended fields."""
        provider = Provider(
            id="D67890",
            name="Dr. Jane Smith",
            department="Cardiology"
            # No NPI or specialty
        )
        
        result = provider.to_dict(include_extended=True)
        
        # Should include department but not NPI or specialty
        assert "department" in result
        assert result["department"] == "Cardiology"
        assert "npi_number" not in result
        assert "specialty" not in result
    
    def test_provider_has_minimal_data(self):
        """Test provider minimal data validation."""
        # Provider with ID only - should be valid
        provider1 = Provider(id="D12345")
        assert provider1.has_minimal_data() is True
        
        # Provider with name only - should be valid
        provider2 = Provider(name="Dr. Smith")
        assert provider2.has_minimal_data() is True
        
        # Provider with both ID and name - should be valid
        provider3 = Provider(id="D12345", name="Dr. Smith")
        assert provider3.has_minimal_data() is True
        
        # Provider with no data - should be invalid
        provider4 = Provider()
        assert provider4.has_minimal_data() is False


class TestAppointmentModel:
    """Test suite for Appointment model."""
    
    @pytest.fixture
    def sample_patient(self) -> Patient:
        """Fixture providing sample patient."""
        return Patient(
            id="P12345",
            first_name="John",
            last_name="Doe",
            dob="1985-02-10",
            gender="M"
        )
    
    @pytest.fixture
    def sample_provider(self) -> Provider:
        """Fixture providing sample provider."""
        return Provider(
            id="D67890",
            name="Dr. Jane Smith"
        )
    
    @pytest.fixture
    def valid_appointment(self, sample_patient, sample_provider) -> Appointment:
        """Fixture providing valid appointment."""
        return Appointment(
            appointment_id="123456",
            appointment_datetime="2025-05-02T13:00:00Z",
            patient=sample_patient,
            provider=sample_provider,
            location="Clinic A Room 203",
            reason="General Consultation",
            appointment_type="NEW",
            appointment_duration=30,
            appointment_priority="ROUTINE",
            status="CONFIRMED"
        )
    
    def test_appointment_creation_default(self):
        """Test creating appointment with default values."""
        appointment = Appointment()
        
        # Core fields
        assert appointment.appointment_id is None
        assert appointment.appointment_datetime is None
        assert appointment.patient is None
        assert appointment.provider is None
        assert appointment.location is None
        assert appointment.reason is None
        
        # Metadata fields
        assert appointment.appointment_type is None
        assert appointment.appointment_duration is None
        assert appointment.appointment_priority is None
        assert appointment.status is None
        assert appointment.message_control_id is None
        assert appointment.message_type is None
        assert appointment.parsed_timestamp is None
        assert appointment.parsing_warnings == []
        
        # Validation fields
        assert appointment.is_valid is False
        assert appointment.validation_errors == []
    
    def test_appointment_to_dict_default(self, valid_appointment):
        """Test converting appointment to dictionary (default)."""
        result = valid_appointment.to_dict()
        
        # Check core structure
        assert result == {
            "appointment_id": "123456",
            "appointment_datetime": "2025-05-02T13:00:00Z",
            "patient": {
                "id": "P12345",
                "first_name": "John",
                "last_name": "Doe",
                "dob": "1985-02-10",
                "gender": "M"
            },
            "provider": {
                "id": "D67890",
                "name": "Dr. Jane Smith"
            },
            "location": "Clinic A Room 203",
            "reason": "General Consultation"
        }
        
        # Metadata should not be included by default
        assert "_metadata" not in result
        assert "_validation" not in result
    
    def test_appointment_to_dict_with_metadata(self, valid_appointment):
        """Test converting appointment with metadata."""
        valid_appointment.appointment_type = "FOLLOWUP"
        valid_appointment.appointment_duration = 30
        valid_appointment.message_control_id = "MSG001"
        valid_appointment.parsing_warnings = ["Warning 1", "Warning 2"]
        
        result = valid_appointment.to_dict(include_metadata=True)
        
        # Core structure should still be present
        assert "appointment_id" in result
        assert "patient" in result
        
        # Metadata should be included
        assert "_metadata" in result
        metadata = result["_metadata"]
        
        assert metadata["appointment_type"] == "FOLLOWUP"
        assert metadata["appointment_duration_minutes"] == 30
        assert metadata["message_control_id"] == "MSG001"
        assert metadata["parsing_warnings"] == ["Warning 1", "Warning 2"]
    
    def test_appointment_to_dict_with_extended(self, valid_appointment):
        """Test converting appointment with extended patient/provider fields."""
        # Add extended fields to patient and provider
        valid_appointment.patient.phone = "(555) 123-4567"
        valid_appointment.provider.department = "Cardiology"
        
        result = valid_appointment.to_dict(include_extended=True)
        
        # Patient should have phone
        assert "phone" in result["patient"]
        assert result["patient"]["phone"] == "(555) 123-4567"
        
        # Provider should have department
        assert "department" in result["provider"]
        assert result["provider"]["department"] == "Cardiology"
    
    def test_appointment_to_dict_no_patient_provider(self):
        """Test converting appointment without patient or provider."""
        appointment = Appointment(
            appointment_id="123456",
            appointment_datetime="2025-05-02T13:00:00Z",
            location="Clinic A",
            reason="Checkup"
            # No patient or provider
        )
        
        result = appointment.to_dict()
        
        assert result == {
            "appointment_id": "123456",
            "appointment_datetime": "2025-05-02T13:00:00Z",
            "patient": {},
            "provider": {},
            "location": "Clinic A",
            "reason": "Checkup"
        }
    
    def test_appointment_validation_valid(self, valid_appointment):
        """Test validation of valid appointment."""
        is_valid = valid_appointment.validate()
        
        assert is_valid is True
        assert valid_appointment.is_valid is True
        assert valid_appointment.validation_errors == []
    
    def test_appointment_validation_missing_appointment_id(self, valid_appointment):
        """Test validation with missing appointment ID."""
        valid_appointment.appointment_id = None
        is_valid = valid_appointment.validate()
        
        assert is_valid is False
        assert valid_appointment.is_valid is False
        assert "appointment_id" in str(valid_appointment.validation_errors[0]).lower()
    
    def test_appointment_validation_missing_datetime(self, valid_appointment):
        """Test validation with missing appointment datetime."""
        valid_appointment.appointment_datetime = None
        is_valid = valid_appointment.validate()
        
        assert is_valid is False
        assert valid_appointment.is_valid is False
        assert "datetime" in str(valid_appointment.validation_errors[0]).lower()
    
    def test_appointment_validation_invalid_datetime_format(self, valid_appointment):
        """Test validation with invalid datetime format."""
        valid_appointment.appointment_datetime = "invalid-date"
        is_valid = valid_appointment.validate()
        
        assert is_valid is False
        assert valid_appointment.is_valid is False
        assert "format" in str(valid_appointment.validation_errors[0]).lower()
    
    def test_appointment_validation_past_appointment(self, sample_patient):
        """Test validation of appointment in the past."""
        # Create appointment with past datetime
        appointment = Appointment(
            appointment_id="123456",
            appointment_datetime="2020-01-01T10:00:00Z",  # Past date
            patient=sample_patient,
            location="Clinic A",
            reason="Checkup"
        )
        
        is_valid = appointment.validate()
        
        # Past appointment should still be valid (business rule may vary)
        # But should generate a warning
        assert is_valid is True  # Still valid, just has warning
        assert "past" in str(appointment.parsing_warnings[0]).lower()
    
    def test_appointment_validation_missing_patient(self, valid_appointment):
        """Test validation with missing patient."""
        valid_appointment.patient = None
        is_valid = valid_appointment.validate()
        
        assert is_valid is False
        assert valid_appointment.is_valid is False
        assert "patient" in str(valid_appointment.validation_errors[0]).lower()
    
    def test_appointment_validation_patient_missing_data(self, sample_patient, sample_provider, valid_appointment):
        """Test validation with patient missing required data."""
        # Patient with no ID or name
        invalid_patient = Patient()
        
        appointment = Appointment(
            appointment_id="123456",
            appointment_datetime="2025-05-02T13:00:00Z",
            patient=invalid_patient,
            provider=sample_provider,
            location="Clinic A",
            reason="Checkup"
        )
        
        is_valid = appointment.validate()
        
        assert is_valid is False
        valid_appointment.validate()
        assert valid_appointment.is_valid is True  # Previous test appointment still valid
        assert "patient missing both" in str(appointment.validation_errors[0]).lower()
    
    def test_appointment_validation_invalid_duration(self, valid_appointment):
        """Test validation with invalid duration."""
        valid_appointment.appointment_duration = -30  # Negative duration
        is_valid = valid_appointment.validate()
        
        assert is_valid is False
        assert valid_appointment.is_valid is False
        assert "duration" in str(valid_appointment.validation_errors[0]).lower()
    
    def test_appointment_validation_provider_missing_data(self, valid_appointment):
        """Test validation with provider missing data (should still be valid)."""
        # Provider with no ID or name
        valid_appointment.provider = None
        
        # Provider validation is optional, so appointment should still be valid
        is_valid = valid_appointment.validate()
        
        # Provider missing data is not a validation error (it's optional)
        assert is_valid is True  # Still valid without provider
        assert valid_appointment.is_valid is True
    
    def test_appointment_get_summary(self, valid_appointment):
        """Test getting appointment summary."""
        summary = valid_appointment.get_summary()
        
        assert "123456" in summary
        assert "John Doe" in summary
        assert "Dr. Jane Smith" in summary
        assert "2025-05-02" in summary
        assert "Clinic A Room 203" in summary
    
    def test_appointment_get_summary_no_data(self):
        """Test getting summary for appointment with minimal data."""
        appointment = Appointment(appointment_id="123")
        summary = appointment.get_summary()
        
        assert "123" in summary
        assert "Unknown Patient" in summary
        assert "Unknown Provider" in summary
        assert "N/A" in summary
    
    def test_appointment_datetime_validation_logic(self):
        """Test internal datetime validation logic."""
        appointment = Appointment(
            appointment_id="123",
            patient=Patient(id="P1"),
            appointment_datetime="2025-05-02T13:00:00Z"
        )
        
        # This calls the internal validation method
        appointment.validate()
        
        # Should not have validation errors for valid datetime
        assert len(appointment.validation_errors) == 0
    
    def test_appointment_with_all_metadata(self):
        """Test appointment with all metadata fields populated."""
        appointment = Appointment(
            appointment_id="123456",
            appointment_datetime="2099-05-02T13:00:00Z",
            patient=Patient(id="P123", first_name="John", last_name="Doe"),
            provider=Provider(id="D456", name="Dr. Smith"),
            location="Clinic A",
            reason="Checkup",
            appointment_type="NEW",
            appointment_duration=30,
            appointment_priority="ROUTINE",
            status="CONFIRMED",
            message_control_id="MSG001",
            message_type="SIU^S12",
            parsed_timestamp="2024-01-10T10:30:00Z",
            parsing_warnings=["Sample warning"]
        )
        
        # Validate
        is_valid = appointment.validate()
        assert is_valid is True
        
        # Check to_dict with all options
        result = appointment.to_dict(include_metadata=True, include_extended=True)
        
        # Core fields
        assert result["appointment_id"] == "123456"
        
        # Metadata
        assert result["_metadata"]["appointment_type"] == "NEW"
        assert result["_metadata"]["appointment_duration_minutes"] == 30
        assert result["_metadata"]["appointment_priority"] == "ROUTINE"
        assert result["_metadata"]["status"] == "CONFIRMED"
        assert result["_metadata"]["message_control_id"] == "MSG001"
        assert result["_metadata"]["message_type"] == "SIU^S12"
        assert result["_metadata"]["parsing_warnings"] == ["Sample warning"]