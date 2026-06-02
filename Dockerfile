FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FASTMCP_TRANSPORT_SECURITY__ENABLE_DNS_REBINDING_PROTECTION=false \
    DOCLING_MCP_V2_OUTPUT_DIR=/app/output \
    DOCLING_MCP_V2_MAX_INLINE_CHARS=200000

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       libreoffice \
       libglib2.0-0 \
       libgl1 \
       libmagic1 \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md /app/
COPY docling_mcp_v2 /app/docling_mcp_v2

RUN pip install --upgrade pip \
    && pip install .

RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/output \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8009

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8009/health', timeout=3)" || exit 1

CMD ["docling-mcp-v2", "--transport", "streamable-http", "--host", "0.0.0.0", "--port", "8009"]
