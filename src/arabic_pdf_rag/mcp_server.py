"""Zero-dependency Model Context Protocol (MCP) stdio server for arabic-pdf-rag.

Exposes Arabic PDF extraction, logical RTL detection/restoration, normalization,
and structural RAG chunking as standard MCP tools over JSON-RPC 2.0 stdio.

Run directly:
    arabic-pdf-rag-mcp
    python -m arabic_pdf_rag.mcp_server
"""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO

from . import __version__
from .chunker import ChunkingConfig, chunk_text
from .extractor import ArabicRAGExtractor, ExtractorBackend, RTLMode
from .normalizer import (
    NormalizationConfig,
    arabic_ratio,
    detect_rtl_orientation,
    normalize_arabic_text,
    restore_logical_arabic,
)
from .ocr_cleaner import OCRCleanConfig, clean_arabic_ocr_text

MCP_PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "extract_arabic_pdf",
        "description": (
            "Extract text from an Arabic or bilingual PDF file, automatically repair reversed RTL "
            "and Presentation Forms-B glyphs, and optionally return sentence/table-aware RAG chunks."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "pdf_path": {"type": "string", "description": "Absolute or relative path to the PDF file."},
                "backend": {
                    "type": "string",
                    "enum": ["pypdf", "pymupdf"],
                    "default": "pypdf",
                    "description": "PDF extraction backend.",
                },
                "rtl_mode": {
                    "type": "string",
                    "enum": ["auto", "logical", "visual", "visual_words"],
                    "default": "auto",
                },
                "chunk_size": {
                    "type": "integer",
                    "default": 0,
                    "description": "If > 0, return RAG chunks of up to chunk_size words; if 0, return pages.",
                },
                "overlap": {"type": "integer", "default": 50},
            },
            "required": ["pdf_path"],
        },
    },
    {
        "name": "normalize_arabic_text",
        "description": (
            "Clean and normalize Arabic text to canonical logical Unicode (NFKC-safe Shadda handling, "
            "removes Harakat/Tatweel/BiDi controls, normalizes Alef, optional digits/Teh Marbuta)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "restore_rtl": {"type": "boolean", "default": True},
                "normalize_arabic_digits": {"type": "boolean", "default": False},
                "normalize_teh_marbuta": {"type": "boolean", "default": False},
                "normalize_alef_maksura": {"type": "boolean", "default": False},
            },
            "required": ["text"],
        },
    },
    {
        "name": "detect_rtl_orientation",
        "description": "Detect whether raw Arabic text is logical, visual_words, or visual_line reversed.",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
    {
        "name": "chunk_arabic_text",
        "description": "Split Arabic/bilingual text into sentence-aware, table-preserving RAG chunks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "doc_id": {"type": "string", "default": "doc"},
                "page_number": {"type": "integer", "default": 1},
                "chunk_size": {"type": "integer", "default": 300},
                "overlap": {"type": "integer", "default": 40},
            },
            "required": ["text"],
        },
    },
    {
        "name": "clean_arabic_ocr_text",
        "description": (
            "Repair scanned Arabic OCR output: normalize Persian/Urdu variants, fix broken "
            "Arabic 'ال' and prefix spacing, collapse OCR character stuttering, and strip debris."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "restore_rtl": {"type": "boolean", "default": True},
                "repair_spacing": {"type": "boolean", "default": True},
                "filter_noise": {"type": "boolean", "default": True},
                "normalize_arabic_digits": {"type": "boolean", "default": False},
            },
            "required": ["text"],
        },
    },
]


def _call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    if name == "extract_arabic_pdf":
        pdf_path = str(arguments["pdf_path"])
        backend: ExtractorBackend = arguments.get("backend", "pypdf")
        rtl_mode: RTLMode = arguments.get("rtl_mode", "auto")
        chunk_size = int(arguments.get("chunk_size", 0))
        overlap = int(arguments.get("overlap", 50))

        extractor = ArabicRAGExtractor(backend=backend, rtl_mode=rtl_mode)
        pages = extractor.extract_pdf(pdf_path)
        if chunk_size > 0:
            chunks = extractor.chunk_document(pages, chunk_size=chunk_size, overlap=overlap)
            return {
                "page_count": len(pages),
                "chunk_count": len(chunks),
                "chunks": [
                    {"chunk_id": c.chunk_id, "page_number": c.page_number, "text": c.text, "metadata": c.metadata}
                    for c in chunks
                ],
            }
        return {
            "page_count": len(pages),
            "pages": [
                {
                    "page_number": p.page_number,
                    "detected_orientation": p.detected_orientation,
                    "was_reversed": p.was_reversed,
                    "arabic_ratio": p.arabic_ratio,
                    "clean_text": p.clean_text,
                }
                for p in pages
            ],
        }

    if name == "normalize_arabic_text":
        raw = str(arguments["text"])
        working = restore_logical_arabic(raw) if arguments.get("restore_rtl", True) else raw
        cfg = NormalizationConfig(
            normalize_arabic_digits=bool(arguments.get("normalize_arabic_digits", False)),
            normalize_teh_marbuta=bool(arguments.get("normalize_teh_marbuta", False)),
            normalize_alef_maksura=bool(arguments.get("normalize_alef_maksura", False)),
        )
        cleaned = normalize_arabic_text(working, config=cfg)
        return {
            "clean_text": cleaned,
            "detected_orientation": detect_rtl_orientation(raw),
            "arabic_ratio": round(arabic_ratio(cleaned), 4),
        }

    if name == "detect_rtl_orientation":
        raw = str(arguments["text"])
        orientation = detect_rtl_orientation(raw)
        return {
            "orientation": orientation,
            "is_reversed": orientation != "logical",
            "arabic_ratio": round(arabic_ratio(raw), 4),
        }

    if name == "chunk_arabic_text":
        chunk_cfg = ChunkingConfig(
            chunk_size=int(arguments.get("chunk_size", 300)),
            overlap=int(arguments.get("overlap", 40)),
        )
        chunks = chunk_text(
            str(arguments["text"]),
            doc_id=str(arguments.get("doc_id", "doc")),
            page_number=int(arguments.get("page_number", 1)),
            config=chunk_cfg,
        )
        return {
            "chunk_count": len(chunks),
            "chunks": [
                {"chunk_id": c.chunk_id, "page_number": c.page_number, "text": c.text, "metadata": c.metadata}
                for c in chunks
            ],
        }

    if name == "clean_arabic_ocr_text":
        ocr_cfg = OCRCleanConfig(
            restore_rtl=bool(arguments.get("restore_rtl", True)),
            repair_spacing=bool(arguments.get("repair_spacing", True)),
            filter_noise=bool(arguments.get("filter_noise", True)),
            normalize_arabic_digits=bool(arguments.get("normalize_arabic_digits", False)),
        )
        cleaned = clean_arabic_ocr_text(str(arguments["text"]), config=ocr_cfg)
        return {
            "cleaned_text": cleaned,
            "arabic_ratio": round(arabic_ratio(cleaned), 4),
        }

    raise ValueError(f"Unknown tool: {name!r}")


def handle_jsonrpc_message(message: dict[str, Any]) -> dict[str, Any] | None:
    """Process one MCP JSON-RPC 2.0 request and return a response dict (or None for notifications)."""
    method = message.get("method")
    msg_id = message.get("id")
    params = message.get("params") or {}

    if msg_id is None and isinstance(method, str) and method.startswith("notifications/"):
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "arabic-pdf-rag", "version": __version__},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": msg_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        tool_name = str(params.get("name", ""))
        arguments = params.get("arguments") or {}
        try:
            payload = _call_tool(tool_name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
                    "isError": False,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "content": [{"type": "text", "text": f"Error: {exc}"}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": msg_id,
        "error": {"code": -32601, "message": f"Method not found: {method!r}"},
    }


def serve_stdio(stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> None:
    """Run the line-delimited JSON-RPC 2.0 MCP server loop over stdio."""
    for raw_line in stdin:
        line = raw_line.lstrip("\ufeff").strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError as exc:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            stdout.write(json.dumps(err, ensure_ascii=False) + "\n")
            stdout.flush()
            continue

        response = handle_jsonrpc_message(request)
        if response is not None:
            stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            stdout.flush()


def main() -> None:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    serve_stdio()


if __name__ == "__main__":
    main()
