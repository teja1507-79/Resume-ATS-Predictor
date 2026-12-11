"""Tests for the ATS scoring engine and improvement generator."""

from __future__ import annotations

import unittest
from pathlib import Path

from app.analyzer import analyze_resume
from app.models import ParseResult

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"


class TestAnalyzer(unittest.TestCase):
    def test_strong_resume_scores_high(self) -> None:
        text = (SAMPLES_DIR / "strong_software_engineer.txt").read_text(encoding="utf-8")
        jd = (
            "Looking for a Senior Python Backend Engineer with PostgreSQL, Docker, "
            "Kubernetes, AWS, REST API, Microservices, CI/CD, Git, and unit testing."
        )
        parsed = ParseResult(
            text=text,
            filename="strong_software_engineer.txt",
            file_type="txt",
            file_size=len(text),
            extraction_method="plain-text",
        )
        report = analyze_resume(parsed, job_description=jd, target_role="software_engineer")
        self.assertGreaterEqual(report["overall_score"], 85)
        self.assertEqual(report["grade"], "A")
        self.assertTrue(report["has_job_description"])
        self.assertGreaterEqual(report["keyword_analysis"]["match_percentage"], 75)
        self.assertGreaterEqual(len(report["strengths"]), 3)

    def test_weak_resume_scores_low_with_specific_improvements(self) -> None:
        text = (SAMPLES_DIR / "weak_resume.txt").read_text(encoding="utf-8")
        jd = (
            "Software Engineer skilled in Python, SQL, Docker, Kubernetes, AWS, "
            "REST API, CI/CD, and unit testing."
        )
        parsed = ParseResult(
            text=text,
            filename="weak_resume.txt",
            file_type="txt",
            file_size=len(text),
            extraction_method="plain-text",
        )
        report = analyze_resume(parsed, job_description=jd, target_role="software_engineer")
        self.assertLess(report["overall_score"], 45)
        self.assertIn(report["grade"], {"D", "F"})

        titles = [item["title"].lower() for item in report["improvements"]]
        self.assertTrue(any("email" in t for t in titles))
        self.assertTrue(any("skills" in t for t in titles))
        self.assertTrue(any("passive" in t for t in titles))
        self.assertTrue(any("missing keywords" in t for t in titles))
        self.assertGreater(len(report["keyword_analysis"]["missing_keywords"]), 0)

    def test_table_and_header_warnings_surface_as_improvements(self) -> None:
        text = "Jane Doe\njane@example.com\n+1 555-111-2222\nWork Experience\n- Built tools."
        parsed = ParseResult(
            text=text,
            filename="resume.docx",
            file_type="docx",
            file_size=12000,
            extraction_method="docx-xml",
            has_tables=True,
            warnings=[
                "Tables detected in DOCX.",
                "Content found inside Word document header.",
            ],
        )
        report = analyze_resume(parsed, target_role="general")
        titles = " ".join(item["title"].lower() for item in report["improvements"])
        self.assertIn("tables", titles)
        self.assertIn("header", titles)

    def test_technical_communication_skills_and_job_opportunities(self) -> None:
        strong_text = (SAMPLES_DIR / "strong_software_engineer.txt").read_text(encoding="utf-8")
        strong_parsed = ParseResult(
            text=strong_text,
            filename="strong_software_engineer.txt",
            file_type="txt",
            file_size=len(strong_text),
            extraction_method="plain-text",
        )
        strong_report = analyze_resume(strong_parsed, target_role="software_engineer")

        tech = strong_report["skills_profile"]["technical"]
        comm = strong_report["skills_profile"]["communication"]
        jobs = strong_report["job_opportunities"]

        self.assertGreaterEqual(tech["score"], 75)
        self.assertIn("Programming Languages", tech["categories"])
        self.assertIn("python", tech["demonstrated_in_experience"])
        self.assertGreaterEqual(comm["score"], 75)
        self.assertGreater(comm["signals"]["active_voice_pct"], 70)
        self.assertIn("collaborated", comm["signals"]["collaboration_terms"])

        self.assertEqual(jobs["estimated_level"], "Senior / Lead")
        self.assertGreaterEqual(len(jobs["recommended_roles"]), 5)
        top_role = jobs["recommended_roles"][0]
        self.assertEqual(top_role["role_key"], "software_engineer")
        self.assertEqual(top_role["fit_tier"], "Best Match")
        self.assertIn("python", jobs["skill_search_query"].lower())
        overall_sites = {item["site"]: item["url"] for item in jobs["skill_search_links"]}
        self.assertIn("LinkedIn", overall_sites)
        self.assertIn("Indeed", overall_sites)
        self.assertIn("linkedin.com/jobs/search", overall_sites["LinkedIn"])
        self.assertGreaterEqual(len(top_role["job_links"]), 5)
        self.assertTrue(all(link["url"].startswith("https://") for link in top_role["job_links"]))

        weak_text = (SAMPLES_DIR / "weak_resume.txt").read_text(encoding="utf-8")
        weak_parsed = ParseResult(
            text=weak_text,
            filename="weak_resume.txt",
            file_type="txt",
            file_size=len(weak_text),
            extraction_method="plain-text",
        )
        weak_report = analyze_resume(weak_parsed, target_role="software_engineer")
        self.assertLess(weak_report["skills_profile"]["technical"]["score"], 35)
        self.assertLess(weak_report["skills_profile"]["communication"]["score"], 50)
        self.assertEqual(weak_report["job_opportunities"]["estimated_level"], "Entry-Level / Junior")


if __name__ == "__main__":
    unittest.main()
