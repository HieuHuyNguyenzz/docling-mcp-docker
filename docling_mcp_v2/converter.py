"""Shared conversion helpers built on top of Docling."""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass
from functools import lru_cache
from json import JSONDecodeError, loads
from pathlib import Path
from typing import Annotated, Any, Iterable
from urllib.parse import unquote, urlparse
from urllib.request import urlretrieve
from xml.etree import ElementTree

from docling.document_converter import DocumentConverter
from pydantic import Field

from docling_mcp_v2.settings import settings

PDF_EXTENSIONS = frozenset({".pdf"})
DOC_EXTENSIONS = frozenset({".doc"})
DOCX_EXTENSIONS = frozenset({".docx"})
EXCEL_EXTENSIONS = frozenset({".xlsx"})
XMIND_EXTENSIONS = frozenset({".xmind"})


@dataclass
class MarkdownConversionOutput:
    """Structured output returned by file-to-markdown tools."""

    source: Annotated[str, Field(description="Original local path or URL.")]
    markdown: Annotated[
        str,
        Field(description="Markdown content. May be truncated when max_inline_chars is set."),
    ]
    output_file: Annotated[
        str | None,
        Field(description="Markdown file path when the result was written to disk."),
    ]
    markdown_chars: Annotated[
        int,
        Field(description="Total number of characters in the full markdown output."),
    ]
    truncated: Annotated[
        bool,
        Field(description="Whether the returned markdown was truncated."),
    ]


@lru_cache(maxsize=1)
def get_converter() -> DocumentConverter:
    """Reuse a single converter instance across calls."""
    return DocumentConverter()


def convert_to_markdown(
    source: str,
    allowed_extensions: Iterable[str],
    document_kind: str,
    output_dir: str | None = None,
    max_inline_chars: int | None = None,
) -> MarkdownConversionOutput:
    """Convert a supported document into markdown using Docling."""
    clean_source = source.strip("\"'")
    _validate_extension(clean_source, allowed_extensions, document_kind)

    return _convert_docling_source_to_markdown(
        docling_source=clean_source,
        output_source=clean_source,
        output_dir=output_dir,
        max_inline_chars=max_inline_chars,
    )


def convert_doc_to_markdown(
    source: str,
    output_dir: str | None = None,
    max_inline_chars: int | None = None,
) -> MarkdownConversionOutput:
    """Convert a legacy DOC file to markdown through DOCX preprocessing."""
    clean_source = source.strip("\"'")
    _validate_extension(clean_source, DOC_EXTENSIONS, "DOC")

    libreoffice = shutil.which("libreoffice")
    if libreoffice is None:
        raise RuntimeError(
            "LibreOffice is required to convert legacy .doc files. "
            "Install libreoffice on the host or run this MCP server with Docker."
        )

    with tempfile.TemporaryDirectory(prefix="docling-mcp-v2-doc-") as tmp:
        tmpdir = Path(tmp)
        doc_source = _prepare_doc_source(clean_source, tmpdir)
        converted_docx = _convert_doc_to_docx(libreoffice, doc_source, tmpdir)

        return _convert_docling_source_to_markdown(
            docling_source=str(converted_docx),
            output_source=clean_source,
            output_dir=output_dir,
            max_inline_chars=max_inline_chars,
        )


def convert_xmind_to_markdown(
    source: str,
    output_dir: str | None = None,
    max_inline_chars: int | None = None,
) -> MarkdownConversionOutput:
    """Convert an XMind archive to markdown headings."""
    clean_source = source.strip("\"'")
    _validate_extension(clean_source, XMIND_EXTENSIONS, "XMind")

    with tempfile.TemporaryDirectory(prefix="docling-mcp-v2-xmind-") as tmp:
        tmpdir = Path(tmp)
        xmind_source = _prepare_remote_source(clean_source, tmpdir, "source.xmind")
        markdown = _parse_xmind_archive(xmind_source)

    output_file = _write_markdown(clean_source, markdown, output_dir)
    return _build_markdown_output(
        source=clean_source,
        markdown=markdown,
        output_file=output_file,
        max_inline_chars=max_inline_chars,
    )


def _convert_docling_source_to_markdown(
    docling_source: str,
    output_source: str,
    output_dir: str | None,
    max_inline_chars: int | None,
) -> MarkdownConversionOutput:
    result = get_converter().convert(docling_source)
    markdown = result.document.export_to_markdown()
    output_file = _write_markdown(output_source, markdown, output_dir)

    return _build_markdown_output(
        source=output_source,
        markdown=markdown,
        output_file=output_file,
        max_inline_chars=max_inline_chars,
    )


def _build_markdown_output(
    source: str,
    markdown: str,
    output_file: Path | None,
    max_inline_chars: int | None,
) -> MarkdownConversionOutput:
    inline_limit = settings.max_inline_chars if max_inline_chars is None else max_inline_chars
    truncated = inline_limit >= 0 and len(markdown) > inline_limit
    returned_markdown = markdown[:inline_limit] if truncated else markdown

    return MarkdownConversionOutput(
        source=source,
        markdown=returned_markdown,
        output_file=str(output_file) if output_file is not None else None,
        markdown_chars=len(markdown),
        truncated=truncated,
    )


def _validate_extension(
    source: str,
    allowed_extensions: Iterable[str],
    document_kind: str,
) -> None:
    allowed = frozenset(ext.lower() for ext in allowed_extensions)
    suffix = _source_suffix(source)

    if suffix not in allowed:
        expected = ", ".join(sorted(allowed))
        raise ValueError(
            f"{document_kind} conversion expects one of: {expected}. "
            f"Received source with extension: {suffix or '<missing>'}."
        )


def _prepare_doc_source(source: str, tmpdir: Path) -> Path:
    return _prepare_remote_source(source, tmpdir, "source.doc")


def _prepare_remote_source(source: str, tmpdir: Path, filename: str) -> Path:
    parsed = urlparse(source)
    if parsed.scheme in {"http", "https"}:
        download_path = tmpdir / filename
        urlretrieve(source, str(download_path))
        return download_path

    return Path(source)


def _convert_doc_to_docx(libreoffice: str, source: Path, tmpdir: Path) -> Path:
    completed = subprocess.run(
        [
            libreoffice,
            "--headless",
            "--convert-to",
            "docx",
            "--outdir",
            str(tmpdir),
            str(source),
        ],
        capture_output=True,
        check=False,
        text=True,
    )

    if completed.returncode != 0:
        details = (completed.stderr or completed.stdout or "").strip()
        raise RuntimeError(
            "LibreOffice failed to convert the .doc file to .docx."
            + (f" Details: {details}" if details else "")
        )

    converted = tmpdir / f"{source.stem}.docx"
    if not converted.exists():
        candidates = sorted(tmpdir.glob("*.docx"))
        if candidates:
            return candidates[0]
        raise RuntimeError(
            "LibreOffice completed but did not produce a .docx file for Docling."
        )

    return converted


def _parse_xmind_archive(source: Path) -> str:
    try:
        with zipfile.ZipFile(source) as archive:
            names = set(archive.namelist())
            if "content.json" in names:
                return _parse_xmind_content_json(archive.read("content.json"))
            if "content.xml" in names:
                return _parse_xmind_content_xml(archive.read("content.xml"))
    except (OSError, zipfile.BadZipFile) as exc:
        raise RuntimeError("Invalid XMind archive. Could not read the .xmind file.") from exc

    raise RuntimeError("Invalid XMind archive. Missing content.json or content.xml.")


def _parse_xmind_content_json(payload: bytes) -> str:
    try:
        sheets = loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, JSONDecodeError) as exc:
        raise RuntimeError("Invalid XMind archive. Could not parse content.json.") from exc

    if not isinstance(sheets, list):
        raise RuntimeError("Invalid XMind archive. content.json is not a sheet list.")

    lines: list[str] = []
    for sheet in sheets:
        if not isinstance(sheet, dict):
            continue
        sheet_title = _xmind_text(sheet.get("title")) or "Untitled Sheet"
        topic = sheet.get("rootTopic")
        if not isinstance(topic, dict):
            continue
        lines.append(f"# {sheet_title}")
        _render_json_topic(topic, 2, lines)
        lines.append("")

    return _finalize_xmind_markdown(lines)


def _render_json_topic(topic: dict[str, Any], level: int, lines: list[str]) -> None:
    title = _xmind_text(topic.get("title"))
    if title:
        _append_outline_line(lines, level, title)

    note = _extract_json_note(topic.get("notes"))
    if note:
        lines.append("")
        lines.append(note)

    for child in _json_child_topics(topic):
        _render_json_topic(child, level + 1, lines)


def _json_child_topics(topic: dict[str, Any]) -> Iterable[dict[str, Any]]:
    children = topic.get("children")
    if isinstance(children, dict):
        attached = children.get("attached")
        if isinstance(attached, list):
            for item in attached:
                if isinstance(item, dict):
                    yield item


def _extract_json_note(notes: object) -> str | None:
    if not isinstance(notes, dict):
        return None
    plain = notes.get("plain")
    if isinstance(plain, dict):
        return _xmind_text(plain.get("content"))
    return _xmind_text(notes.get("content"))


def _parse_xmind_content_xml(payload: bytes) -> str:
    try:
        root = ElementTree.fromstring(payload)
    except ElementTree.ParseError as exc:
        raise RuntimeError("Invalid XMind archive. Could not parse content.xml.") from exc

    lines: list[str] = []
    for sheet in root.findall(".//{*}sheet"):
        sheet_title = _xml_title(sheet) or "Untitled Sheet"
        topic = sheet.find("{*}topic")
        if topic is None:
            continue
        lines.append(f"# {sheet_title}")
        _render_xml_topic(topic, 2, lines)
        lines.append("")

    return _finalize_xmind_markdown(lines)


def _render_xml_topic(topic: ElementTree.Element, level: int, lines: list[str]) -> None:
    title = _xml_title(topic)
    if title:
        _append_outline_line(lines, level, title)

    note = _xml_plain_note(topic)
    if note:
        lines.append("")
        lines.append(note)

    for child in topic.findall("./{*}children/{*}topics/{*}topic"):
        _render_xml_topic(child, level + 1, lines)


def _append_outline_line(lines: list[str], level: int, title: str) -> None:
    if level <= 6:
        lines.append(f"{'#' * level} {title}")
        return

    indent = "  " * (level - 7)
    lines.append(f"{indent}- {title}")


def _xml_title(element: ElementTree.Element) -> str | None:
    title = element.find("{*}title")
    return _xmind_text(title.text if title is not None else None)


def _xml_plain_note(topic: ElementTree.Element) -> str | None:
    plain = topic.find("./{*}notes/{*}plain")
    return _xmind_text(plain.text if plain is not None else None)


def _xmind_text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text or None


def _finalize_xmind_markdown(lines: list[str]) -> str:
    markdown = "\n".join(lines).strip()
    if not markdown:
        raise RuntimeError("Invalid XMind archive. No readable topics were found.")
    return markdown + "\n"


def _source_suffix(source: str) -> str:
    parsed = urlparse(source)
    path = unquote(parsed.path if parsed.scheme else source)
    return Path(path).suffix.lower()


def _write_markdown(
    source: str,
    markdown: str,
    output_dir: str | None,
) -> Path | None:
    if output_dir is None:
        return None

    directory = Path(output_dir) if output_dir else settings.output_dir
    directory.mkdir(parents=True, exist_ok=True)

    parsed = urlparse(source)
    raw_name = Path(unquote(parsed.path if parsed.scheme else source)).stem or "document"
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", raw_name).strip(".-") or "document"
    output_file = directory / f"{safe_name}.md"
    output_file.write_text(markdown, encoding="utf-8")
    return output_file
