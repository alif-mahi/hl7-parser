# HL7 SIU S12 Appointment Parser

A robust, production-ready Python parser for HL7 v2.x SIU^S12 (Schedule Information Unsolicited) messages, fully compliant with the standard HL7 specification.

This tool transforms complex, pipe-delimited HL7 messages into normalized JSON objects, making healthcare data accessible to modern web applications and APIs.

## 🚀 Features

- **Standard Compliant**: Fully supports HL7 v2.x field mappings.
- **Standards-First Parsing**: Prioritizes official HL7 field positions (like SCH-11.4 for datetime) while maintaining robust fallbacks.
- **Production CLI**: Enhanced command-line interface with support for file output, statistics, and validation.
- **Zero Dependencies**: Pure Python implementation using only the standard library for maximum portability.
- **Streaming Support**: Efficiently processes multi-gigabyte files with a memory-safe generator pattern.
- **Robust Normalization**: Handles inconsistent date formats, name spacing, and dynamic delimiters (MSH-1/MSH-2).
- **Comprehensive Testing**: 146+ unit tests covering edge cases, malformed data, and cross-specification variations.

---

## 🛠 Getting Started

### Prerequisites
- Python 3.8+
- (Optional) Docker

### Installation
Clone the repository and no further installation is required for core functionality:
```bash
git clone https://github.com/alif-mahi/hl7-parser.git
cd hl7-parser
```

### Usage
The `hl7_parser.py` script is the primary entry point.

```bash
# Basic usage: Parse and print to console
python hl7_parser.py data/sample.hl7 --pretty

# Production usage: Save to file with statistics
python hl7_parser.py data/sample.hl7 --output appointments.json --verbose

# Quality check: Strict mode with full validation metadata
python hl7_parser.py data/sample.hl7 --strict --validate --include-metadata
```

**Key CLI Options:**
- `--help`, `-h`: Manual page for this parser program.
- `--output`, `-o`: Write JSON results to a file.
- `--pretty`: Format JSON output for readability.
- `--strict`: Terminate immediately on any parsing or validation error.
- `--verbose`, `-v`: Display parsing statistics and success rates to stderr.
- `--validate`: Include explicit validation results in the JSON output.
- `--include-extended`: Include optional fields like phone, NPI, and department.

---

## 🧪 Running Tests

The project maintains 100% functional coverage for the SIU S12 specification.

```bash
# Install pytest
pip install pytest

# Run the complete test suite
PYTHONPATH=. pytest tests/ -v
```

---

## 🏛 High-Level Design Decisions

### Architecture
The project follows a modular, decoupled architecture:
- **`src/parser.py`**: The orchestration layer. It handles streaming I/O and implements the "Standards-First" extraction logic.
- **`src/models.py`**: The domain layer. Defines `Appointment`, `Patient`, and `Provider` data structures. It encapsulates validation logic and JSON serialization (`to_dict`).
- **`src/utils.py`**: The utility layer. Contains stateless, reusable functions for HL7-specific logic (timestamp normalization, name parsing, cleaning).
- **`src/exceptions.py`**: The error layer. Maintains a granular hierarchy of custom exceptions (e.g., `SegmentNotFoundError`) for precise error reporting and exit-code mapping.

### Standards-First Strategy
To handle the inconsistency in real-world HL7 implementations, the parser uses a priority-based extraction strategy:
1. **Opal Standard**: Checks fields defined in the Opal Integration Guide (e.g., SCH-11 component 4 for datetime).
2. **HL7 Base**: Falls back to official HL7 v2.x positions.
3. **Adaptive Logic**: As a last resort, heuristics search common legacy positions (e.g., checking SCH-6 or SCH-7 for dates).

---

## 💡 Assumptions and Tradeoffs

### Assumptions
1. **Message Type**: Optimized specifically for `SIU^S12`. While it will not crash for others (like `S14`, `S15`), it will only be able to parse for standard appointment notifications(`SIU^S12`).
2. **Encoding**: Assumes standard HL7 encoding characters. Delimiters are extracted dynamically from each message's MSH segment.
3. **Timezones**: Naive timestamps in HL7 are treated as UTC. Offset-aware values are correctly normalized to UTC ISO 8601.
4. **Data Integrity**: Valid appointments require either a unique system ID or both first and last names for the patient.

### Tradeoffs
- **Custom Parsing vs. Library**: We chose to build a manual parser instead of using `hl7apy` or `python-hl7`.
    - *Tradeoff*: More effort to maintain vs. **Zero dependencies** and complete control over the extraction priority logic.
- **Streaming over Batch**: All file processing uses a generator-based streaming approach.
    - *Tradeoff*: Slightly more complex I/O code vs. **Constant memory footprint**, allowing the tool to run on low-resource environments with massive datasets.
- **Lenient Default**: The parser is lenient by default, skipping invalid messages but continuing processing.
    - *Tradeoff*: Potential for partial data loss vs. **Higher system availability** in noisy production environments.

---

## 📄 Example JSON Output

```json
[
  {
    "appointment_id": "2196178",
    "appointment_datetime": "2011-06-17T08:45:00Z",
    "patient": {
      "id": "42",
      "first_name": "ZAPHOD",
      "last_name": "BEEBLEBROX",
      "dob": "1978-10-12",
      "gender": "M"
    },
    "provider": {
      "id": "1",
      "name": "Douglas Adams"
    },
    "location": "OFFICE",
    "reason": "reason for the appointment"
  }
]
```

---

## 🐳 Docker
Build and run the containerized parser:
```bash
docker build -t hl7-parser .
docker run --rm -v $(pwd)/data:/data hl7-parser /data/sample.hl7 --pretty --verbose
```

## 📂 Project Structure
```text
.
├── src/
│   ├── parser.py       # Core extraction engine
│   ├── models.py       # Appointment/Patient data classes
│   ├── utils.py        # HL7 formatting/normalization
│   └── exceptions.py   # Structured error hierarchy
├── tests/              # Full pytest suite
├── data/               # Example SIU messages
├── hl7_parser.py       # Production CLI entry point
├── Dockerfile          # Containerized deployment
└── README.md           # Project documentation
```
