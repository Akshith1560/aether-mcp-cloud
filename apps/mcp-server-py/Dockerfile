FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.11.6 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=secret,id=ca,target=/tmp/ca.pem \
    if [ -f /tmp/ca.pem ]; then export SSL_CERT_FILE=/tmp/ca.pem; fi && \
    uv sync --frozen --no-dev --no-install-project

FROM python:3.12-slim AS runtime
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY --chown=65532:65532 src ./src
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1 HOST=0.0.0.0 PORT=8000
USER 65532:65532

FROM runtime AS media
USER root
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg blender && apt-get clean
USER 65532:65532
CMD ["/app/.venv/bin/python", "-m", "aether_mcp.worker"]

FROM runtime AS api
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ['PORT'] + '/readyz', timeout=3)"
CMD ["/app/.venv/bin/python", "-m", "aether_mcp"]
