FROM python:3.11-slim

WORKDIR /app

# Install system dependencies for scikit-learn
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app ./app
COPY ml ./ml

# Create models directory and set permissions
RUN mkdir -p /models && chown -R root:root /app
RUN chmod -R 755 /app

# Expose port
EXPOSE 8001

# Run the ML service
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
