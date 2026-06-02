import json
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from docling_mcp_v2.converter import (
    DOCX_EXTENSIONS,
    convert_doc_to_markdown,
    convert_to_markdown,
    convert_xmind_to_markdown,
)


def test_rejects_unexpected_extension() -> None:
    with pytest.raises(ValueError, match="DOCX conversion expects"):
        convert_to_markdown("report.pdf", DOCX_EXTENSIONS, "DOCX")


def test_converts_and_writes_markdown(tmp_path: Path) -> None:
    document = Mock()
    document.export_to_markdown.return_value = "# Report"
    result = Mock()
    result.document = document

    converter = Mock()
    converter.convert.return_value = result

    with patch("docling_mcp_v2.converter.get_converter", return_value=converter):
        output = convert_to_markdown(
            "report.docx",
            DOCX_EXTENSIONS,
            "DOCX",
            output_dir=str(tmp_path),
        )

    assert output.markdown == "# Report"
    assert output.output_file == str(tmp_path / "report.md")
    assert Path(output.output_file).read_text(encoding="utf-8") == "# Report"
    assert output.markdown_chars == 8
    assert not output.truncated


def test_doc_rejects_unexpected_extension() -> None:
    with pytest.raises(ValueError, match="DOC conversion expects"):
        convert_doc_to_markdown("report.docx")


def test_doc_converts_via_libreoffice_and_writes_original_name(
    tmp_path: Path,
) -> None:
    document = Mock()
    document.export_to_markdown.return_value = "# Legacy Report"
    result = Mock()
    result.document = document

    converter = Mock()
    converter.convert.return_value = result

    def fake_run(command: list[str], **_: object) -> Mock:
        outdir = Path(command[5])
        source = Path(command[6])
        (outdir / f"{source.stem}.docx").write_text("converted", encoding="utf-8")
        return Mock(returncode=0, stdout="", stderr="")

    with patch("docling_mcp_v2.converter.shutil.which", return_value="/usr/bin/libreoffice"):
        with patch("docling_mcp_v2.converter.subprocess.run", side_effect=fake_run):
            with patch("docling_mcp_v2.converter.get_converter", return_value=converter):
                output = convert_doc_to_markdown(
                    "legacy-report.doc",
                    output_dir=str(tmp_path),
                )

    converted_source = Path(converter.convert.call_args.args[0])
    assert converted_source.name == "legacy-report.docx"
    assert output.source == "legacy-report.doc"
    assert output.markdown == "# Legacy Report"
    assert output.output_file == str(tmp_path / "legacy-report.md")
    assert Path(output.output_file).read_text(encoding="utf-8") == "# Legacy Report"


def test_xmind_rejects_unexpected_extension() -> None:
    with pytest.raises(ValueError, match="XMind conversion expects"):
        convert_xmind_to_markdown("roadmap.pdf")


def test_xmind_content_json_to_headings(tmp_path: Path) -> None:
    xmind_file = tmp_path / "roadmap.xmind"
    content = [
        {
            "title": "Product Plan",
            "rootTopic": {
                "title": "Roadmap",
                "notes": {"plain": {"content": "Main planning board"}},
                "children": {
                    "attached": [
                        {"title": "Discovery"},
                        {
                            "title": "Build",
                            "children": {
                                "attached": [
                                    {
                                        "title": "Deep Task",
                                        "children": {
                                            "attached": [
                                                {
                                                    "title": "Level 5",
                                                    "children": {
                                                        "attached": [
                                                            {"title": "Level 6"},
                                                        ],
                                                    },
                                                },
                                            ],
                                        },
                                    }
                                ],
                            },
                        },
                    ],
                },
            },
        }
    ]
    with zipfile.ZipFile(xmind_file, "w") as archive:
        archive.writestr("content.json", json.dumps(content))

    output = convert_xmind_to_markdown(str(xmind_file), output_dir=str(tmp_path))

    assert output.markdown == (
        "# Product Plan\n"
        "## Roadmap\n"
        "\n"
        "Main planning board\n"
        "### Discovery\n"
        "### Build\n"
        "#### Deep Task\n"
        "##### Level 5\n"
        "###### Level 6\n"
    )
    assert output.output_file == str(tmp_path / "roadmap.md")
    assert Path(output.output_file).read_text(encoding="utf-8") == output.markdown


def test_xmind_content_xml_fallback_to_headings(tmp_path: Path) -> None:
    xmind_file = tmp_path / "legacy-map.xmind"
    content_xml = """<?xml version="1.0" encoding="UTF-8"?>
<xmap-content xmlns="urn:xmind:xmap:xmlns:content:2.0">
  <sheet>
    <title>Legacy Sheet</title>
    <topic>
      <title>Root</title>
      <notes><plain>Root note</plain></notes>
      <children>
        <topics type="attached">
          <topic><title>Child</title></topic>
        </topics>
      </children>
    </topic>
  </sheet>
</xmap-content>
"""
    with zipfile.ZipFile(xmind_file, "w") as archive:
        archive.writestr("content.xml", content_xml)

    output = convert_xmind_to_markdown(str(xmind_file))

    assert output.markdown == (
        "# Legacy Sheet\n"
        "## Root\n"
        "\n"
        "Root note\n"
        "### Child\n"
    )
    assert output.output_file is None
