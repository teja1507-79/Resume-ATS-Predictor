# Resume ATS Score & Improvement Analyzer

A self-contained web application that parses uploaded resumes (`PDF`, `DOCX`, `TXT`, `MD`, `RTF` or pasted text), calculates a transparent **0–100 ATS Compatibility Score**, and gives prioritized, evidence-backed recommendations showing **exactly where to improve**.

## Features
- **Multi-format Resume Upload**: Drag-and-drop or browse `.pdf`, `.docx`, `.txt`, `.md`, and `.rtf` files, or paste plain text directly.
- **5-Pillar ATS Score Breakdown (0–100)**:
  - **Contact & Header (15 pts)** — Email, phone, candidate name placement, LinkedIn/GitHub/portfolio URLs, location.
  - **Structure & Formatting (20 pts)** — Standard ATS headings (`Work Experience`, `Skills`, `Education`, `Summary`/`Projects`), date ranges, optimal word count, table/header/scanned-PDF warnings.
  - **Impact & Metrics (25 pts)** — Detects quantified achievements (`%`, currency, scale, time/latency gains) and highlights unquantified bullets.
  - **Action Verbs & Clarity (15 pts)** — Flags passive phrasing (`responsible for`, `worked on`), first-person pronouns, and weak bullet openers.
  - **Keywords & Skills Match (25 pts)** — Compares directly against a pasted **Job Description** (showing matched & missing terms) or a **Target Role Profile**.
- **Prioritized Improvement Plan**: Filterable (`Critical`, `High`, `Medium`, `Low`) cards with exact lines quoted from your resume and concrete fixes.
- **ATS Parsed Text Preview & JSON Export**: Inspect the raw text an ATS parser extracts from your file and export the full report as JSON.

## Quick Start

Requires **Python 3.11+** (runs out of the box with the standard library).

```powershell
cd C:\Users\tmrnm\.gemini\antigravity\scratch\resume-ats-analyzer
python run.py --open
```

Or specify a custom port:

```powershell
python run.py --port 8080
```

> **Optional PDF Enhancement**: Standard text-based PDFs work with the built-in parser. For PDFs using uncommon compressed font CMaps, you can optionally install `pypdf`:
> ```powershell
> pip install -r requirements.txt
> ```

## Running Tests

```powershell
python -m unittest discover -s tests -v
```
