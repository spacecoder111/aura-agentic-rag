# ============================================================
# Stage 1: Build React 19 + TypeScript + Three.js Frontend
# ============================================================
FROM node:22-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ============================================================
# Stage 2: Lightweight Python 3.12 + Tesseract OCR Runtime
# ============================================================
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000

WORKDIR /app

# Install Tesseract OCR + OpenMP runtime for scanned PDF & image OCR
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY RAG/requirements.txt ./RAG/requirements.txt
RUN pip install --upgrade pip && pip install -r ./RAG/requirements.txt

COPY OCR/ ./OCR/
COPY RAG/ ./RAG/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Ensure writable data directory
RUN mkdir -p /app/RAG/data

EXPOSE 8000

CMD ["sh", "-c", "uvicorn api.main:app --app-dir RAG --host 0.0.0.0 --port ${PORT:-8000}"]
