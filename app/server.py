"""HTTP server and REST API for the Resume ATS Score & Improvement Analyzer."""

from __future__ import annotations

import json
import mimetypes
from email.parser import BytesParser
from email.policy import default as email_policy
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from app.analyzer import ROLE_PROFILES, analyze_resume
from app.models import ParseResult
from app.parsers import MAX_FILE_BYTES, ResumeParseError, parse_resume_bytes

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"
SAMPLES_DIR = BASE_DIR / "samples"

SAMPLE_JOB_DESCRIPTION = """Senior Backend Software Engineer
Responsibilities:
- Design and scale distributed REST APIs and microservices in Python and PostgreSQL.
- Containerize services with Docker and Kubernetes on AWS; automate CI/CD pipelines.
- Improve latency, observability, and reliability through unit testing and system design reviews.
Requirements:
- 4+ years of experience with Python, SQL, PostgreSQL, Docker, Kubernetes, and AWS.
- Strong background in REST API design, microservices, CI/CD, Git, Linux, and Agile delivery.
"""


def parse_multipart_form(content_type: str, body: bytes) -> tuple[dict[str, str], dict[str, tuple[str, bytes]]]:
    """Parse multipart/form-data without deprecated cgi module."""
    raw_message = (
        f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin-1")
        + body
    )
    msg = BytesParser(policy=email_policy).parsebytes(raw_message)
    if not msg.is_multipart():
        raise ValueError("Invalid multipart request body.")

    fields: dict[str, str] = {}
    files: dict[str, tuple[str, bytes]] = {}
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        if filename is not None:
            files[name] = (filename, payload)
        else:
            charset = part.get_content_charset() or "utf-8"
            fields[name] = payload.decode(charset, errors="replace")
    return fields, files


class ATSRequestHandler(BaseHTTPRequestHandler):
    """Serves static UI assets and ATS analysis endpoints."""

    server_version = "ResumeATSAnalyzer/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # Keep console output concise
        return

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            self._serve_file(STATIC_DIR / "index.html", "text/html; charset=utf-8")
            return
        if path.startswith("/static/"):
            rel = unquote(path[len("/static/"):])
            target = (STATIC_DIR / rel).resolve()
            if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Static asset not found."})
                return
            mime, _ = mimetypes.guess_type(str(target))
            self._serve_file(target, f"{mime or 'application/octet-stream'}; charset=utf-8")
            return
        if path == "/api/health":
            self._send_json(HTTPStatus.OK, {"status": "ok"})
            return
        if path == "/api/roles":
            roles = [
                {"key": key, "label": val["label"], "keyword_count": len(val["keywords"])}
                for key, val in ROLE_PROFILES.items()
            ]
            self._send_json(HTTPStatus.OK, {"roles": roles})
            return
        if path == "/api/samples":
            samples = self._load_samples()
            self._send_json(
                HTTPStatus.OK,
                {"samples": samples, "sample_job_description": SAMPLE_JOB_DESCRIPTION.strip()},
            )
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found."})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path != "/api/analyze":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Endpoint not found."})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length header."})
            return

        if content_length <= 0:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Request body is empty."})
            return
        if content_length > MAX_FILE_BYTES + (2 * 1024 * 1024):
            self._send_json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "Payload too large (max 10 MB file)."})
            return

        body = self.rfile.read(content_length)
        content_type = self.headers.get("Content-Type", "")

        try:
            parse_result, job_description, target_role = self._extract_analyze_inputs(
                content_type, body
            )
            report = analyze_resume(
                parse_result,
                job_description=job_description,
                target_role=target_role,
            )
            self._send_json(HTTPStatus.OK, report)
        except ResumeParseError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        except Exception as exc:  # pragma: no cover - defensive fallback
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": f"Unexpected server error: {exc}"},
            )

    def _extract_analyze_inputs(
        self, content_type: str, body: bytes
    ) -> tuple[ParseResult, str, str]:
        lower_ct = content_type.lower()
        if lower_ct.startswith("multipart/form-data"):
            fields, files = parse_multipart_form(content_type, body)
            job_description = fields.get("job_description", "")
            target_role = fields.get("target_role", "general")
            pasted_text = fields.get("resume_text", "").strip()

            if "resume" in files and files["resume"][1]:
                filename, file_bytes = files["resume"]
                parse_result = parse_resume_bytes(filename, file_bytes)
            elif pasted_text:
                parse_result = ParseResult(
                    text=pasted_text,
                    filename="pasted-resume.txt",
                    file_type="text",
                    file_size=len(pasted_text.encode("utf-8")),
                    extraction_method="pasted-text",
                    page_count_estimate=max(1, round(len(pasted_text.split()) / 450)),
                )
            else:
                raise ResumeParseError("Please upload a resume file or paste resume text.")
            return parse_result, job_description, target_role

        if lower_ct.startswith("application/json"):
            try:
                payload = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ValueError("Invalid JSON request body.") from exc

            pasted_text = str(payload.get("resume_text", "")).strip()
            if not pasted_text:
                raise ResumeParseError("resume_text cannot be empty.")
            filename = str(payload.get("filename", "pasted-resume.txt"))
            job_description = str(payload.get("job_description", ""))
            target_role = str(payload.get("target_role", "general"))
            parse_result = ParseResult(
                text=pasted_text,
                filename=filename,
                file_type="text",
                file_size=len(pasted_text.encode("utf-8")),
                extraction_method="pasted-text",
                page_count_estimate=max(1, round(len(pasted_text.split()) / 450)),
            )
            return parse_result, job_description, target_role

        raise ValueError("Unsupported Content-Type. Use multipart/form-data or application/json.")

    def _load_samples(self) -> list[dict[str, str]]:
        catalog = [
            ("strong", "Strong Software Engineer Resume", "strong_software_engineer.txt", "software_engineer"),
            ("weak", "Resume Needing ATS Improvements", "weak_resume.txt", "software_engineer"),
        ]
        items: list[dict[str, str]] = []
        for sample_id, title, fname, role in catalog:
            fpath = SAMPLES_DIR / fname
            if fpath.is_file():
                items.append(
                    {
                        "id": sample_id,
                        "title": title,
                        "filename": fname,
                        "target_role": role,
                        "content": fpath.read_text(encoding="utf-8"),
                    }
                )
        return items

    def _serve_file(self, path: Path, content_type: str) -> None:
        if not path.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"error": f"File not found: {path.name}"})
            return
        data = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        encoded = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)


def create_server(host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    """Create a configured ThreadingHTTPServer instance."""
    return ThreadingHTTPServer((host, port), ATSRequestHandler)
