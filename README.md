# Docling MCP v2

A lightweight MCP server for converting files to Markdown with Docling.

## Tools

- `convert_pdf_to_markdown`: converts `.pdf` files to Markdown.
- `convert_doc_to_markdown`: converts legacy `.doc` files to Markdown.
- `convert_docx_to_markdown`: converts `.docx` files to Markdown.
- `convert_excel_to_markdown`: converts `.xlsx` files to Markdown.
- `convert_xmind_to_markdown`: converts `.xmind` files to a Markdown headings outline.

Each tool accepts:

- `source`: local file path or URL.
- `output_dir`: optional directory to write a `.md` file.
- `max_inline_chars`: optional response limit for inline Markdown. Use `-1` for no limit.

Legacy `.doc` conversion uses LibreOffice as a bridge to create a temporary `.docx`
file, then uses Docling as the core engine to export Markdown.

XMind files are zipped mind-map archives, so `.xmind` conversion parses the archive
directly with Python standard library support. PDF, DOC, DOCX, and XLSX conversion
remain Docling-based.

## Run Locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install '.[dev]'
docling-mcp-v2 --transport streamable-http --host 0.0.0.0 --port 8009
```

MCP endpoint:

```text
http://localhost:8009/mcp
```

For stdio clients:

```bash
docling-mcp-v2 --transport stdio
```

## Run With Docker

```bash
docker compose up -d --build
```

MCP endpoint:

```text
http://SERVER_IP:8009/mcp
```

## Example MCP Config

```json
{
  "mcpServers": {
    "docling-markdown": {
      "type": "streamable-http",
      "url": "http://SERVER_IP:8009/mcp"
    }
  }
}
```

## Environment

- `DOCLING_MCP_V2_OUTPUT_DIR`: default output directory when an empty `output_dir` is passed.
- `DOCLING_MCP_V2_MAX_INLINE_CHARS`: default inline Markdown character limit. Default: `200000`.
