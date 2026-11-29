# Owner: Evans. Single container: builds the frontend, serves it from FastAPI on :8000.
# Build from the repo root:  docker compose -f deploy/docker-compose.yml up --build
# Secrets come from .env at RUN time (env_file); nothing secret is baked into the image.

FROM node:20-alpine AS web
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN if [ -f package-lock.json ]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DATABASE_URL=sqlite:////data/mapokezi.db \
    DATA_DIR=/data
WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt

COPY backend/ backend/
COPY config/ config/
COPY database/ database/
COPY deploy/entrypoint.sh deploy/entrypoint.sh
COPY --from=web /app/frontend/dist frontend/dist

# Run as an unprivileged user; only /data (the DB volume) is writable.
RUN useradd --system --uid 10001 --home /app mapokezi \
 && mkdir -p /data && chown mapokezi:mapokezi /data \
 && chmod 755 deploy/entrypoint.sh
USER mapokezi
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4).status == 200 else 1)"

ENTRYPOINT ["deploy/entrypoint.sh"]
