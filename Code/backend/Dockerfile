# HireSIGHT backend — production image for Oracle / any Linux VM
# Pin Bookworm so apt packages (OpenJDK, etc.) stay predictable
FROM python:3.10-slim-bookworm AS builder

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    make \
    cmake \
    pkg-config \
    libsndfile1-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt \
    && pip install --no-cache-dir --user imageio-ffmpeg

# ---------------------------------------------------------------------------
FROM python:3.10-slim-bookworm

WORKDIR /app

# Runtime OS deps: OCR, audio, coding sandbox, healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ffmpeg \
    tesseract-ocr \
    poppler-utils \
    libsndfile1 \
    gcc \
    g++ \
    openjdk-17-jdk-headless \
    nodejs \
    python3 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# App code + bundled data (models mounted at runtime)
COPY app/ ./app/
COPY data/ ./data/
COPY setup_enhanced_evaluation.py ./setup_enhanced_evaluation.py

RUN mkdir -p ./uploads ./models

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD curl -f http://localhost:8000/health || exit 1

# Env vars come from docker-compose env_file / -e / Oracle env — do NOT bake secrets
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
