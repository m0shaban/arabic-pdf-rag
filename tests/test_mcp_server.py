"""End-to-end stdio JSON-RPC 2.0 MCP server tests for arabic-pdf-rag."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

FIXTURE_PDF = Path(__file__).parent / "fixtures" / "sample_arabic_harfbuzz.pdf"


def test_mcp_stdio_roundtrip_initialize_list_and_call() -> None:
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "normalize_arabic_text",
                "arguments": {"text": "تُطبَّقُ الصلاحيات في ٢٠٢٦", "normalize_arabic_digits": True},
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "extract_arabic_pdf",
                "arguments": {"pdf_path": str(FIXTURE_PDF), "chunk_size": 80, "overlap": 15},
            },
        },
    ]
    stdin_payload = "\n".join(json.dumps(r, ensure_ascii=False) for r in requests) + "\n"

    proc = subprocess.run(
        [sys.executable, "-m", "arabic_pdf_rag.mcp_server"],
        input=stdin_payload,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=20,
    )
    responses = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    assert len(responses) == 4  # notification emits no response

    assert responses[0]["result"]["serverInfo"]["name"] == "arabic-pdf-rag"
    tool_names = {t["name"] for t in responses[1]["result"]["tools"]}
    assert {"extract_arabic_pdf", "normalize_arabic_text", "detect_rtl_orientation", "chunk_arabic_text"} <= tool_names

    norm_data = json.loads(responses[2]["result"]["content"][0]["text"])
    assert norm_data["clean_text"] == "تطبق الصلاحيات في 2026"

    pdf_data = json.loads(responses[3]["result"]["content"][0]["text"])
    assert pdf_data["page_count"] == 2
    assert pdf_data["chunk_count"] >= 2
    assert any("تقرير تقييم انظمة الاسترجاع" in c["text"] for c in pdf_data["chunks"])
