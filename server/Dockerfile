# Rakez Cloud - optional self-hosted sync server (stdlib only)
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    RAKEZ_CLOUD_DATA=/data \
    RAKEZ_CLOUD_HOST=0.0.0.0 \
    RAKEZ_CLOUD_PORT=8080

WORKDIR /app
COPY . /app/server

# run unprivileged; /data is the volume that holds cloud.db
RUN useradd --system --uid 10001 --home-dir /app rakez \
 && mkdir -p /data \
 && chown -R rakez:rakez /app /data

USER rakez
EXPOSE 8080
VOLUME ["/data"]

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
  CMD ["python", "-m", "server.healthcheck"]

CMD ["python", "-m", "server"]
