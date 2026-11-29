# Production image: FastAPI serving the built React frontend.
FROM node:24-alpine AS frontend
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
WORKDIR /app
COPY requirements.lock ./
RUN pip install --no-cache-dir -r requirements.lock
COPY backend/ backend/
COPY etl/ etl/
COPY scripts/ scripts/
COPY migrations/ migrations/
COPY config/ config/
COPY reports/ reports/
COPY --from=frontend /src/frontend/dist frontend/dist
RUN useradd --uid 10001 --create-home kerykeion \
    && mkdir -p artifacts data && chown -R kerykeion artifacts data
USER kerykeion
EXPOSE 8000
# Migrations are idempotent; apply them on every start, then serve.
# --proxy-headers only trusts X-Forwarded-* from FORWARDED_ALLOW_IPS (set in compose).
CMD ["sh", "-c", "python -m backend.cli migrate && exec uvicorn backend.app:app --host 0.0.0.0 --port 8000 --proxy-headers --workers 2"]
