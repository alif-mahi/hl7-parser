FROM python:3.9-slim

WORKDIR /app

# Install dependencies (pytest for tests)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# Set entrypoint to the parser script
ENTRYPOINT ["python3", "hl7_parser.py"]
