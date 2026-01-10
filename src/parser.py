"""
Core HL7 SIU S12 parsing logic.

This module contains the main HL7Parser class which handles parsing of
HL7 SIU S12 messages into structured Appointment objects. The parser
implements a multi-stage pipeline:

1. Raw message parsing and validation
2. Segment extraction and organization
3. Field-by-field data extraction
4. Data normalization and transformation
5. Validation and error handling

The parser is designed to be robust against real-world HL7 data quality
issues while providing clear error messages when strict validation is needed.
"""

import re
import os
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone

from .models import HL7Message, Appointment, Patient, Provider
from .utils import (
    normalize_hl7_datetime,
    parse_hl7_name,
    safe_get_field,
    safe_get_component,
    build_provider_name,
    parse_phone_number,
    split_hl7_messages,
    stream_hl7_messages,
    clean_hl7_value,
    looks_like_timestamp,
)
from .exceptions import (
    ValidationError,
    SegmentNotFoundError,
    FieldNotFoundError,
    ComponentNotFoundError,
    TimestampFormatError,
    FileParsingError,
    MultipleMessageError,
    HL7ParsingError,
)


class HL7Parser:
    """
    Main HL7 SIU S12 parser with comprehensive field extraction.
    
    This parser handles the complete workflow from raw HL7 text to
    structured Appointment objects, including validation, error handling,
    and metadata preservation.
    
    Attributes:
        strict_mode: If True, raises exceptions for missing required data
        preserve_raw: If True, preserves raw HL7 data in metadata
        segment_delimiter: Character used to separate HL7 segments
        field_delimiter: Character used to separate fields within segments
    """
    
    # HL7 standard delimiters
    SEGMENT_DELIMITER = '\r'
    FIELD_DELIMITER = '|'
    
    # Field mapping constants for readability
    # Format: {segment_type: {field_name: (field_index, component_index)}}
    FIELD_MAPPINGS = {
        'MSH': {
            'message_type': (8, None),
            'message_control_id': (9, None),
        },
        'SCH': {
            'appointment_id': (2, 0),      # SCH-2
            'appointment_datetime': (6, None),  # SCH-6 (Sample: 2025...)
            'appointment_priority': (11, None),  # SCH-11? (Unchanged for now)
            'appointment_duration': (8, None), # SCH-8 (Sample: 60)
            'appointment_type': (3, None),     # SCH-3 (Sample: NEW)
            'appointment_reason': (10, 1),   # SCH-10 (Sample: ^INITIAL -> Comp 1)
            'filler_status': (19, 0),      # SCH-20.0
            'location': (19, None),        # SCH-20 (fallback)
        },
        'PID': {
            'patient_id': (3, 0),          # PID-3.0
            'patient_name': (5, None),     # PID-5
            'date_of_birth': (7, None),    # PID-7
            'gender': (8, None),           # PID-8
            'phone_number': (13, None),    # PID-13
            'business_phone': (14, None),  # PID-14
            'mrn': (3, 4),                 # PID-3.4 (Medical Record Number)
        },
        'PV1': {
            'assigned_location': (3, None),    # PV1-3
            'department': (3, 3),              # PV1-3.3
            'attending_doctor': (7, None),     # PV1-7
            'referring_doctor': (8, None),     # PV1-8
            'consulting_doctor': (9, None),    # PV1-9
            'admitting_doctor': (17, None),    # PV1-17
        }
    }
    
    def __init__(self, strict_mode: bool = False, preserve_raw: bool = False):
        """
        Initialize the HL7 parser.
        
        Args:
            strict_mode: If True, raises exceptions for missing required fields.
                         If False, gracefully handles missing data with warnings.
            preserve_raw: If True, preserves raw HL7 segments in metadata.
                         (Note: Requires Appointment model enhancement)
        """
        self.strict_mode = strict_mode
        self.preserve_raw = preserve_raw
        self._parsing_stats = {
            'messages_processed': 0,
            'appointments_parsed': 0,
            'warnings_generated': 0,
            'errors_encountered': 0,
        }
    
    def parse_message(self, message_text: str) -> Appointment:
        """
        Parse a single HL7 message into an Appointment object.
        
        This is the main entry point for parsing individual messages.
        It orchestrates the complete parsing pipeline:
        1. Parse raw message into segments
        2. Validate message type (must be SIU^S12)
        3. Extract data from relevant segments
        4. Create Appointment object with all data
        5. Add metadata and validation information
        
        Args:
            message_text: Raw HL7 message text (single message)
            
        Returns:
            Appointment object with extracted data
            
        Raises:
            ValidationError: If message is not SIU^S12
            SegmentNotFoundError: If required segments missing in strict mode
            HL7ParsingError: For other parsing errors
            
        Example:
            >>> parser = HL7Parser()
            >>> appointment = parser.parse_message("MSH|^~\\&|...")
        """
        self._parsing_stats['messages_processed'] += 1
        
        # Stage 1: Parse raw message into structured segments
        hl7_message = self._parse_raw_message(message_text)
        
        # Stage 2: Validate message type
        self._validate_message_type(hl7_message)
        
        # Stage 3: Extract data from segments
        appointment = self._extract_appointment_data(hl7_message)
        
        # Stage 4: Add message metadata
        appointment.message_control_id = hl7_message.message_control_id
        appointment.message_type = hl7_message.message_type
        appointment.parsed_timestamp = datetime.now(timezone.utc).isoformat() + "Z"
        
        # Stage 5: Validate appointment data
        appointment.validate()
        
        self._parsing_stats['appointments_parsed'] += 1
        self._parsing_stats['warnings_generated'] += len(appointment.parsing_warnings)
        
        return appointment
    
    def _parse_raw_message(self, message_text: str) -> HL7Message:
        """
        Parse raw HL7 text into structured segments.
        
        Internal method that splits the message into segments, extracts
        basic metadata from the MSH segment, and creates an HL7Message object.
        
        Args:
            message_text: Raw HL7 message text
            
        Returns:
            HL7Message object with segments and metadata
            
        Raises:
            HL7ParsingError: If message is empty or doesn't start with MSH
        """
        if not message_text or not isinstance(message_text, str):
            raise HL7ParsingError("Empty or invalid message text")
        
        # Clean and normalize the message text
        message_text = message_text.strip()
        if not message_text:
            raise HL7ParsingError("Message text is empty after stripping")
        
        # Split into segments (carriage return separated)
        # Filter out empty lines and comment lines
        segments = [
            seg.strip() for seg in message_text.split(self.SEGMENT_DELIMITER)
            if seg.strip() and not seg.strip().startswith('#')
        ]
        
        if not segments:
            raise HL7ParsingError("No valid segments found in message")
        
        # Verify message starts with MSH segment
        if not segments[0].startswith('MSH'):
            raise HL7ParsingError(
                "Message must start with MSH segment",
                segment=segments[0] if segments else None
            )
        
        # Create HL7Message object
        hl7_message = HL7Message(segments=segments)
        
        # Extract MSH segment
        msh_segment = segments[0]
        
        # MSH-1: Field Separator
        # The delimiter is the 4th character (following 'MSH')
        if len(msh_segment) >= 4:
            field_separator = msh_segment[3]
        else:
            field_separator = '|'
            
        hl7_message.field_separator = field_separator
        
        # MSH-2: Encoding Characters
        # Contains component separator, repetition separator, escape Char, subcomponent separator
        # MSH-2 is actually the first field after MSH because the field separator counts as field 1
        # BUT segments.split(field_separator) might put encoding chars in index 1
        
        # Let's verify MSH structure. Standard: MSH|^~\&|...
        # If split by '|', index 0 is 'MSH', index 1 is '^~\&'
        fields = msh_segment.split(field_separator)
        
        encoding_chars = None
        component_separator = '^'
        
        if len(fields) > 1:
            encoding_chars = fields[1]
            if encoding_chars:
                component_separator = encoding_chars[0]
                
        hl7_message.component_separator = component_separator
        hl7_message.encoding_characters = encoding_chars
        
        # MSH-9: Message Type (field index 8, 0-based)
        # Note: safe_get_field uses the provided separator
        message_type = safe_get_field(msh_segment, 8, separator=field_separator)
        hl7_message.message_type = clean_hl7_value(message_type)
        
        # MSH-10: Message Control ID (field index 9)
        control_id = safe_get_field(msh_segment, 9, separator=field_separator)
        hl7_message.message_control_id = clean_hl7_value(control_id)
        
        return hl7_message
    
    def _validate_message_type(self, hl7_message: HL7Message) -> None:
        """
        Validate that message is SIU^S12.
        
        Checks MSH-9 for the expected message type pattern.
        In strict mode, raises ValidationError for incorrect types.
        
        Args:
            hl7_message: Parsed HL7 message object
            
        Raises:
            ValidationError: If message type is not SIU^S12
        """
        if not hl7_message.message_type:
            raise ValidationError(
                message="Message type (MSH-9) is missing or empty",
                message_type="SIU^S12",
                message_control_id=hl7_message.message_control_id
            )
        
        # Check for SIU^S12 pattern (may have additional components)
        # Accept: SIU^S12, SIU^S12^SIU_S12, etc.
        # Use valid component delimiter from message
        comp_sep = hl7_message.component_separator
        expected_type = f"SIU{comp_sep}S12"
        
        if not hl7_message.message_type.startswith(expected_type):
            raise ValidationError(
                message="Unsupported message type",
                message_type=expected_type,
                actual_type=hl7_message.message_type,
                message_control_id=hl7_message.message_control_id
            )
    
    def _extract_appointment_data(self, hl7_message: HL7Message) -> Appointment:
        """
        Extract appointment data from all relevant segments.
        
        Orchestrates extraction from SCH, PID, and PV1 segments,
        handling missing segments according to strict_mode setting.
        
        Args:
            hl7_message: Parsed HL7 message object
            
        Returns:
            Appointment object with extracted data
        """
        appointment = Appointment()
        
        # Extract data from each segment type
        try:
            self._extract_sch_data(hl7_message, appointment)
        except (SegmentNotFoundError, FieldNotFoundError) as e:
            if self.strict_mode:
                raise
            appointment.parsing_warnings.append(f"SCH data issue: {e.message}")
        
        try:
            self._extract_pid_data(hl7_message, appointment)
        except (SegmentNotFoundError, FieldNotFoundError) as e:
            if self.strict_mode:
                raise
            appointment.parsing_warnings.append(f"PID data issue: {e.message}")
        
        try:
            self._extract_pv1_data(hl7_message, appointment)
        except (SegmentNotFoundError, FieldNotFoundError) as e:
            if self.strict_mode:
                raise
            # PV1 is often optional, so we don't warn unless it's present but problematic
        
        # Check for data quality issues
        self._check_data_quality(hl7_message, appointment)
        
        return appointment
    
    def _extract_sch_data(self, hl7_message: HL7Message, appointment: Appointment) -> None:
        """
        Extract data from SCH (Schedule) segment.
        
        SCH segment contains core appointment information including
        ID, datetime, duration, type, and location.
        
        Args:
            hl7_message: Parsed HL7 message object
            appointment: Appointment object to populate
            
        Raises:
            SegmentNotFoundError: If SCH segment missing in strict mode
            FieldNotFoundError: If required fields missing in strict mode
        """
        sch_segment = hl7_message.get_first_segment('SCH')
        
        if not sch_segment:
            if self.strict_mode:
                raise SegmentNotFoundError(
                    segment_type="SCH",
                    message_control_id=hl7_message.message_control_id,
                    available_segments=hl7_message.segments
                )
            return
        
        # Extract appointment ID (SCH-2 or SCH-1 as fallback)
        # Some systems use SCH-1 (Placer Appointment ID), others use SCH-2 (Filler Appointment ID)
        appointment_id_field = safe_get_field(sch_segment, 2, separator=hl7_message.field_separator)
        if appointment_id_field:
            appointment.appointment_id = safe_get_component(appointment_id_field, 0, separator=hl7_message.component_separator)
        else:
            # Fallback to SCH-1
            appointment_id_field = safe_get_field(sch_segment, 1, separator=hl7_message.field_separator)
            if appointment_id_field:
                appointment.appointment_id = safe_get_component(appointment_id_field, 0, separator=hl7_message.component_separator)
            elif self.strict_mode:
                raise FieldNotFoundError(
                    segment_type="SCH",
                    field_index="1/2",
                    hl7_field_number="1/2",
                    segment_content=sch_segment
                )
        
        # Extract appointment datetime per Opal HL7 Specification
        # Priority (Opal-compliant):
        #   1. SCH-11.4 (component 4 - start datetime) - OPAL STANDARD
        #   2. SCH-11.5 (component 5 - end datetime) - OPAL STANDARD
        #   3. SCH-11 (whole field) - legacy fallback
        #   4. SCH-6, SCH-7 (adaptive fallback for older implementations)
        
        appointment_datetime = None
        
        # First, try SCH-11 components (Opal standard - TQ data type)
        sch_11_field = safe_get_field(sch_segment, 11, separator=hl7_message.field_separator)
        if sch_11_field:
            # Try component 4 (0-indexed as 3) - start datetime
            start_time = safe_get_component(sch_11_field, 3, separator=hl7_message.component_separator)
            if start_time and looks_like_timestamp(start_time):
                try:
                    appointment.appointment_datetime = normalize_hl7_datetime(start_time)
                    appointment_datetime = start_time
                except TimestampFormatError:
                    pass
            
            # If component 4 failed, try component 5 (0-indexed as 4) - end datetime
            if not appointment_datetime:
                end_time = safe_get_component(sch_11_field, 4, separator=hl7_message.component_separator)
                if end_time and looks_like_timestamp(end_time):
                    try:
                        appointment.appointment_datetime = normalize_hl7_datetime(end_time)
                        appointment_datetime = end_time
                    except TimestampFormatError:
                        pass
            
            # If components failed, try whole field (legacy format)
            if not appointment_datetime and looks_like_timestamp(sch_11_field):
                try:
                    appointment.appointment_datetime = normalize_hl7_datetime(sch_11_field)
                    appointment_datetime = sch_11_field
                except TimestampFormatError:
                    pass
        
        # Adaptive fallback for non-standard implementations
        if not appointment_datetime:
            for index in [6, 7]:
                field_val = safe_get_field(sch_segment, index, separator=hl7_message.field_separator)
                if field_val and looks_like_timestamp(field_val):
                    try:
                        normalized_dt = normalize_hl7_datetime(field_val)
                        appointment.appointment_datetime = normalized_dt
                        appointment_datetime = field_val
                        break
                    except TimestampFormatError:
                        continue
        
        if not appointment_datetime:
            if self.strict_mode:
                raise FieldNotFoundError(
                    segment_type="SCH",
                    field_index="6/7/11",
                    hl7_field_number="6/7/11",
                    segment_content=sch_segment
                )
            appointment.parsing_warnings.append("Missing or invalid appointment timestamp")
        
        # Extract appointment metadata per Opal specification
        
        # Duration (SCH-9 value, SCH-10 unit per Opal example)
        duration_str = safe_get_field(sch_segment, 9, separator=hl7_message.field_separator)
        if duration_str and duration_str.isdigit():
            appointment.appointment_duration = int(duration_str)
        
        # Reason (SCH-7 per Opal specification, SCH-10 as fallback for legacy systems)
        # CE data type may have components: code^description
        reason_field = safe_get_field(sch_segment, 7, separator=hl7_message.field_separator)
        if reason_field:
            # Try to get component 2 (description), fallback to whole field
            reason_desc = safe_get_component(reason_field, 1, separator=hl7_message.component_separator)
            appointment.reason = clean_hl7_value(reason_desc if reason_desc else reason_field)
        else:
            # Fallback to SCH-10 for legacy systems
            reason_field = safe_get_field(sch_segment, 10, separator=hl7_message.field_separator)
            if reason_field:
                # May have component separator prefix (^CONSULTATION)
                reason_val = safe_get_component(reason_field, 1, separator=hl7_message.component_separator)
                if reason_val:
                    appointment.reason = clean_hl7_value(reason_val)
                else:
                    appointment.reason = clean_hl7_value(reason_field).lstrip(hl7_message.component_separator)
        
        # Type (SCH-8 per Opal specification - Appointment Type Code)
        # May be composite: CODE^Description
        type_field = safe_get_field(sch_segment, 8, separator=hl7_message.field_separator)
        if type_field:
            # Extract first component (code) for appointment_type
            type_code = safe_get_component(type_field, 0, separator=hl7_message.component_separator)
            appointment.appointment_type = clean_hl7_value(type_code if type_code else type_field)
        
        # Extract location (adaptive: SCH-8, SCH-12, SCH-19, or PV1-3)
        # Per Opal: SCH-8 often contains location (OFFICE)
        # But in some messages, SCH-8 is duration (numeric) - skip if so
        location_field = None
        sch_8 = safe_get_field(sch_segment, 8, separator=hl7_message.field_separator)
        if sch_8 and not sch_8.isdigit():  # Not a duration value
            # Check if it's a simple location or composite type^description
            if safe_get_component(sch_8, 0, separator=hl7_message.component_separator) == sch_8:
                # Simple value, use as location
                location_field = sch_8
        
        # If SCH-8 was composite or numeric, try SCH-12, SCH-19
        if not location_field:
            location_field = safe_get_field(sch_segment, 12, separator=hl7_message.field_separator)
        if not location_field:
            location_field = safe_get_field(sch_segment, 19, separator=hl7_message.field_separator)
        
        if location_field:
            appointment.location = clean_hl7_value(location_field)
        # Note: PV1-3 will be checked later in _extract_pv1_data as final fallback
        
        # Extract status (SCH-25 per Opal specification, but check end of segment as fallback)
        # Real-world messages may place status at different positions
        status_field = safe_get_field(sch_segment, 25, separator=hl7_message.field_separator)
        if not status_field:
            # Check last non-empty field (common pattern)
            fields = sch_segment.split(hl7_message.field_separator)
            for i in range(len(fields) - 1, 20, -1):  # Check backwards from end
                if fields[i] and fields[i].strip():
                    potential_status = fields[i].strip()
                    # Status values typically: Scheduled, Confirmed, Cancelled, etc.
                    if potential_status and len(potential_status) > 2:  # Not just a code
                        status_field = potential_status
                        break
        
        if status_field:
            appointment.status = clean_hl7_value(status_field)
    
    def _extract_pid_data(self, hl7_message: HL7Message, appointment: Appointment) -> None:
        """
        Extract patient data from PID (Patient Identification) segment.
        
        PID segment contains patient demographic information including
        name, date of birth, gender, and contact information.
        
        Args:
            hl7_message: Parsed HL7 message object
            appointment: Appointment object to populate
            
        Raises:
            SegmentNotFoundError: If PID segment missing in strict mode
        """
        pid_segment = hl7_message.get_first_segment('PID')
        
        if not pid_segment:
            if self.strict_mode:
                raise SegmentNotFoundError(
                    segment_type="PID",
                    message_control_id=hl7_message.message_control_id,
                    available_segments=hl7_message.segments
                )
            return
        
        patient = Patient()
        
        # Extract patient ID (PID-3.0)
        patient_id_field = safe_get_field(pid_segment, 3, separator=hl7_message.field_separator)
        if patient_id_field:
            patient.id = safe_get_component(patient_id_field, 0, separator=hl7_message.component_separator)
            # Also extract medical record number if available (PID-3.4)
            patient.medical_record_number = safe_get_component(patient_id_field, 4, separator=hl7_message.component_separator)
        
        # Extract patient name (PID-5)
        patient_name_field = safe_get_field(pid_segment, 5, separator=hl7_message.field_separator)
        if patient_name_field:
            first_name, last_name = parse_hl7_name(patient_name_field, component_separator=hl7_message.component_separator)
            patient.first_name = clean_hl7_value(first_name)
            patient.last_name = clean_hl7_value(last_name)
        
        # Extract date of birth (PID-7)
        dob_field = safe_get_field(pid_segment, 7, separator=hl7_message.field_separator)
        if dob_field:
            try:
                patient.dob = normalize_hl7_datetime(dob_field)
            except TimestampFormatError as e:
                if self.strict_mode:
                    raise TimestampFormatError(
                        invalid_timestamp=dob_field,
                        segment=pid_segment,
                        field_index=7,
                        details=str(e)
                    ) from e
                appointment.parsing_warnings.append(f"Invalid patient DOB: {e.message}")
        
        # Extract gender (PID-8)
        patient.gender = clean_hl7_value(safe_get_field(pid_segment, 8, separator=hl7_message.field_separator))
        
        # Extract contact information
        phone_field = safe_get_field(pid_segment, 13, separator=hl7_message.field_separator)  # PID-13
        if phone_field:
            patient.phone = parse_phone_number(phone_field) # Phone structure usually standard but ideally dynamic?
        
        # Try business phone as backup (PID-14)
        business_phone = safe_get_field(pid_segment, 14, separator=hl7_message.field_separator)
        if not patient.phone and business_phone:
            patient.phone = parse_phone_number(business_phone)
        
        # Extract email if available (PID-14/13 can also contain email)
        email_field = safe_get_field(pid_segment, 13, separator=hl7_message.field_separator)
        if email_field and '@' in email_field:
            # Simple email detection. Email is typically a component, but often irregular.
            # Assuming first component for simplicity if it contains @
            patient.email = clean_hl7_value(email_field.split(hl7_message.component_separator)[0])
        
        appointment.patient = patient
    
    def _extract_pv1_data(self, hl7_message: HL7Message, appointment: Appointment) -> None:
        """
        Extract provider data from PV1 (Patient Visit) segment.
        
        PV1 segment contains provider and location information for
        the appointment. This segment is often optional in scheduling.
        
        Args:
            hl7_message: Parsed HL7 message object
            appointment: Appointment object to populate
        """
        pv1_segment = hl7_message.get_first_segment('PV1')
        
        if not pv1_segment:
            # PV1 is optional in scheduling messages
            return
        
        provider = Provider()
        
        # Extract location/department information (PV1-3)
        location_field = safe_get_field(pv1_segment, 3, separator=hl7_message.field_separator)
        if location_field:
            # Component 3 often contains department
            provider.department = safe_get_component(location_field, 3, separator=hl7_message.component_separator)
            
            # Use first component as location if not already set
            if not appointment.location:
                appointment.location = safe_get_component(location_field, 0, separator=hl7_message.component_separator)
        
        # Extract attending doctor (PV1-7) - primary provider
        attending_field = safe_get_field(pv1_segment, 7, separator=hl7_message.field_separator)
        if attending_field:
            provider.id = safe_get_component(attending_field, 0, separator=hl7_message.component_separator)
            
            # Build provider name from components
            last_name = safe_get_component(attending_field, 1, separator=hl7_message.component_separator)
            first_name = safe_get_component(attending_field, 2, separator=hl7_message.component_separator)
            prefix = safe_get_component(attending_field, 5, separator=hl7_message.component_separator)
            
            provider.name = build_provider_name(
                last_name=clean_hl7_value(last_name),
                first_name=clean_hl7_value(first_name),
                prefix=clean_hl7_value(prefix)
            )
        
        # Extract consulting doctor for NPI (PV1-9)
        consulting_field = safe_get_field(pv1_segment, 9, separator=hl7_message.field_separator)
        if consulting_field:
            # NPI is often in component 9 of XCN fields
            provider.npi_number = safe_get_component(consulting_field, 9, separator=hl7_message.component_separator)
        
        # Fallback to referring doctor if no attending (PV1-8)
        if not provider.id:
            referring_field = safe_get_field(pv1_segment, 8, separator=hl7_message.field_separator)
            if referring_field:
                provider.id = safe_get_component(referring_field, 0, separator=hl7_message.component_separator)
                
                # Build provider name from components for referring doctor too
                last_name = safe_get_component(referring_field, 1, separator=hl7_message.component_separator)
                first_name = safe_get_component(referring_field, 2, separator=hl7_message.component_separator)
                prefix = safe_get_component(referring_field, 5, separator=hl7_message.component_separator)
                
                provider.name = build_provider_name(
                    last_name=clean_hl7_value(last_name),
                    first_name=clean_hl7_value(first_name),
                    prefix=clean_hl7_value(prefix)
                )
        
        appointment.provider = provider
    
    def _check_data_quality(self, hl7_message: HL7Message, appointment: Appointment) -> None:
        """
        Check for data quality issues and add warnings.
        
        Performs sanity checks on the parsed data and adds warnings
        to the appointment for any potential issues found.
        
        Args:
            hl7_message: Parsed HL7 message object
            appointment: Appointment object to check
        """
        warnings = []
        
        # Check for missing core data
        if not appointment.appointment_id:
            warnings.append("Missing appointment ID")
        
        if not appointment.appointment_datetime:
            warnings.append("Missing appointment datetime")
        
        # Check patient data quality
        if appointment.patient:
            if not appointment.patient.id and not appointment.patient.last_name:
                warnings.append("Patient missing both ID and last name")
            if appointment.patient.dob:
                # Check if DOB is reasonable (not in future)
                try:
                    dob_dt = datetime.fromisoformat(
                        appointment.patient.dob.replace('Z', '+00:00')
                    )
                    dob_dt = datetime.fromisoformat(
                        appointment.patient.dob.replace('Z', '+00:00')
                    )
                    now = datetime.now(timezone.utc)
                    if dob_dt > now:
                        warnings.append("Patient date of birth is in the future")
                except ValueError:
                    warnings.append("Invalid patient date of birth format")
        else:
            warnings.append("No patient information found")
        
        # Check appointment timing
        if appointment.appointment_datetime:
            try:
                appt_dt = datetime.fromisoformat(
                    appointment.appointment_datetime.replace('Z', '+00:00')
                )
                appt_dt = datetime.fromisoformat(
                    appointment.appointment_datetime.replace('Z', '+00:00')
                )
                now = datetime.now(timezone.utc)
                if appt_dt < now:
                    warnings.append("Appointment is in the past")
            except ValueError:
                warnings.append("Could not validate appointment datetime")
        
        # Add warnings to appointment
        appointment.parsing_warnings.extend(warnings)
    
    def parse_file(self, file_path: str) -> List[Appointment]:
        """
        Parse an HL7 file containing one or more messages.
        
        Handles file I/O, encoding detection, and multi-message parsing.
        Returns a list of Appointment objects, one for each valid
        SIU S12 message found in the file.
        
        Args:
            file_path: Path to .hl7 file
            
        Returns:
            List of Appointment objects
            
        Raises:
            FileParsingError: If file cannot be read or parsed
            MultipleMessageError: If multiple messages fail in strict mode
            
        Example:
            >>> parser = HL7Parser()
            >>> appointments = parser.parse_file("data/appointments.hl7")
        """
        try:
            # Check file existence first
            if not os.path.exists(file_path):
                 raise FileParsingError(
                    file_path=file_path,
                    error="File not found"
                )

            # Process file using streaming (efficient for large files)
            appointments = []
            errors = []
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                # Use streaming generator
                for i, message_text in enumerate(stream_hl7_messages(f), 1):
                    try:
                        appointment = self.parse_message(message_text)
                        appointments.append(appointment)
                        
                    except ValidationError as e:
                        # Skip non-SIU^S12 messages (expected in mixed files)
                        if self.strict_mode:
                            errors.append(e)
                        # In non-strict mode, silently skip non-SIU messages
                        
                    except HL7ParsingError as e:
                        if self.strict_mode:
                            errors.append(e)
                        # In non-strict mode, log and continue
                        self._parsing_stats['errors_encountered'] += 1
                        
            # Handle multiple errors in strict mode
            if errors and self.strict_mode:
                raise MultipleMessageError(
                    errors=errors,
                    total_messages=i if 'i' in locals() else 0
                )
            
            return appointments
            
        except FileParsingError:
            raise
        except Exception as e:
            raise FileParsingError(
                file_path=file_path,
                error=f"Unexpected error parsing file: {str(e)}"
            ) from e
    
    def get_parsing_stats(self) -> Dict[str, int]:
        """
        Get statistics about parsing operations.
        
        Returns:
            Dictionary with parsing statistics including:
            - messages_processed: Total messages attempted
            - appointments_parsed: Successfully parsed appointments
            - warnings_generated: Total warnings across all appointments
            - errors_encountered: Total errors encountered
            
        Example:
            >>> parser.get_parsing_stats()
            {'messages_processed': 10, 'appointments_parsed': 8, ...}
        """
        return self._parsing_stats.copy()