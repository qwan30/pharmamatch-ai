FROM ghcr.io/astral-sh/uv:0.10.0@sha256:78a7ff97cd27b7124a5f3c2aefe146170793c56a1e03321dd31a289f6d82a04f AS uv
FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c AS build
WORKDIR /app
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-cache --no-python-downloads

FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 MODEL_MODE=stub CALIBRATED_AUTO_ENABLED=false
COPY --from=build /app/.venv ./.venv
COPY pharmamatch ./pharmamatch
COPY model-manifest.json ./model-manifest.json
USER 65534:65534
HEALTHCHECK --interval=30s --timeout=8s --start-period=20s CMD [".venv/bin/python", "-c", "from socket import gethostname; from pharmamatch.workers.celery_app import celery_app; node = 'celery@' + gethostname(); reply = celery_app.control.inspect(destination=[node], timeout=3).ping(); raise SystemExit(0 if reply and reply.get(node) == {'ok':'pong'} else 1)"]
CMD [".venv/bin/celery", "-A", "pharmamatch.workers.celery_app", "worker", "-Q", "general,eval", "--concurrency=1", "--without-gossip", "--without-mingle", "--loglevel=info"]
