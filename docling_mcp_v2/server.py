"""MCP server exposing Docling file-to-markdown tools."""

from typing import Annotated

import typer
from mcp.server.fastmcp import FastMCP
from pydantic import Field

from docling_mcp_v2.converter import (
    DOCX_EXTENSIONS,
    EXCEL_EXTENSIONS,
    PDF_EXTENSIONS,
    MarkdownConversionOutput,
    convert_doc_to_markdown as convert_legacy_doc_to_markdown,
    convert_to_markdown,
    convert_xmind_to_markdown as convert_xmind_archive_to_markdown,
)

mcp = FastMCP("docling-mcp-v2")
app = typer.Typer()


@mcp.tool(title="Convert PDF to Markdown")
def convert_pdf_to_markdown(
    source: Annotated[str, Field(description="Local PDF path or URL.")],
    output_dir: Annotated[
        str | None,
        Field(description="Optional directory where a .md file will be written."),
    ] = None,
    max_inline_chars: Annotated[
        int | None,
        Field(description="Maximum markdown characters returned inline. Use -1 for no limit."),
    ] = None,
) -> MarkdownConversionOutput:
    """Convert a PDF file to markdown using Docling."""
    return convert_to_markdown(source, PDF_EXTENSIONS, "PDF", output_dir, max_inline_chars)


@mcp.tool(title="Convert DOCX to Markdown")
def convert_docx_to_markdown(
    source: Annotated[str, Field(description="Local DOCX path or URL.")],
    output_dir: Annotated[
        str | None,
        Field(description="Optional directory where a .md file will be written."),
    ] = None,
    max_inline_chars: Annotated[
        int | None,
        Field(description="Maximum markdown characters returned inline. Use -1 for no limit."),
    ] = None,
) -> MarkdownConversionOutput:
    """Convert a DOCX file to markdown using Docling."""
    return convert_to_markdown(source, DOCX_EXTENSIONS, "DOCX", output_dir, max_inline_chars)


@mcp.tool(title="Convert DOC to Markdown")
def convert_doc_to_markdown(
    source: Annotated[str, Field(description="Local legacy DOC path or URL.")],
    output_dir: Annotated[
        str | None,
        Field(description="Optional directory where a .md file will be written."),
    ] = None,
    max_inline_chars: Annotated[
        int | None,
        Field(description="Maximum markdown characters returned inline. Use -1 for no limit."),
    ] = None,
) -> MarkdownConversionOutput:
    """Convert a legacy DOC file to markdown using LibreOffice and Docling."""
    return convert_legacy_doc_to_markdown(source, output_dir, max_inline_chars)


@mcp.tool(title="Convert Excel to Markdown")
def convert_excel_to_markdown(
    source: Annotated[str, Field(description="Local XLSX path or URL.")],
    output_dir: Annotated[
        str | None,
        Field(description="Optional directory where a .md file will be written."),
    ] = None,
    max_inline_chars: Annotated[
        int | None,
        Field(description="Maximum markdown characters returned inline. Use -1 for no limit."),
    ] = None,
) -> MarkdownConversionOutput:
    """Convert an Excel XLSX file to markdown using Docling."""
    return convert_to_markdown(source, EXCEL_EXTENSIONS, "Excel", output_dir, max_inline_chars)


@mcp.tool(title="Convert XMind to Markdown")
def convert_xmind_to_markdown(
    source: Annotated[str, Field(description="Local XMind path or URL.")],
    output_dir: Annotated[
        str | None,
        Field(description="Optional directory where a .md file will be written."),
    ] = None,
    max_inline_chars: Annotated[
        int | None,
        Field(description="Maximum markdown characters returned inline. Use -1 for no limit."),
    ] = None,
) -> MarkdownConversionOutput:
    """Convert an XMind archive to a markdown headings outline."""
    return convert_xmind_archive_to_markdown(source, output_dir, max_inline_chars)


@app.command()
def main(
    transport: str = "streamable-http",
    host: str = "0.0.0.0",
    port: int = 8009,
) -> None:
    """Run the Docling MCP v2 server."""
    mcp.settings.host = host
    mcp.settings.port = port
    if host == "0.0.0.0":
        mcp.settings.uvicorn_kwargs = {"trusted_hosts": ["*"]}
    mcp.run(transport=transport)


if __name__ == "__main__":
    app()
