"""Tests for TXT, DOCX, PDF, and RTF resume parsing."""

from __future__ import annotations

import io
import unittest
import zipfile
import zlib

from app.parsers import ResumeParseError, parse_resume_bytes


def _build_minimal_docx(body_xml: str, header_xml: str | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "<Types></Types>")
        zf.writestr("word/document.xml", body_xml)
        if header_xml:
            zf.writestr("word/header1.xml", header_xml)
    return buf.getvalue()


def _build_minimal_pdf(text_lines: list[str]) -> bytes:
    commands = ["BT", "/F1 12 Tf", "72 720 Td"]
    for idx, line in enumerate(text_lines):
        escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        if idx > 0:
            commands.append("0 -16 Td")
        commands.append(f"({escaped}) Tj")
    commands.append("ET")
    stream_bytes = zlib.compress("\n".join(commands).encode("latin-1"))

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /Contents 4 0 R >> endobj\n",
        b"4 0 obj << /Length "
        + str(len(stream_bytes)).encode("ascii")
        + b" /Filter /FlateDecode >> stream\n"
        + stream_bytes
        + b"\nendstream endobj\n",
    ]
    header = b"%PDF-1.4\n"
    body = b"".join(objects)
    return header + body + b"%%EOF"


class TestParsers(unittest.TestCase):
    def test_parse_txt_resume(self) -> None:
        raw = b"Jane Doe\njane@example.com\nWork Experience\n- Built Python APIs."
        res = parse_resume_bytes("resume.txt", raw)
        self.assertEqual(res.file_type, "txt")
        self.assertIn("Jane Doe", res.text)
        self.assertEqual(res.warnings, [])

    def test_parse_docx_with_table_and_header_warning(self) -> None:
        body_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:body>"
            "<w:p><w:r><w:t>Work Experience</w:t></w:r></w:p>"
            "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Python Developer</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
            "</w:body></w:document>"
        )
        header_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            "<w:p><w:r><w:t>Jane Doe | jane@example.com</w:t></w:r></w:p>"
            "</w:hdr>"
        )
        docx_bytes = _build_minimal_docx(body_xml, header_xml=header_xml)
        res = parse_resume_bytes("candidate.docx", docx_bytes)
        self.assertEqual(res.file_type, "docx")
        self.assertTrue(res.has_tables)
        self.assertIn("Python Developer", res.text)
        self.assertIn("jane@example.com", res.text)
        self.assertEqual(len(res.warnings), 2)

    def test_parse_pdf_flatedecode_stream(self) -> None:
        pdf_bytes = _build_minimal_pdf(
            [
                "Sam Rivera",
                "sam.rivera@example.com | +1 555-234-5678",
                "Work Experience",
                "- Built Python microservices and PostgreSQL pipelines for 50k users.",
                "Skills: Python, SQL, Docker, AWS, Git",
                "Education: B.S. Computer Science 2018 - 2022",
            ]
        )
        res = parse_resume_bytes("sam_resume.pdf", pdf_bytes)
        self.assertEqual(res.file_type, "pdf")
        self.assertIn("Sam Rivera", res.text)
        self.assertIn("PostgreSQL", res.text)
        self.assertEqual(res.page_count_estimate, 1)

    def test_parse_rtf_resume(self) -> None:
        rtf = rb"{\rtf1\ansi\deff0 {\b John Smith}\par john@example.com\par Skills: Python, SQL}"
        res = parse_resume_bytes("john.rtf", rtf)
        self.assertEqual(res.file_type, "rtf")
        self.assertIn("John Smith", res.text)
        self.assertIn("Python", res.text)

    def test_rejects_unsupported_and_empty_files(self) -> None:
        with self.assertRaises(ResumeParseError):
            parse_resume_bytes("empty.txt", b"")
        with self.assertRaises(ResumeParseError):
            parse_resume_bytes("photo.png", b"\x89PNG\r\n\x1a\n")
        with self.assertRaises(ResumeParseError):
            parse_resume_bytes("broken.docx", b"not a zip")


if __name__ == "__main__":
    unittest.main()
