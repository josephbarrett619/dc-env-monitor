FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE /app/
COPY src /app/src
COPY config /app/config
RUN pip install --no-cache-dir /app

EXPOSE 9108
USER nobody
CMD ["dc-env-monitor", "--config", "/app/config/example.yaml", "serve"]
