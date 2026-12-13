FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c
WORKDIR /app
RUN pip install --no-cache-dir uv==0.10.0
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-cache
COPY app ./app
COPY pharmamatch ./pharmamatch
COPY model-manifest.json ./model-manifest.json
USER 65534:65534
CMD [".venv/bin/uvicorn","app.main:app","--host","0.0.0.0","--port","8182","--no-access-log"]
