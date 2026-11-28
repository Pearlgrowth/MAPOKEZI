# Owner: Evans. Single container: builds the frontend, serves it from FastAPI on :8000.
FROM node:20-alpine AS web
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY config/ config/
COPY database/ database/
COPY --from=web /app/frontend/dist frontend/dist
EXPOSE 8000
# TODO(evans): init_db + seed only when DEMO_MODE=true; persist DB on a volume.
CMD ["sh", "-c", "python -m backend.app.init_db && uvicorn backend.app.main:app --host 0.0.0.0 --port 8000"]
