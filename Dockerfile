FROM python:3.11-slim

WORKDIR /app

# System libraries needed by OpenCV headless & Pillow
RUN apt-get update && apt-get install -y --no-install-recommends \
    libglib2.0-0 \
    libgl1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY pyproject.toml .
COPY configs/ configs/
COPY src/ src/
COPY app/ app/
COPY tests/fixtures/demo_sample/ tests/fixtures/demo_sample/

ENV PYTHONPATH=/app/src \
    ORCA_UPLOAD_ONLY=1 \
    PYTHONUNBUFFERED=1

EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.orca_server:app --host 0.0.0.0 --port ${PORT:-7860}"]
