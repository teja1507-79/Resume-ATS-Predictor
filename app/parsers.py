"""Zero-dependency resume text extractors for TXT, DOCX, PDF, and RTF files."""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path

from app.models import ParseResult

MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB
SUPPORTED_EXTENSIONS = {".txt", ".md", ".docx", ".pdf", ".rtf"}


class ResumeParseError(ValueError):
    """Raised when a resume file cannot be parsed or is unsupported."""


def parse_resume_bytes(filename: str, data: bytes) -> ParseResult:
    """Extract readable plain text and ATS layout signals from uploaded bytes."""
    clean_name = Path(filename or "resume.txt").name
    ext = Path(clean_name).suffix.lower()

    if not data:
        raise ResumeParseError("The uploaded file is empty.")
    if len(data) > MAX_FILE_BYTES:
        raise ResumeParseError("File exceeds the 10 MB limit.")
    if ext not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise ResumeParseError(
            f"Unsupported file type '{ext or 'unknown'}'. Supported formats: {supported}."
        )

    if ext in {".txt", ".md"}:
        return _parse_text(clean_name, ext, data)
    if ext == ".docx":
        return _parse_docx(clean_name, data)
    if ext == ".pdf":
        return _parse_pdf(clean_name, data)
    return _parse_rtf(clean_name, data)


def _decode_bytes(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-16", "utf-8", "cp1252", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _parse_text(filename: str, ext: str, data: bytes) -> ParseResult:
    text = _normalize_text(_decode_bytes(data))
    if not text:
        raise ResumeParseError("The uploaded text file contains no readable content.")
    word_count = len(text.split())
    pages = max(1, round(word_count / 450))
    return ParseResult(
        text=text,
        filename=filename,
        file_type=ext.lstrip("."),
        file_size=len(data),
        extraction_method="plain-text",
        page_count_estimate=pages,
    )


def _parse_docx(filename: str, data: bytes) -> ParseResult:
    warnings: list[str] = []
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise ResumeParseError("Invalid or corrupted DOCX file.") from exc

    with archive:
        if "word/document.xml" not in archive.namelist():
            raise ResumeParseError("DOCX file is missing word/document.xml.")
        doc_xml = archive.read("word/document.xml")
        header_names = [
            name
            for name in archive.namelist()
            if re.fullmatch(r"word/header\d*\.xml", name)
        ]
        header_texts = [
            _extract_docx_xml_text(archive.read(name))[0] for name in header_names
        ]

    text, has_tables = _extract_docx_xml_text(doc_xml)
    text = _normalize_text(text)

    if has_tables:
        warnings.append(
            "Tables detected in DOCX. Many older ATS parsers scramble multi-column or table layouts; prefer standard single-column sections."
        )

    header_joined = _normalize_text("\n".join(t for t in header_texts if t.strip()))
    if header_joined:
        warnings.append(
            "Content found inside Word document header. Some ATS parsers ignore Word headers/footers—keep your name, email, and phone in the main body."
        )
        text = f"{header_joined}\n\n{text}".strip()

    if not text:
        raise ResumeParseError("No readable text found inside the DOCX file.")

    word_count = len(text.split())
    return ParseResult(
        text=text,
        filename=filename,
        file_type="docx",
        file_size=len(data),
        extraction_method="docx-xml",
        warnings=warnings,
        has_tables=has_tables,
        page_count_estimate=max(1, round(word_count / 450)),
    )


def _extract_docx_xml_text(xml_bytes: bytes) -> tuple[str, bool]:
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError as exc:
        raise ResumeParseError("Failed to parse DOCX XML content.") from exc

    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    has_tables = root.find(f".//{ns}tbl") is not None
    lines: list[str] = []

    for para in root.iter(f"{ns}p"):
        parts: list[str] = []
        is_list_item = para.find(f"{ns}pPr/{ns}numPr") is not None
        for elem in para.iter():
            if elem.tag == f"{ns}t" and elem.text:
                parts.append(elem.text)
            elif elem.tag == f"{ns}tab":
                parts.append("  ")
            elif elem.tag in (f"{ns}br", f"{ns}cr"):
                parts.append("\n")
        line = "".join(parts).strip()
        if line:
            if is_list_item and not line.startswith(("-", "*", "•")):
                line = f"- {line}"
            lines.append(line)

    return "\n".join(lines), has_tables


def _parse_rtf(filename: str, data: bytes) -> ParseResult:
    raw = _decode_bytes(data)
    if not raw.lstrip().startswith("{\\rtf"):
        raise ResumeParseError("Invalid RTF file header.")
    cleaned = re.sub(r"\\par[d]?", "\n", raw)
    cleaned = re.sub(r"\\tab", " ", cleaned)
    cleaned = re.sub(r"\\'([0-9a-fA-F]{2})", lambda m: bytes.fromhex(m.group(1)).decode("cp1252", "replace"), cleaned)
    cleaned = re.sub(r"\{\\\*[^}]*\}", "", cleaned)
    cleaned = re.sub(r"\\[a-zA-Z]+-?\d* ?", "", cleaned)
    cleaned = cleaned.replace("{", "").replace("}", "")
    text = _normalize_text(cleaned)
    if not text:
        raise ResumeParseError("No readable text found inside the RTF file.")
    return ParseResult(
        text=text,
        filename=filename,
        file_type="rtf",
        file_size=len(data),
        extraction_method="rtf-strip",
        page_count_estimate=max(1, round(len(text.split()) / 450)),
    )


def _parse_pdf(filename: str, data: bytes) -> ParseResult:
    if not data.lstrip().startswith(b"%PDF"):
        raise ResumeParseError("Invalid PDF file signature.")

    warnings: list[str] = []
    page_count = max(1, len(re.findall(rb"/Type\s*/Page\b(?!s)", data)))

    # Prefer pypdf if installed in the user's environment for full CMap/font support.
    try:
        import pypdf  # type: ignore

        reader = pypdf.PdfReader(io.BytesIO(data))
        pages_text = [page.extract_text() or "" for page in reader.pages]
        text = _normalize_text("\n\n".join(pages_text))
        page_count = max(1, len(reader.pages))
        method = "pypdf"
    except ImportError:
        text = _normalize_text(_extract_pdf_text_pure(data))
        method = "builtin-pdf-parser"

    if len(text.split()) < 15:
        warnings.append(
            "Very little selectable text was extracted from this PDF. It may be a scanned image PDF or use custom font encodings; ATS software often rejects image-only PDFs. Try pasting your resume text directly or installing pypdf (`pip install pypdf`)."
        )
        if not text:
            raise ResumeParseError(
                "Could not extract selectable text from this PDF (it may be scanned/image-based or use compressed font CMaps). Please upload a DOCX/TXT file or paste your resume text."
            )

    return ParseResult(
        text=text,
        filename=filename,
        file_type="pdf",
        file_size=len(data),
        extraction_method=method,
        warnings=warnings,
        page_count_estimate=page_count,
    )


def _extract_pdf_text_pure(data: bytes) -> str:
    """Best-effort pure-Python PDF text extraction (supports FlateDecode streams & ToUnicode CMaps)."""
    streams = _collect_pdf_streams(data)
    cmap = _build_tounicode_cmap(streams)
    chunks: list[str] = []

    for stream in streams:
        if b"BT" not in stream or b"ET" not in stream:
            continue
        for block in re.findall(rb"BT(.*?)ET", stream, flags=re.DOTALL):
            block_lines = _extract_text_operators(block, cmap)
            if block_lines:
                chunks.append("\n".join(block_lines))

    return "\n\n".join(chunks)


def _collect_pdf_streams(data: bytes) -> list[bytes]:
    streams: list[bytes] = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\n?endstream", data, flags=re.DOTALL):
        raw_stream = match.group(1)
        try:
            streams.append(zlib.decompress(raw_stream))
        except zlib.error:
            streams.append(raw_stream)
    return streams


def _build_tounicode_cmap(streams: list[bytes]) -> dict[bytes, str]:
    cmap: dict[bytes, str] = {}
    for stream in streams:
        if b"beginbfchar" not in stream and b"beginbfrange" not in stream:
            continue
        text = stream.decode("latin-1", errors="ignore")
        for section in re.findall(r"beginbfchar(.*?)endbfchar", text, flags=re.DOTALL):
            for src_hex, dst_hex in re.findall(r"<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>", section):
                cmap[bytes.fromhex(src_hex)] = _decode_cmap_unicode(dst_hex)
        for section in re.findall(r"beginbfrange(.*?)endbfrange", text, flags=re.DOTALL):
            for start_hex, end_hex, dst_hex in re.findall(
                r"<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>\s*<([0-9a-fA-F]+)>", section
            ):
                start_val = int(start_hex, 16)
                end_val = int(end_hex, 16)
                dst_val = int(dst_hex, 16)
                width = len(start_hex) // 2
                if end_val - start_val > 512:
                    continue
                for offset in range(end_val - start_val + 1):
                    src_bytes = (start_val + offset).to_bytes(width, "big")
                    cmap[src_bytes] = chr(dst_val + offset)
    return cmap


def _decode_cmap_unicode(hex_str: str) -> str:
    raw = bytes.fromhex(hex_str)
    if len(raw) % 2 == 0:
        try:
            return raw.decode("utf-16-be")
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1", errors="replace")


def _extract_text_operators(block: bytes, cmap: dict[bytes, str]) -> list[str]:
    lines: list[str] = []
    current: list[str] = []

    token_pattern = re.compile(
        rb"(\[(?:[^\[\]]|\((?:\\.|[^\\)])*\)|<[0-9a-fA-F\s]*>)*\]\s*TJ)|"
        rb"(\((?:\\.|[^\\)])*\)\s*(?:Tj|'|\" ))|"
        rb"(<[0-9a-fA-F\s]+>\s*(?:Tj|'))|"
        rb"(\bT\*\b|\bTd\b|\bTD\b)",
        flags=re.DOTALL,
    )

    for match in token_pattern.finditer(block):
        if match.group(1):  # [...] TJ
            array_bytes = match.group(1)
            for item in re.finditer(rb"(\((?:\\.|[^\\)])*\))|(<[0-9a-fA-F\s]+>)|(-?\d+(?:\.\d+)?)", array_bytes):
                if item.group(1):
                    current.append(_decode_pdf_literal(item.group(1)[1:-1]))
                elif item.group(2):
                    current.append(_decode_pdf_hex(item.group(2)[1:-1], cmap))
                elif item.group(3):
                    try:
                        if float(item.group(3)) < -180:
                            current.append(" ")
                    except ValueError:
                        pass
        elif match.group(2):  # (...) Tj or '
            inner = re.search(rb"\((.*)\)", match.group(2), flags=re.DOTALL)
            if inner:
                current.append(_decode_pdf_literal(inner.group(1)))
            if match.group(2).rstrip().endswith(b"'"):
                lines.append("".join(current).strip())
                current = []
        elif match.group(3):  # <...> Tj
            inner = re.search(rb"<([0-9a-fA-F\s]+)>", match.group(3))
            if inner:
                current.append(_decode_pdf_hex(inner.group(1), cmap))
        elif match.group(4):  # T*, Td, TD -> potential line break
            joined = "".join(current).strip()
            if joined:
                lines.append(joined)
                current = []

    trailing = "".join(current).strip()
    if trailing:
        lines.append(trailing)
    return [line for line in lines if line]


def _decode_pdf_literal(raw: bytes) -> str:
    out = bytearray()
    i = 0
    escapes = {
        ord("n"): ord("\n"),
        ord("r"): ord("\r"),
        ord("t"): ord("\t"),
        ord("b"): ord("\b"),
        ord("f"): ord("\f"),
        ord("("): ord("("),
        ord(")"): ord(")"),
        ord("\\"): ord("\\"),
    }
    while i < len(raw):
        ch = raw[i]
        if ch == ord("\\") and i + 1 < len(raw):
            nxt = raw[i + 1]
            if nxt in escapes:
                out.append(escapes[nxt])
                i += 2
                continue
            if ord("0") <= nxt <= ord("7"):
                oct_digits = raw[i + 1 : i + 4]
                m = re.match(rb"[0-7]{1,3}", oct_digits)
                if m:
                    out.append(int(m.group(0), 8) & 0xFF)
                    i += 1 + len(m.group(0))
                    continue
            if nxt in (ord("\r"), ord("\n")):
                i += 2
                continue
        out.append(ch)
        i += 1
    return out.decode("cp1252", errors="replace")


def _decode_pdf_hex(hex_bytes: bytes, cmap: dict[bytes, str]) -> str:
    cleaned = re.sub(rb"\s+", b"", hex_bytes).decode("ascii", errors="ignore")
    if len(cleaned) % 2 == 1:
        cleaned += "0"
    raw = bytes.fromhex(cleaned)
    if raw.startswith(b"\xfe\xff"):
        return raw[2:].decode("utf-16-be", errors="replace")
    if cmap:
        # Try 2-byte keys then 1-byte keys
        chars: list[str] = []
        i = 0
        while i < len(raw):
            if i + 2 <= len(raw) and raw[i : i + 2] in cmap:
                chars.append(cmap[raw[i : i + 2]])
                i += 2
            elif raw[i : i + 1] in cmap:
                chars.append(cmap[raw[i : i + 1]])
                i += 1
            else:
                chars.append(raw[i : i + 1].decode("cp1252", errors="replace"))
                i += 1
        return "".join(chars)
    return raw.decode("cp1252", errors="replace")
