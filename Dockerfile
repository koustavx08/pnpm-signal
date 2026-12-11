# Single-service image: React dashboard + FastAPI + Rust core.  docker build -t signal . && docker run -p 8000:8000 -e NVIDIA_API_KEY=... signal
FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM rust:1-slim AS core
WORKDIR /core
COPY rust/signal_native/ ./
RUN cargo build --release

FROM python:3.11-slim AS dilithium
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev
WORKDIR /src
COPY third_party/ third_party/
COPY native/ native/
RUN python native/dilithium/build.py

FROM python:3.11-slim
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt
COPY backend/ backend/
COPY --from=dilithium /src/native/dilithium/build/libdilithium3.so native/dilithium/build/libdilithium3.so
COPY --from=web /web/dist frontend/dist
COPY --from=core /core/target/release/libsignal_native.so rust/signal_native/target/release/libsignal_native.so
COPY --from=core /core/target/release/signal_verify rust/signal_native/target/release/signal_verify
ENV PORT=8000 PYTHONUNBUFFERED=1
# run unprivileged; the app only needs to write backend/.cache (forecast log)
RUN useradd --create-home --uid 10001 app && mkdir -p /app/backend/.cache && chown -R app /app/backend/.cache
USER app
WORKDIR /app/backend
EXPOSE 8000
CMD ["sh", "-c", "uvicorn signal_core.api:app --host 0.0.0.0 --port ${PORT}"]
