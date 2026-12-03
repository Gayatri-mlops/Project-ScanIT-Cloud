FROM node:22-bookworm-slim AS frontend-build

WORKDIR /build
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*

WORKDIR /app/backend

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=frontend-build /build/dist /app/frontend/dist

ENV PYTHONUNBUFFERED=1
ENV PYTHONUTF8=1

EXPOSE 8000

CMD ["sh", "-c", "python scripts/bootstrap_reference_db.py && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
