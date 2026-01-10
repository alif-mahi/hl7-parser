"""
Data models for HL7 parsing domain objects.

This module defines the domain model for HL7 SIU S12 appointments, including
Patient, Provider, and Appointment classes. These models represent the
structured data extracted from HL7 messages and provide methods for
validation, serialization, and business logic.

All models use Optional types to gracefully handle real-world HL7 data
quality issues while providing clear validation of required fields.
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone


@dataclass
class Patient:
    """
    Patient demographic information extracted from PID segment.
    
    Represents the patient associated with an appointment. Includes both
    required fields (per specification) and useful extensions for real-world
    appointment scheduling scenarios.
    
    Attributes:
        id: Primary patient identifier from PID-3
        first_name: Patient's first name from PID-5.1
        last_name: Patient's last name from PID-5.0
        dob: Date of birth in ISO 8601 format from PID-7
        gender: Administrative sex from PID-8 (M/F/U/O)
        phone: Contact phone number from PID-13 (formatted)
        email: Email address from PID-14 (if available)
        medical_record_number: Alternate identifier from PID-3 components
    """
    
    # Required fields per output specification
    id: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    dob: Optional[str] = None  # ISO 8601 format: YYYY-MM-DD
    gender: Optional[str] = None
    
    # Useful extensions for appointment scheduling
    phone: Optional[str] = None      # PID-13 for appointment reminders
    email: Optional[str] = None      # PID-14 for digital communication
    medical_record_number: Optional[str] = None  # Alternate ID from PID-3
    
    def to_dict(self, include_extended: bool = False) -> Dict[str, Optional[str]]:
        """
        Convert patient to dictionary for JSON serialization.
        
        Args:
            include_extended: If True, include phone, email, and MRN fields
            
        Returns:
            Dictionary representation of the patient
        """
        base_dict = {
            "id": self.id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "dob": self._format_dob_for_output(),
            "gender": self.gender
        }
        
        if include_extended:
            # Only include extended fields if they have values
            if self.phone:
                base_dict["phone"] = self.phone
            if self.email:
                base_dict["email"] = self.email
            if self.medical_record_number:
                base_dict["medical_record_number"] = self.medical_record_number
        
        return base_dict
    
    def _format_dob_for_output(self) -> Optional[str]:
        """
        Format DOB for JSON output as date-only string (YYYY-MM-DD).
        
        Converts ISO 8601 datetime format to simple date format per
        take-home assessment requirements.
        
        Returns:
            Date string in YYYY-MM-DD format, or None if no DOB
        """
        if not self.dob:
            return None
        
        # If already in date-only format, return as-is
        if 'T' not in self.dob:
            return self.dob
        
        # Extract date portion from ISO 8601 timestamp
        # "1985-02-10T00:00:00Z" -> "1985-02-10"
        return self.dob.split('T')[0]
    
    def has_minimal_data(self) -> bool:
        """
        Check if patient has at least minimal identification data.
        
        Business rule: For appointment scheduling, we need either:
        1. A patient ID, OR
        2. Both first and last name
        
        Returns:
            True if patient has minimal required data, False otherwise
        """
        return bool(self.id or (self.first_name and self.last_name))
    
    def get_full_name(self) -> Optional[str]:
        """
        Get patient's full name in standard format.
        
        Returns:
            Formatted full name (e.g., "John Doe") or None if no name data
        """
        first = self.first_name.strip() if self.first_name else ""
        last = self.last_name.strip() if self.last_name else ""
        
        full_name = f"{first} {last}".strip()
        return full_name if full_name else None


@dataclass
class Provider:
    """
    Healthcare provider information extracted from PV1 segment.
    
    Represents the provider (doctor, nurse, etc.) associated with an
    appointment. Includes both required fields and useful extensions for
    referral tracking and scheduling context.
    
    Attributes:
        id: Provider identifier from PV1-7.0 (attending doctor)
        name: Formatted provider name from PV1-7 components
        department: Department/location from PV1-3.3
        npi_number: National Provider Identifier from PV1-9.9
        specialty: Provider specialty if available in PV1-9
    """
    
    # Required fields per output specification
    id: Optional[str] = None
    name: Optional[str] = None
    
    # Useful extensions for referral and scheduling context
    department: Optional[str] = None  # PV1-3.3: Assigned location department
    npi_number: Optional[str] = None  # PV1-9.9: National Provider Identifier
    specialty: Optional[str] = None   # Provider specialty if available
    
    def to_dict(self, include_extended: bool = False) -> Dict[str, Optional[str]]:
        """
        Convert provider to dictionary for JSON serialization.
        
        Args:
            include_extended: If True, include department, NPI, and specialty
        Returns:
            Dictionary representation of the provider
        """
        base_dict = {
            "id": self.id,
            "name": self.name
        }
        
        if include_extended:
            # Only include extended fields if they have values
            if self.department:
                base_dict["department"] = self.department
            if self.npi_number:
                base_dict["npi_number"] = self.npi_number
            if self.specialty:
                base_dict["specialty"] = self.specialty
        
        return base_dict
    
    def has_minimal_data(self) -> bool:
        """
        Check if provider has at least minimal identification data.
        
        Business rule: For appointment scheduling, we need either:
        1. A provider ID, OR
        2. A provider name
        
        Returns:
            True if provider has minimal required data, False otherwise
        """
        return bool(self.id or self.name)


@dataclass
class Appointment:
    """
    Appointment information extracted from SIU S12 message.
    
    Represents a scheduled appointment with all associated data including
    patient, provider, timing, and metadata. This is the primary domain
    object produced by the parser.
    
    Attributes:
        appointment_id: Primary identifier from SCH-3.0
        appointment_datetime: Scheduled time in ISO 8601 format from SCH-7
        patient: Patient information object
        provider: Provider information object
        location: Appointment location from SCH-20 or PV1-3
        reason: Appointment reason from SCH-13
        
        # Appointment metadata
        appointment_type: Type of appointment from SCH-12 (NEW, FOLLOWUP, etc.)
        appointment_duration: Duration in minutes from SCH-11
        appointment_priority: Priority from SCH-10 (Routine, Stat, etc.)
        status: Appointment status from SCH-20.0 (Confirmed, Tentative)
        
        # Message metadata
        message_control_id: Message identifier from MSH-10
        message_type: Message type from MSH-9 (should be SIU^S12)
        parsed_timestamp: When this appointment was parsed (ISO 8601)
        parsing_warnings: Non-critical issues encountered during parsing
        
        # Validation state
        is_valid: Whether appointment passes business rule validation
        validation_errors: List of validation error messages
    """
    
    # Required fields per output specification
    appointment_id: Optional[str] = None
    appointment_datetime: Optional[str] = None  # ISO 8601 format with timezone
    patient: Optional[Patient] = None
    provider: Optional[Provider] = None
    location: Optional[str] = None
    reason: Optional[str] = None
    
    # Useful appointment metadata
    appointment_type: Optional[str] = None     # SCH-12: NEW, FOLLOWUP, etc.
    appointment_duration: Optional[int] = None  # SCH-11: Duration in minutes
    appointment_priority: Optional[str] = None  # SCH-10: Routine, Stat, etc.
    status: Optional[str] = None               # SCH-20: Confirmed, Tentative
    
    # Message metadata for tracking and debugging
    message_control_id: Optional[str] = None   # MSH-10
    message_type: Optional[str] = None         # Should be SIU^S12
    parsed_timestamp: Optional[str] = None     # When we parsed this (ISO 8601)
    parsing_warnings: List[str] = field(default_factory=list)
    
    # Validation state
    is_valid: bool = False
    validation_errors: List[str] = field(default_factory=list)
    
    def to_dict(
        self,
        include_metadata: bool = False,
        include_extended: bool = False
    ) -> Dict[str, Any]:
        """
        Convert appointment to dictionary for JSON serialization.
        
        Args:
            include_metadata: If True, include parsing metadata and warnings
            include_extended: If True, include extended patient/provider fields
            
        Returns:
            Dictionary representation of the appointment
        """
        base_dict = {
            "appointment_id": self.appointment_id,
            "appointment_datetime": self.appointment_datetime,
            "patient": self.patient.to_dict(include_extended=include_extended) if self.patient else {},
            "provider": self.provider.to_dict(include_extended=include_extended) if self.provider else {},
            "location": self.location,
            "reason": self.reason
        }
        
        # Include appointment metadata if requested
        if include_metadata:
            metadata = {}
            
            # Appointment-specific metadata
            if self.appointment_type:
                metadata["appointment_type"] = self.appointment_type
            if self.appointment_duration is not None:
                metadata["appointment_duration_minutes"] = self.appointment_duration
            if self.appointment_priority:
                metadata["appointment_priority"] = self.appointment_priority
            if self.status:
                metadata["status"] = self.status
            
            # Message metadata
            if self.message_control_id:
                metadata["message_control_id"] = self.message_control_id
            if self.message_type:
                metadata["message_type"] = self.message_type
            if self.parsed_timestamp:
                metadata["parsed_timestamp"] = self.parsed_timestamp
            if self.parsing_warnings:
                metadata["parsing_warnings"] = self.parsing_warnings
            
            if metadata:
                base_dict["_metadata"] = metadata
        
        return base_dict
    
    def validate(self) -> bool:
        """
        Validate appointment against business rules.
        
        Performs comprehensive validation including:
        1. Presence of required fields
        2. Data format correctness
        3. Business logic (e.g., appointment not in past)
        4. Patient and provider data completeness
        
        Returns:
            True if appointment passes all validation rules
        """
        self.validation_errors = []
        
        # 1. Validate core required fields
        if not self.appointment_id:
            self.validation_errors.append("Missing appointment_id")
        
        if not self.appointment_datetime:
            self.validation_errors.append("Missing appointment_datetime")
        else:
            # Validate datetime format and business logic
            self._validate_appointment_datetime()
        
        # 2. Validate patient information
        if not self.patient:
            self.validation_errors.append("Missing patient information")
        elif not self.patient.has_minimal_data():
            self.validation_errors.append("Patient missing both ID and name")
        
        # 3. Optional: Validate provider if present
        if self.provider and not self.provider.has_minimal_data():
            self.validation_errors.append("Provider missing both ID and name")
        
        # 4. Validate appointment timing (business rule)
        if self.appointment_duration is not None and self.appointment_duration <= 0:
            self.validation_errors.append("Appointment duration must be positive")
        
        self.is_valid = len(self.validation_errors) == 0
        return self.is_valid
    
    def _validate_appointment_datetime(self) -> None:
        """
        Validate appointment datetime format and business logic.
        
        Internal method called by validate() to check:
        1. ISO 8601 format compliance
        2. Appointment is not in the past (warning, not error)
        3. Datetime components are valid
        """
        try:
            # Parse ISO datetime (handling Z suffix)
            dt_str = self.appointment_datetime.replace('Z', '+00:00')
            appt_dt = datetime.fromisoformat(dt_str)
            
            # Check if appointment is in the past (business rule)
            now = datetime.now(timezone.utc)
            if appt_dt < now:
                self.parsing_warnings.append("Appointment is in the past")
                
        except ValueError as e:
            self.validation_errors.append(f"Invalid appointment datetime format: {e}")
    
    def get_summary(self) -> str:
        """
        Get a human-readable summary of the appointment.
        
        Returns:
            String summary including patient, time, and location
        """
        patient_name = self.patient.get_full_name() if self.patient else "Unknown Patient"
        provider_name = self.provider.name if self.provider else "Unknown Provider"
        
        parts = [
            f"Appointment: {self.appointment_id or 'N/A'}",
            f"Patient: {patient_name}",
            f"Provider: {provider_name}",
            f"Time: {self.appointment_datetime or 'N/A'}",
            f"Location: {self.location or 'N/A'}"
        ]
        
        return " | ".join(parts)


@dataclass
class HL7Message:
    """
    Internal representation of a raw HL7 message.
    
    Used during parsing to organize segments and provide helper methods
    for segment retrieval. This is an internal class not exposed to users.
    
    Attributes:
        segments: List of raw HL7 segment strings
        message_type: Message type from MSH-9
        message_control_id: Message control ID from MSH-10
    """
    
    segments: List[str] = field(default_factory=list)
    message_type: Optional[str] = None
    message_control_id: Optional[str] = None
    field_separator: str = '|'
    component_separator: str = '^'
    encoding_characters: Optional[str] = None
    
    def get_segments(self, segment_type: str) -> List[str]:
        """
        Get all segments of a specific type.
        
        Args:
            segment_type: 3-character segment type (e.g., "MSH", "SCH", "PID")
            
        Returns:
            List of segment strings matching the type
        """
        return [seg for seg in self.segments if seg.startswith(segment_type)]
    
    def get_first_segment(self, segment_type: str) -> Optional[str]:
        """
        Get the first segment of a specific type.
        
        Args:
            segment_type: 3-character segment type
            
        Returns:
            First matching segment string, or None if not found
        """
        for seg in self.segments:
            if seg.startswith(segment_type):
                return seg
        return None
    
    def has_segment(self, segment_type: str) -> bool:
        """
        Check if message contains a specific segment type.
        Args:
            segment_type: 3-character segment type
        Returns:
            True if at least one segment of the type exists
        """
        return any(seg.startswith(segment_type) for seg in self.segments)