# ─── MedFlow AI — Production Dockerfile ───────────────────────────────────────
# Multi-stage aware, tesseract + poppler ready, non-root user for security.

FROM python:3.11-slim

# ── System dependencies ────────────────────────────────────────────────────────
# tesseract-ocr  → pytesseract (OCR on scanned PDFs)
# poppler-utils  → pdf2image (PDF-to-image conversion)
# libgomp1       → required by some scipy/numpy variants
# curl           → used by startup.sh health checks
RUN apt-get update && apt-get install -y --no-install-recommends \
        tesseract-ocr \
        tesseract-ocr-eng \
        poppler-utils \
        libgomp1 \
        curl \
        gcc \
        g++ \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# ── Working directory ─────────────────────────────────────────────────────────
WORKDIR /app

# ── Install Python deps first (layer cache friendly) ─────────────────────────
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# ── Copy source code ───────────────────────────────────────────────────────────
COPY . .

# ── Create runtime directories ─────────────────────────────────────────────────
RUN mkdir -p logs cache data \
    && chmod +x startup.sh

# ── Non-root user for security ─────────────────────────────────────────────────
RUN groupadd -r medflow && useradd -r -g medflow medflow \
    && chown -R medflow:medflow /app
USER medflow

# ── Environment defaults ───────────────────────────────────────────────────────
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app \
    PORT=8080

# ── Expose Streamlit port (Railway will map $PORT) ─────────────────────────────
EXPOSE 8080

# ── Entrypoint ─────────────────────────────────────────────────────────────────
CMD ["bash", "startup.sh"]
