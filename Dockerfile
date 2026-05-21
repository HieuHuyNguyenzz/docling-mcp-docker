# syntax=docker/dockerfile:1.7

FROM python:3.12-slim AS runtime

ARG HTTP_PROXY
ARG HTTPS_PROXY
ARG NO_PROXY
ARG http_proxy
ARG https_proxy
ARG no_proxy

ENV HTTP_PROXY=${HTTP_PROXY} \
    HTTPS_PROXY=${HTTPS_PROXY} \
    NO_PROXY=${NO_PROXY} \
    http_proxy=${http_proxy} \
    https_proxy=${https_proxy} \
    no_proxy=${no_proxy} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FASTMCP_TRANSPORT_SECURITY__ENABLE_DNS_REBINDING_PROTECTION=false \
    DOCLING_CONVERSION_MODE=local \
    DOCLING_MCP_KEEP_IMAGES=false \
    DOCLING_MCP_DO_OCR=true \
    DOCLING_MCP_DO_TABLE_STRUCTURE=true

WORKDIR /app

# Runtime deps needed by docling local conversion stack
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       libglib2.0-0 \
       libgl1 \
       libmagic1 \
    && rm -rf /var/lib/apt/lists/*

# Install package from source in this repo with local extra
COPY pyproject.toml README.md /app/
COPY docling_mcp /app/docling_mcp
RUN pip install --upgrade pip \
    && pip install '.[local]'

# Non-root runtime user
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/_cache \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8009

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8009/health', timeout=3)" || exit 1

CMD ["docling-mcp-server", "--transport", "streamable-http", "--host", "0.0.0.0", "--port", "8009"]
