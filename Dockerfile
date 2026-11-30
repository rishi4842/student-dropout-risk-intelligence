# ==============================================================================
# Multi-Stage Production Dockerfile for Student Retention Intelligence SaaS
# Combines Next.js 14 Frontend + FastAPI ML/TreeSHAP/RAG Backend in One Container
# ==============================================================================

# Stage 1: Build Next.js Production Assets
FROM node:20-bookworm-slim AS node_builder
WORKDIR /app/frontend

COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
ENV NEXT_TELEMETRY_DISABLED=1
ENV BACKEND_INTERNAL_URL=http://127.0.0.1:8000
RUN npm run build

# Stage 2: Production Runtime with Python 3.11 & Node.js 20
FROM python:3.11-slim-bookworm

LABEL maintainer="Retention Intelligence Team"
LABEL description="AI Student Success & Retention SaaS Platform"

# Install Node.js 20 runtime and system utilities
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    gnupg \
    build-essential \
    && mkdir -p /etc/apt/keyrings \
    && curl -fsSL https://deb.nodesource.com/gpgkey/nodesource-repo.gpg.key | gpg --dearmor -o /etc/apt/keyrings/nodesource.gpg \
    && echo "deb [signed-by=/etc/apt/keyrings/nodesource.gpg] https://deb.nodesource.com/node_20.x nodistro main" | tee /etc/apt/sources.list.d/nodesource.list \
    && apt-get update && apt-get install -y nodejs \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python backend dependencies
COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy backend application, data, models, reports, and scripts
COPY backend/ backend/
COPY src/ src/
COPY models/ models/
COPY reports/ reports/
COPY data/ data/
COPY scripts/ scripts/
COPY alembic.ini ./
COPY .env.example .env

# Copy compiled Next.js bundle and node_modules from builder
COPY --from=node_builder /app/frontend /app/frontend

RUN chmod +x scripts/start_production.sh

# Expose default HTTP port
EXPOSE 8080

ENV ENVIRONMENT=production
ENV PORT=8080
ENV BACKEND_INTERNAL_URL=http://127.0.0.1:8000

# Start unified production platform
CMD ["./scripts/start_production.sh"]
