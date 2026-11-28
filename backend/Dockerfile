FROM python:3.12-slim

# Install system dependencies for PostGIS / psycopg2
# Note: libgdal-dev is replaced with libgdal35t64 (runtime only) + libgeos-dev
# to avoid pulling the full GDAL build toolchain into the image.
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    libgeos-dev \
    libgdal-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies first (better layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
