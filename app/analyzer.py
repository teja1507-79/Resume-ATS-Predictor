"""ATS scoring engine and actionable resume improvement advisor."""

from __future__ import annotations

import re
from collections import Counter
from typing import Any
from urllib.parse import quote_plus

from app.models import CategoryScore, ImprovementItem, ParseResult

ROLE_PROFILES: dict[str, dict[str, Any]] = {
    "general": {
        "label": "General Professional",
        "category": "General",
        "sample_titles": ["Operations Specialist", "Project Coordinator", "Program Associate"],
        "keywords": [
            "project management",
            "communication",
            "leadership",
            "problem solving",
            "collaboration",
            "analytics",
            "strategy",
            "process improvement",
            "stakeholder",
            "reporting",
            "budget",
            "planning",
            "cross-functional",
            "training",
            "operations",
        ],
    },
    "software_engineer": {
        "label": "Software / Backend Engineer",
        "category": "Engineering",
        "sample_titles": ["Software Engineer", "Backend Developer", "API Engineer", "Platform Engineer"],
        "keywords": [
            "python",
            "java",
            "javascript",
            "typescript",
            "sql",
            "git",
            "docker",
            "kubernetes",
            "aws",
            "rest api",
            "microservices",
            "ci/cd",
            "unit testing",
            "system design",
            "postgresql",
            "linux",
            "agile",
            "algorithms",
        ],
    },
    "fullstack_developer": {
        "label": "Full-Stack Web Developer",
        "category": "Engineering",
        "sample_titles": ["Full-Stack Developer", "Software Engineer (Full-Stack)", "Web Application Developer"],
        "keywords": [
            "javascript",
            "typescript",
            "react",
            "node.js",
            "python",
            "html",
            "css",
            "sql",
            "postgresql",
            "mongodb",
            "rest api",
            "graphql",
            "docker",
            "git",
            "ci/cd",
            "unit testing",
        ],
    },
    "frontend_developer": {
        "label": "Frontend Developer",
        "category": "Engineering",
        "sample_titles": ["Frontend Engineer", "React Developer", "UI Software Engineer"],
        "keywords": [
            "javascript",
            "typescript",
            "react",
            "html",
            "css",
            "accessibility",
            "responsive design",
            "webpack",
            "vite",
            "next.js",
            "rest api",
            "testing",
            "state management",
            "performance optimization",
            "git",
            "figma",
        ],
    },
    "data_analyst": {
        "label": "Data Analyst / BI Analyst",
        "category": "Data & Analytics",
        "sample_titles": ["Data Analyst", "Business Intelligence Analyst", "Product Analyst"],
        "keywords": [
            "sql",
            "python",
            "excel",
            "tableau",
            "power bi",
            "pandas",
            "statistics",
            "a/b testing",
            "data visualization",
            "etl",
            "forecasting",
            "dashboard",
            "reporting",
            "analytics",
        ],
    },
    "data_scientist": {
        "label": "Data Scientist / ML Engineer",
        "category": "Data & AI",
        "sample_titles": ["Data Scientist", "Machine Learning Engineer", "Applied AI Engineer"],
        "keywords": [
            "python",
            "sql",
            "pandas",
            "numpy",
            "scikit-learn",
            "tensorflow",
            "pytorch",
            "machine learning",
            "deep learning",
            "nlp",
            "statistics",
            "data pipeline",
            "a/b testing",
            "spark",
            "aws",
        ],
    },
    "devops_cloud": {
        "label": "DevOps / Cloud / SRE Engineer",
        "category": "Cloud & Infrastructure",
        "sample_titles": ["DevOps Engineer", "Cloud Engineer", "Site Reliability Engineer"],
        "keywords": [
            "aws",
            "azure",
            "gcp",
            "docker",
            "kubernetes",
            "terraform",
            "ci/cd",
            "linux",
            "bash",
            "python",
            "monitoring",
            "prometheus",
            "grafana",
            "ansible",
            "networking",
            "security",
        ],
    },
    "qa_automation": {
        "label": "QA / Test Automation Engineer",
        "category": "Quality Engineering",
        "sample_titles": ["QA Automation Engineer", "SDET", "Quality Assurance Engineer"],
        "keywords": [
            "unit testing",
            "integration testing",
            "selenium",
            "playwright",
            "cypress",
            "pytest",
            "jest",
            "python",
            "javascript",
            "ci/cd",
            "rest api",
            "git",
            "agile",
            "jira",
        ],
    },
    "product_manager": {
        "label": "Product Manager",
        "category": "Product & Strategy",
        "sample_titles": ["Product Manager", "Technical Product Manager", "Associate Product Manager"],
        "keywords": [
            "product roadmap",
            "stakeholder",
            "user research",
            "a/b testing",
            "kpi",
            "okr",
            "agile",
            "scrum",
            "go-to-market",
            "prioritization",
            "analytics",
            "sql",
            "requirements",
            "retention",
            "conversion",
            "cross-functional",
        ],
    },
    "business_analyst": {
        "label": "Business / Operations Analyst",
        "category": "Business & Operations",
        "sample_titles": ["Business Analyst", "Operations Analyst", "Strategy Analyst"],
        "keywords": [
            "sql",
            "excel",
            "analytics",
            "reporting",
            "stakeholder",
            "process improvement",
            "project management",
            "requirements",
            "tableau",
            "power bi",
            "kpi",
            "communication",
            "cross-functional",
            "budget",
        ],
    },
}

SECTION_PATTERNS: dict[str, tuple[str, ...]] = {
    "summary": (
        "summary",
        "professional summary",
        "executive summary",
        "profile",
        "career summary",
        "objective",
        "about",
        "about me",
    ),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "employment history",
        "work history",
        "career history",
        "relevant experience",
    ),
    "education": (
        "education",
        "academic background",
        "academic qualifications",
        "degrees",
    ),
    "skills": (
        "skills",
        "technical skills",
        "core competencies",
        "technologies",
        "tech stack",
        "skills & tools",
        "competencies",
    ),
    "projects": (
        "projects",
        "key projects",
        "selected projects",
        "personal projects",
        "academic projects",
    ),
    "certifications": (
        "certifications",
        "certificates",
        "licenses",
        "licenses & certifications",
        "awards",
        "publications",
    ),
}

STRONG_ACTION_VERBS = {
    "accelerated", "achieved", "administered", "architected", "automated",
    "boosted", "built", "championed", "collaborated", "consolidated",
    "constructed", "coordinated", "created", "decreased", "delivered",
    "deployed", "designed", "developed", "devised", "directed", "drove",
    "eliminated", "enabled", "engineered", "enhanced", "established",
    "evaluated", "executed", "expanded", "expedited", "facilitated",
    "formulated", "founded", "generated", "grew", "guided", "headed",
    "identified", "implemented", "improved", "increased", "influenced",
    "initiated", "innovated", "integrated", "introduced", "launched", "led",
    "managed", "mentored", "migrated", "modernized", "negotiated",
    "optimized", "orchestrated", "organized", "overhauled", "partnered",
    "pioneered", "planned", "produced", "programmed", "published",
    "rebuilt", "redesigned", "reduced", "reengineered", "refactored",
    "resolved", "revamped", "scaled", "secured", "shaped", "simplified",
    "solved", "spearheaded", "standardized", "streamlined", "strengthened",
    "structured", "supervised", "surpassed", "transformed", "upgraded",
    "validated",
}

WEAK_PHRASE_PATTERNS = (
    r"\bresponsible for\b",
    r"\bduties included\b",
    r"\bhelped with\b",
    r"\bhelped to\b",
    r"\bworked on\b",
    r"\bassisted with\b",
    r"\bassisted in\b",
    r"\btasked with\b",
    r"\binvolved in\b",
    r"\bparticipated in\b",
)

KEYWORD_ALIASES: dict[str, tuple[str, ...]] = {
    "javascript": ("javascript", "js", "ecmascript"),
    "typescript": ("typescript", "ts"),
    "python": ("python", "py"),
    "kubernetes": ("kubernetes", "k8s"),
    "aws": ("aws", "amazon web services"),
    "gcp": ("gcp", "google cloud", "google cloud platform"),
    "postgresql": ("postgresql", "postgres"),
    "ci/cd": ("ci/cd", "cicd", "continuous integration", "continuous delivery"),
    "machine learning": ("machine learning", "ml"),
    "artificial intelligence": ("artificial intelligence", "ai"),
    "rest api": ("rest api", "restful", "rest apis"),
    "node.js": ("node.js", "nodejs", "node"),
    "next.js": ("next.js", "nextjs"),
    "power bi": ("power bi", "powerbi"),
    "a/b testing": ("a/b testing", "ab testing", "split testing"),
    "c++": ("c++", "cpp"),
    "c#": ("c#", "csharp"),
    "unit testing": ("unit testing", "unit tests", "pytest", "junit", "jest"),
    "system design": ("system design", "distributed systems", "architecture"),
    "data visualization": ("data visualization", "data viz", "dashboards"),
}

KNOWN_TECH_AND_DOMAIN_TERMS = {
    "python", "java", "javascript", "typescript", "go", "golang", "rust", "c++", "c#",
    "ruby", "php", "swift", "kotlin", "scala", "sql", "nosql", "html", "css", "sass",
    "react", "angular", "vue", "next.js", "node.js", "django", "flask", "fastapi",
    "spring", "spring boot", "express", "graphql", "rest api", "microservices",
    "postgresql", "mysql", "mongodb", "redis", "elasticsearch", "kafka", "rabbitmq",
    "aws", "azure", "gcp", "docker", "kubernetes", "terraform", "ansible", "jenkins",
    "github actions", "ci/cd", "linux", "bash", "git", "prometheus", "grafana",
    "pandas", "numpy", "scikit-learn", "tensorflow", "pytorch", "spark", "airflow",
    "snowflake", "bigquery", "tableau", "power bi", "excel", "looker", "etl",
    "machine learning", "deep learning", "nlp", "data pipeline", "a/b testing",
    "statistics", "forecasting", "unit testing", "integration testing", "selenium",
    "playwright", "cypress", "jest", "pytest", "agile", "scrum", "jira", "figma",
    "accessibility", "responsive design", "state management", "system design",
    "security", "oauth", "jwt", "product roadmap", "stakeholder", "user research",
    "go-to-market", "prioritization", "kpi", "okr", "analytics", "retention",
    "conversion", "project management", "communication", "leadership", "budget",
    "cross-functional", "process improvement", "data visualization", "networking",
    "serverless", "lambda", "s3", "ec2", "dynamodb",
}

JD_STOPWORDS = {
    "a", "about", "above", "across", "after", "all", "also", "an", "and", "any",
    "are", "as", "at", "be", "because", "been", "being", "best", "between",
    "both", "build", "building", "business", "but", "by", "can", "candidate",
    "candidates", "company", "create", "customer", "customers", "day", "degree",
    "demonstrated", "develop", "developing", "different", "do", "does", "drive",
    "each", "effective", "ensure", "environment", "etc", "every", "excellent",
    "experience", "experienced", "fast", "field", "following", "for", "from",
    "full", "get", "good", "great", "grow", "growth", "has", "have", "help",
    "high", "ideal", "impact", "implement", "improve", "in", "including",
    "industry", "into", "is", "it", "its", "job", "join", "key", "knowledge",
    "large", "lead", "leading", "learn", "like", "looking", "make", "manage",
    "many", "may", "meet", "minimum", "more", "most", "must", "need", "needs",
    "new", "nice", "not", "of", "on", "one", "open", "opportunity", "or",
    "other", "our", "out", "over", "own", "part", "partner", "people",
    "perform", "plus", "position", "preferred", "product", "proven", "provide",
    "qualified", "quality", "related", "relevant", "required", "requirements",
    "responsibilities", "responsible", "role", "same", "scale", "self",
    "service", "services", "should", "similar", "skills", "solutions", "some",
    "strong", "such", "support", "system", "systems", "take", "team", "teams",
    "technical", "technology", "than", "that", "the", "their", "them", "then",
    "there", "these", "they", "this", "those", "through", "time", "to", "tools",
    "top", "toward", "understand", "understanding", "up", "us", "use", "using",
    "various", "very", "want", "we", "well", "what", "when", "where", "which",
    "while", "who", "will", "with", "within", "without", "work", "working",
    "world", "would", "year", "years", "you", "your",
}

METRIC_REGEX = re.compile(
    r"(?:"
    r"\d+(?:\.\d+)?\s*%"
    r"|[$€£₹]\s*\d+(?:[.,]\d+)?(?:\s*[kKmMbB])?"
    r"|\b\d+(?:\.\d+)?\s*[xX]\b"
    r"|\b\d{1,3}(?:,\d{3})+\+?"
    r"|\b\d+(?:\.\d+)?\s*(?:k|m|b)\+?\b"
    r"|\b\d+(?:\.\d+)?\+?\s*(?:users|customers|clients|requests|rps|qps|ms|seconds|sec|minutes|min|hours|hrs|days|weeks|months|years|engineers|developers|members|projects|tickets|pipelines|endpoints|services|deployments|countries|markets)\b"
    r")",
    re.IGNORECASE,
)

DATE_RANGE_REGEX = re.compile(
    r"(?:"
    r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{4}"
    r"|\b(?:0?[1-9]|1[0-2])/\d{4}\b"
    r"|\b(?:19|20)\d{2}\s*[-–—to]+\s*(?:(?:19|20)\d{2}|present|current|now)\b"
    r")",
    re.IGNORECASE,
)


def analyze_resume(
    parse_result: ParseResult,
    job_description: str = "",
    target_role: str = "general",
) -> dict[str, Any]:
    """Evaluate a parsed resume and return ATS score, breakdowns, and improvements."""
    text = parse_result.text.strip()
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    words = re.findall(r"[A-Za-z0-9_+#./-]+", text)
    word_count = len(words)

    role_key = target_role if target_role in ROLE_PROFILES else "general"

    contact = _analyze_contact(text, lines)
    sections = _analyze_sections(lines)
    bullets = _analyze_bullets(lines, sections)
    keywords = _analyze_keywords(text, job_description, role_key)
    formatting = _analyze_formatting(text, word_count, parse_result, sections)
    skills_profile = _analyze_skills_profile(text, lines, sections, bullets)
    job_opportunities = _analyze_job_opportunities(text, sections, bullets)

    categories = [
        contact["category_score"],
        formatting["category_score"],
        bullets["impact_score"],
        bullets["language_score"],
        keywords["category_score"],
    ]
    overall_score = max(0, min(100, sum(c.score for c in categories)))
    grade, readiness = _grade_and_readiness(overall_score)

    improvements: list[ImprovementItem] = []
    improvements.extend(contact["improvements"])
    improvements.extend(formatting["improvements"])
    improvements.extend(bullets["improvements"])
    improvements.extend(keywords["improvements"])

    priority_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    improvements.sort(key=lambda item: (priority_rank.get(item.priority, 4), item.category))

    strengths = _collect_strengths(contact, sections, bullets, keywords, formatting, word_count)

    return {
        "overall_score": overall_score,
        "grade": grade,
        "readiness": readiness,
        "target_role": role_key,
        "target_role_label": ROLE_PROFILES[role_key]["label"],
        "has_job_description": bool(job_description.strip()),
        "categories": [c.to_dict() for c in categories],
        "improvements": [item.to_dict() for item in improvements],
        "strengths": strengths,
        "contact": contact["details"],
        "sections": sections["details"],
        "bullet_analysis": bullets["details"],
        "keyword_analysis": keywords["details"],
        "skills_profile": skills_profile,
        "job_opportunities": job_opportunities,
        "stats": {
            "word_count": word_count,
            "line_count": len(lines),
            "page_count_estimate": parse_result.page_count_estimate,
            "date_ranges_found": len(DATE_RANGE_REGEX.findall(text)),
            "filename": parse_result.filename,
            "file_type": parse_result.file_type,
            "file_size": parse_result.file_size,
            "extraction_method": parse_result.extraction_method,
            "parser_warnings": parse_result.warnings,
        },
        "extracted_text": text,
    }


def _analyze_contact(text: str, lines: list[str]) -> dict[str, Any]:
    email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    phone_match = re.search(
        r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}|\+\d{1,3}\s?\d{5}\s?\d{5}",
        text,
    )
    linkedin_match = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+", text, re.I)
    github_match = re.search(r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_-]+", text, re.I)
    portfolio_match = re.search(r"https?://(?!(?:www\.)?(?:linkedin|github)\.com)[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text, re.I)
    location_match = re.search(
        r"\b(?:remote|hybrid|san francisco|new york|austin|seattle|london|bangalore|bengaluru|hyderabad|mumbai|delhi|toronto|berlin|[A-Z][a-z]+,\s*[A-Z]{2})\b",
        "\n".join(lines[:8]),
    )

    top_lines = lines[:3]
    has_name_header = any(
        2 <= len(line.split()) <= 4
        and "@" not in line
        and not re.search(r"\d{3,}", line)
        and not _match_section_heading(line)
        for line in top_lines
    )

    score = 0
    improvements: list[ImprovementItem] = []

    if email_match:
        score += 4
    else:
        improvements.append(
            ImprovementItem(
                priority="critical",
                category="Contact Info",
                title="Add a clearly visible email address",
                description="ATS parsers rely on a standard email address to link your resume to your candidate profile.",
                action="Place a plain-text professional email (e.g., firstname.lastname@email.com) at the top of the document body, not inside an image or header box.",
            )
        )

    if phone_match:
        score += 3
    else:
        improvements.append(
            ImprovementItem(
                priority="high",
                category="Contact Info",
                title="Include a standard phone number",
                description="Recruiters and ATS contact extractors expect a formatted phone number near your name.",
                action="Add a phone number in standard format such as +1 (555) 234-5678 in your top contact block.",
            )
        )

    if has_name_header:
        score += 3
    else:
        improvements.append(
            ImprovementItem(
                priority="medium",
                category="Contact Info",
                title="Make your full name the first plain-text line",
                description="If your name is inside a graphic or complex header, ATS systems may misclassify your candidate name.",
                action="Put your full name on the very first line of the resume body without decorative icons or titles.",
            )
        )

    if linkedin_match or github_match or portfolio_match:
        score += 3
    else:
        improvements.append(
            ImprovementItem(
                priority="medium",
                category="Contact Info",
                title="Add a LinkedIn, GitHub, or portfolio link",
                description="Most modern ATS systems index professional URLs and recruiters use them to verify your work.",
                action="Include a clean URL such as linkedin.com/in/your-name (and github.com/your-handle for technical roles).",
            )
        )

    if location_match:
        score += 2
    else:
        improvements.append(
            ImprovementItem(
                priority="low",
                category="Contact Info",
                title="Specify your city/region or Remote status",
                description="Location filters are one of the most common recruiter search filters inside ATS databases.",
                action="Add 'City, State/Country' or 'Remote' in your contact header.",
            )
        )

    summary = f"{score}/15 — " + (
        "All core contact fields detected"
        if score >= 13
        else "Some contact details are missing or hard to parse"
    )
    return {
        "category_score": CategoryScore(
            key="contact",
            label="Contact & Header",
            score=score,
            max_score=15,
            summary=summary,
        ),
        "improvements": improvements,
        "details": {
            "has_name_header": has_name_header,
            "email": email_match.group(0) if email_match else None,
            "phone": phone_match.group(0) if phone_match else None,
            "linkedin": linkedin_match.group(0) if linkedin_match else None,
            "github": github_match.group(0) if github_match else None,
            "location_detected": bool(location_match),
        },
    }


def _match_section_heading(line: str) -> str | None:
    cleaned = re.sub(r"^[\s#*•\-–—]+|[:\s]+$", "", line).strip().lower()
    if not cleaned or len(cleaned) > 42 or len(cleaned.split()) > 5:
        return None
    for section_key, aliases in SECTION_PATTERNS.items():
        if cleaned in aliases:
            return section_key
    return None


def _analyze_sections(lines: list[str]) -> dict[str, Any]:
    found: dict[str, dict[str, Any]] = {
        key: {"found": False, "heading": None, "line_index": None, "line_count": 0}
        for key in SECTION_PATTERNS
    }

    heading_positions: list[tuple[int, str, str]] = []
    for idx, line in enumerate(lines):
        matched = _match_section_heading(line)
        if matched and not found[matched]["found"]:
            found[matched]["found"] = True
            found[matched]["heading"] = line
            found[matched]["line_index"] = idx
            heading_positions.append((idx, matched, line))

    for i, (idx, key, _) in enumerate(heading_positions):
        next_idx = heading_positions[i + 1][0] if i + 1 < len(heading_positions) else len(lines)
        found[key]["line_count"] = max(0, next_idx - idx - 1)

    return {"details": found, "positions": heading_positions}


def _analyze_formatting(
    text: str,
    word_count: int,
    parse_result: ParseResult,
    sections: dict[str, Any],
) -> dict[str, Any]:
    sec = sections["details"]
    score = 0
    improvements: list[ImprovementItem] = []

    # Core sections (up to 11 pts)
    if sec["experience"]["found"]:
        score += 4
    else:
        improvements.append(
            ImprovementItem(
                priority="critical",
                category="Sections & Structure",
                title="Add a standard 'Work Experience' section heading",
                description="ATS parsers look for explicit headings like 'Work Experience' or 'Experience' to map your job timeline.",
                action="Use a clear standalone heading named 'Work Experience' or 'Professional Experience' above your roles.",
            )
        )

    if sec["skills"]["found"]:
        score += 3
    else:
        improvements.append(
            ImprovementItem(
                priority="high",
                category="Sections & Structure",
                title="Add a dedicated 'Skills' section",
                description="ATS keyword indexers scan a dedicated Skills block to extract hard skills and tools accurately.",
                action="Create a 'Skills' or 'Technical Skills' section with comma-separated, standard industry terms.",
            )
        )

    if sec["education"]["found"]:
        score += 2
    else:
        improvements.append(
            ImprovementItem(
                priority="high",
                category="Sections & Structure",
                title="Include an 'Education' section",
                description="Missing an Education heading can cause automated screening rules for degree or certification checks to fail.",
                action="Add an 'Education' section listing degree, institution, and graduation year (or relevant coursework).",
            )
        )

    if sec["summary"]["found"] or sec["projects"]["found"] or sec["certifications"]["found"]:
        score += 2
    else:
        improvements.append(
            ImprovementItem(
                priority="low",
                category="Sections & Structure",
                title="Add a 'Summary' or 'Projects' section",
                description="A brief 2–3 line Professional Summary helps recruiters and ATS relevance rankers immediately grasp your seniority and domain.",
                action="Add a concise 'Summary' section under your contact info highlighting years of experience, core skills, and top outcome.",
            )
        )

    # Timeline dates (3 pts)
    date_count = len(DATE_RANGE_REGEX.findall(text))
    if date_count >= 2:
        score += 3
    elif date_count == 1:
        score += 1
        improvements.append(
            ImprovementItem(
                priority="medium",
                category="Sections & Structure",
                title="Use consistent date ranges across all roles and education",
                description="Only one date range was detected; ATS tenure calculators need start and end dates for each role.",
                action="Format every role and degree with clear dates like 'Jan 2022 - Present' or '2020 - 2023'.",
            )
        )
    else:
        improvements.append(
            ImprovementItem(
                priority="high",
                category="Sections & Structure",
                title="Add clear Month/Year date ranges to your experience",
                description="No standard date ranges were detected, preventing ATS systems from calculating your total years of experience.",
                action="Add dates beside every role and degree (e.g., 'May 2021 - Aug 2024').",
            )
        )

    # Word count / length health (3 pts)
    if 300 <= word_count <= 950:
        score += 3
    elif 180 <= word_count < 300 or 950 < word_count <= 1300:
        score += 2
        if word_count < 300:
            improvements.append(
                ImprovementItem(
                    priority="medium",
                    category="Formatting & Length",
                    title="Expand thin resume content",
                    description=f"Your resume has only {word_count} words, which may lack enough detail and keywords for ATS ranking.",
                    action="Aim for 350–750 words by adding 3–5 impact-driven bullets for each recent role.",
                )
            )
        else:
            improvements.append(
                ImprovementItem(
                    priority="low",
                    category="Formatting & Length",
                    title="Trim lengthy descriptions for readability",
                    description=f"At {word_count} words, recruiters may skim past key achievements.",
                    action="Tighten older roles to 2–3 concise bullets and target 1–2 pages (400–850 words).",
                )
            )
    else:
        score += 0
        if word_count < 180:
            improvements.append(
                ImprovementItem(
                    priority="critical",
                    category="Formatting & Length",
                    title="Resume text is critically short",
                    description=f"Only {word_count} words were extracted. Either the resume lacks detail or content is trapped in images/graphics.",
                    action="Ensure your experience, skills, and education are written in selectable text and aim for at least 350 words.",
                )
            )
        else:
            improvements.append(
                ImprovementItem(
                    priority="medium",
                    category="Formatting & Length",
                    title="Condense overly long resume",
                    description=f"Your resume is {word_count} words long, which is above typical 1–2 page ATS sweet spots.",
                    action="Remove redundant duties and keep focus on high-impact achievements from the last 7–10 years.",
                )
            )

    # Parser / layout cleanliness (3 pts)
    unusual_symbols = len(re.findall(r"[★☆✓✔✦❖➤➢►■□◆◇●○]", text))
    layout_penalty = 0
    if parse_result.has_tables:
        layout_penalty += 1
        improvements.append(
            ImprovementItem(
                priority="high",
                category="Formatting & Length",
                title="Replace tables/multi-column layouts with simple single-column text",
                description="Tables were detected in your document. Older ATS parsers read across table rows or skip cells, scrambling your timeline.",
                action="Convert multi-column tables into standard left-aligned headings and bullet lists.",
            )
        )
    if parse_result.warnings:
        for warn in parse_result.warnings:
            if "header" in warn.lower():
                layout_penalty += 1
                improvements.append(
                    ImprovementItem(
                        priority="high",
                        category="Formatting & Length",
                        title="Move contact details out of the Word document header",
                        description=warn,
                        action="Copy your name, email, and phone from the Word header directly into the top of the page body.",
                    )
                )
            elif "scanned" in warn.lower() or "selectable text" in warn.lower():
                layout_penalty += 2
                improvements.append(
                    ImprovementItem(
                        priority="critical",
                        category="Formatting & Length",
                        title="Export as a text-selectable PDF or DOCX",
                        description=warn,
                        action="Re-export your resume from Word or Google Docs as DOCX or standard PDF (avoid saving as an image or flattening text).",
                    )
                )
    if unusual_symbols > 5:
        layout_penalty += 1
        improvements.append(
            ImprovementItem(
                priority="low",
                category="Formatting & Length",
                title="Replace decorative icons with standard bullet points",
                description=f"Detected {unusual_symbols} decorative symbols that some ATS parsers render as garbled characters.",
                action="Use standard round bullets or hyphens (-) instead of stars, checkmarks, or icon glyphs.",
            )
        )

    score += max(0, 3 - layout_penalty)
    score = min(20, score)

    summary = f"{score}/20 — " + (
        "Clean ATS-friendly structure and standard sections"
        if score >= 17
        else "Structural or formatting adjustments recommended"
    )
    return {
        "category_score": CategoryScore(
            key="formatting",
            label="Structure & Formatting",
            score=score,
            max_score=20,
            summary=summary,
        ),
        "improvements": improvements,
    }


def _analyze_bullets(lines: list[str], sections: dict[str, Any]) -> dict[str, Any]:
    bullet_lines: list[str] = []
    sec = sections["details"]

    exp_start = sec["experience"]["line_index"]
    proj_start = sec["projects"]["line_index"]

    for idx, line in enumerate(lines):
        is_explicit_bullet = bool(re.match(r"^(?:[-*•▪◦‣–]|\d+[.)])\s+\S+", line))
        clean = re.sub(r"^(?:[-*•▪◦‣–]|\d+[.)])\s+", "", line).strip()
        if is_explicit_bullet and len(clean.split()) >= 4:
            bullet_lines.append(clean)
            continue

        # Also catch experience/project action lines written without bullet glyphs
        in_work_section = (
            (exp_start is not None and idx > exp_start)
            or (proj_start is not None and idx > proj_start)
        )
        if in_work_section and not _match_section_heading(line):
            first_word = re.sub(r"[^a-z]", "", line.split()[0].lower()) if line.split() else ""
            if first_word in STRONG_ACTION_VERBS and len(line.split()) >= 6:
                bullet_lines.append(line)

    total = len(bullet_lines)
    quantified = [b for b in bullet_lines if METRIC_REGEX.search(b)]
    unquantified = [b for b in bullet_lines if not METRIC_REGEX.search(b)]

    strong_starts: list[str] = []
    starting_verbs: Counter[str] = Counter()
    weak_bullets: list[str] = []

    for b in bullet_lines:
        tokens = re.findall(r"[A-Za-z]+", b.lower())
        first_word = tokens[0] if tokens else ""
        if first_word:
            starting_verbs[first_word] += 1
        if first_word in STRONG_ACTION_VERBS:
            strong_starts.append(b)
        if any(re.search(pat, b, re.IGNORECASE) for pat in WEAK_PHRASE_PATTERNS):
            weak_bullets.append(b)

    first_person_lines = [
        line
        for line in lines
        if re.search(r"\b(?:I|my|me|myself)\b", line) and len(line.split()) >= 5
    ]

    # Impact score (25 pts)
    improvements: list[ImprovementItem] = []
    if total == 0:
        impact_score = 4
        improvements.append(
            ImprovementItem(
                priority="critical",
                category="Impact & Metrics",
                title="Use bullet points with measurable achievements",
                description="No structured achievement bullets were detected. Dense paragraphs are hard for both ATS parsers and recruiters to scan.",
                action="Break each role into 3–5 bullet points starting with '- ' and follow the 'Action Verb + Task + Quantified Result' formula.",
            )
        )
    else:
        q_ratio = len(quantified) / total
        if q_ratio >= 0.5 and len(quantified) >= 4:
            impact_score = 25
        elif q_ratio >= 0.35 and len(quantified) >= 2:
            impact_score = 20
        elif len(quantified) >= 2:
            impact_score = 15
        elif len(quantified) == 1:
            impact_score = 10
        else:
            impact_score = 5

        if impact_score < 22:
            examples = unquantified[:3]
            improvements.append(
                ImprovementItem(
                    priority="high" if len(quantified) < 2 else "medium",
                    category="Impact & Metrics",
                    title="Quantify more of your bullet points with numbers and outcomes",
                    description=f"Only {len(quantified)} of {total} bullets ({round(q_ratio * 100)}%) contain measurable metrics. Resumes with quantified impact score significantly higher in recruiter reviews.",
                    action="Add percentages, dollar amounts, time saved, latency reduction, or user/team scale (e.g., 'Reduced API latency by 42% across 120k daily requests').",
                    evidence=examples,
                )
            )

    # Language & Action Verbs score (15 pts)
    if total == 0:
        language_score = 5
    else:
        strong_ratio = len(strong_starts) / total
        language_score = round(strong_ratio * 11)
        if not weak_bullets:
            language_score += 2
        if not first_person_lines:
            language_score += 2
        language_score = max(0, min(15, language_score))

        if strong_ratio < 0.6:
            non_strong = [
                b for b in bullet_lines
                if (re.findall(r"[A-Za-z]+", b.lower()) or [""])[0] not in STRONG_ACTION_VERBS
            ][:3]
            improvements.append(
                ImprovementItem(
                    priority="medium",
                    category="Action Verbs & Language",
                    title="Start every bullet with a strong action verb",
                    description=f"Only {len(strong_starts)} of {total} bullets begin with a strong action verb.",
                    action="Lead bullets with decisive verbs like 'Architected', 'Automated', 'Delivered', 'Optimized', or 'Reduced'.",
                    evidence=non_strong,
                )
            )

    if weak_bullets:
        improvements.append(
            ImprovementItem(
                priority="high",
                category="Action Verbs & Language",
                title="Replace passive phrases ('responsible for', 'worked on')",
                description=f"Found {len(weak_bullets)} bullet(s) using passive or duty-based phrasing instead of ownership.",
                action="Rewrite 'Responsible for X' into 'Built/Led/Managed X, resulting in Y'.",
                evidence=weak_bullets[:3],
            )
        )

    if first_person_lines:
        improvements.append(
            ImprovementItem(
                priority="low",
                category="Action Verbs & Language",
                title="Remove first-person pronouns ('I', 'my', 'me')",
                description="Standard ATS-friendly resumes use implied first person rather than 'I' or 'my'.",
                action="Edit sentences starting with 'I' or containing 'my' to begin directly with an action verb.",
                evidence=first_person_lines[:2],
            )
        )

    repeated_verbs = [verb for verb, count in starting_verbs.items() if count >= 4]
    if repeated_verbs:
        improvements.append(
            ImprovementItem(
                priority="low",
                category="Action Verbs & Language",
                title="Vary repeated starting verbs",
                description=f"You started 4 or more bullets with the same verb ({', '.join(repeated_verbs)}).",
                action="Swap repeated openers with varied verbs such as 'Engineered', 'Spearheaded', 'Streamlined', or 'Delivered'.",
            )
        )

    impact_summary = (
        f"{impact_score}/25 — {len(quantified)} of {total} bullets quantified"
        if total
        else f"{impact_score}/25 — No bulleted achievements detected"
    )
    lang_summary = (
        f"{language_score}/15 — {len(strong_starts)}/{total} strong openers, {len(weak_bullets)} weak phrases"
        if total
        else f"{language_score}/15 — Add action-verb bullets"
    )

    return {
        "impact_score": CategoryScore(
            key="impact",
            label="Impact & Metrics",
            score=impact_score,
            max_score=25,
            summary=impact_summary,
        ),
        "language_score": CategoryScore(
            key="language",
            label="Action Verbs & Clarity",
            score=language_score,
            max_score=15,
            summary=lang_summary,
        ),
        "improvements": improvements,
        "details": {
            "total_bullets": total,
            "quantified_bullets": len(quantified),
            "strong_verb_bullets": len(strong_starts),
            "weak_phrase_bullets": len(weak_bullets),
            "unquantified_examples": unquantified[:4],
            "weak_phrase_examples": weak_bullets[:4],
        },
    }


def _term_in_text(term: str, lower_text: str) -> bool:
    variants = KEYWORD_ALIASES.get(term, (term,))
    for variant in variants:
        escaped = re.escape(variant)
        if re.search(rf"(?<![A-Za-z0-9]){escaped}(?![A-Za-z0-9])", lower_text):
            return True
    return False


def _extract_jd_keywords(job_description: str, max_terms: int = 24) -> list[str]:
    lower_jd = job_description.lower()
    scored_terms: Counter[str] = Counter()

    # 1. Known high-signal technical and domain terms (exact/alias match)
    for term in KNOWN_TECH_AND_DOMAIN_TERMS:
        variants = KEYWORD_ALIASES.get(term, (term,))
        hits = 0
        for variant in variants:
            hits += len(re.findall(rf"(?<![A-Za-z0-9]){re.escape(variant)}(?![A-Za-z0-9])", lower_jd))
        if hits > 0:
            scored_terms[term] += hits * 3

    # 2. Frequent non-stopword domain words & bigrams from the JD
    tokens = re.findall(r"[a-z][a-z0-9+#./-]{1,}", lower_jd)
    filtered = [t.strip(".,-:/") for t in tokens]
    filtered = [t for t in filtered if len(t) >= 2 and t not in JD_STOPWORDS and not t.isdigit()]

    for tok in filtered:
        if len(tok) >= 3:
            scored_terms[tok] += 1

    for i in range(len(filtered) - 1):
        bigram = f"{filtered[i]} {filtered[i + 1]}"
        if bigram in KNOWN_TECH_AND_DOMAIN_TERMS:
            scored_terms[bigram] += 4

    # Deduplicate aliases (prefer canonical name)
    canonical_map: dict[str, str] = {}
    for canon, aliases in KEYWORD_ALIASES.items():
        for alias in aliases:
            canonical_map[alias] = canon

    merged: Counter[str] = Counter()
    for term, weight in scored_terms.items():
        canon = canonical_map.get(term, term)
        merged[canon] += weight

    return [term for term, _ in merged.most_common(max_terms)]


def _analyze_keywords(
    text: str,
    job_description: str,
    role_key: str,
) -> dict[str, Any]:
    lower_text = text.lower()
    improvements: list[ImprovementItem] = []

    if job_description.strip():
        target_keywords = _extract_jd_keywords(job_description)
        mode = "job_description"
    else:
        target_keywords = list(ROLE_PROFILES[role_key]["keywords"])
        mode = "role_profile"

    matched = [kw for kw in target_keywords if _term_in_text(kw, lower_text)]
    missing = [kw for kw in target_keywords if kw not in matched]

    recognized_skills = sorted(
        term for term in KNOWN_TECH_AND_DOMAIN_TERMS if _term_in_text(term, lower_text)
    )

    if target_keywords:
        match_ratio = len(matched) / len(target_keywords)
    else:
        match_ratio = 0.5

    if mode == "job_description":
        score = round(match_ratio * 25)
        if match_ratio < 0.75 and missing:
            top_missing = missing[:8]
            priority = "critical" if match_ratio < 0.4 else "high"
            improvements.append(
                ImprovementItem(
                    priority=priority,
                    category="Keywords & Job Match",
                    title="Incorporate missing keywords from the target job description",
                    description=f"Your resume matches {len(matched)} of {len(target_keywords)} key terms ({round(match_ratio * 100)}%) from the job description.",
                    action="Where truthful to your experience, weave these missing terms naturally into your Summary, Skills, and Work Experience bullets.",
                    evidence=top_missing,
                )
            )
    else:
        # Role profile + general skill richness
        role_pts = round(match_ratio * 15)
        breadth_pts = min(10, round((len(recognized_skills) / 10) * 10))
        score = min(25, role_pts + breadth_pts)

        if missing:
            improvements.append(
                ImprovementItem(
                    priority="medium" if match_ratio >= 0.4 else "high",
                    category="Keywords & Role Alignment",
                    title=f"Add relevant {ROLE_PROFILES[role_key]['label']} keywords",
                    description=f"Matched {len(matched)}/{len(target_keywords)} benchmark keywords for {ROLE_PROFILES[role_key]['label']}.",
                    action="Include applicable tools, frameworks, or domain competencies from the list below, and paste a specific job description for exact tailoring.",
                    evidence=missing[:8],
                )
            )
        improvements.append(
            ImprovementItem(
                priority="low",
                category="Keywords & Role Alignment",
                title="Paste a target job description for tailored ATS matching",
                description="ATS systems rank resumes against each specific job posting's exact requirements.",
                action="Copy and paste the job posting you are applying for into the Job Description box and re-run the analysis.",
            )
        )

    match_pct = round(match_ratio * 100) if target_keywords else 0
    summary = (
        f"{score}/25 — {match_pct}% match against job description ({len(matched)}/{len(target_keywords)} terms)"
        if mode == "job_description"
        else f"{score}/25 — {len(recognized_skills)} recognized skills, {match_pct}% benchmark match"
    )

    return {
        "category_score": CategoryScore(
            key="keywords",
            label="Keywords & Skills Match",
            score=score,
            max_score=25,
            summary=summary,
        ),
        "improvements": improvements,
        "details": {
            "mode": mode,
            "match_percentage": match_pct,
            "matched_keywords": matched,
            "missing_keywords": missing,
            "recognized_skills": recognized_skills,
        },
    }


def _grade_and_readiness(score: int) -> tuple[str, str]:
    if score >= 85:
        return "A", "ATS Ready — Strong Match"
    if score >= 72:
        return "B", "Good — Minor Tuning Recommended"
    if score >= 55:
        return "C", "Fair — Needs Targeted Improvements"
    if score >= 40:
        return "D", "Weak — High Risk of ATS Filtering"
    return "F", "Critical — Major Overhaul Needed"


def _collect_strengths(
    contact: dict[str, Any],
    sections: dict[str, Any],
    bullets: dict[str, Any],
    keywords: dict[str, Any],
    formatting: dict[str, Any],
    word_count: int,
) -> list[str]:
    strengths: list[str] = []
    c_det = contact["details"]
    if c_det["email"] and c_det["phone"]:
        strengths.append("Core contact information (email and phone) is clearly extractable.")
    sec = sections["details"]
    present_core = [k.title() for k in ("experience", "education", "skills") if sec[k]["found"]]
    if len(present_core) == 3:
        strengths.append("Includes all essential ATS sections: Experience, Education, and Skills.")
    b_det = bullets["details"]
    if b_det["total_bullets"] > 0 and b_det["quantified_bullets"] >= 3:
        strengths.append(
            f"Strong measurable impact with {b_det['quantified_bullets']} quantified bullet points."
        )
    if (
        b_det["total_bullets"] > 0
        and b_det["strong_verb_bullets"] / b_det["total_bullets"] >= 0.75
        and b_det["weak_phrase_bullets"] == 0
    ):
        strengths.append("Action-oriented writing style without passive filler phrases.")
    k_det = keywords["details"]
    if k_det["mode"] == "job_description" and k_det["match_percentage"] >= 70:
        strengths.append(
            f"High keyword alignment ({k_det['match_percentage']}%) with the target job description."
        )
    elif len(k_det["recognized_skills"]) >= 8:
        strengths.append(
            f"Rich technical/domain vocabulary ({len(k_det['recognized_skills'])} recognized skills detected)."
        )
    if 300 <= word_count <= 950 and formatting["category_score"].score >= 17:
        strengths.append(f"Optimal ATS length ({word_count} words) with clean formatting.")
    return strengths


TECH_SKILL_CATEGORIES: dict[str, tuple[str, ...]] = {
    "Programming Languages": (
        "python", "java", "javascript", "typescript", "go", "golang", "rust",
        "c++", "c#", "ruby", "php", "swift", "kotlin", "scala", "sql", "r", "bash",
    ),
    "Frontend & UI": (
        "html", "css", "sass", "react", "angular", "vue", "next.js",
        "responsive design", "accessibility", "state management", "figma",
        "webpack", "vite",
    ),
    "Backend & APIs": (
        "node.js", "django", "flask", "fastapi", "spring", "spring boot",
        "express", "graphql", "rest api", "microservices", "system design",
        "oauth", "jwt",
    ),
    "Databases & Data": (
        "postgresql", "mysql", "mongodb", "redis", "elasticsearch", "nosql",
        "snowflake", "bigquery", "pandas", "numpy", "scikit-learn", "tensorflow",
        "pytorch", "spark", "airflow", "etl", "data pipeline", "tableau",
        "power bi", "excel", "looker", "machine learning", "deep learning",
        "nlp", "statistics", "forecasting", "data visualization",
    ),
    "Cloud & DevOps": (
        "aws", "azure", "gcp", "docker", "kubernetes", "terraform", "ansible",
        "jenkins", "github actions", "ci/cd", "linux", "prometheus", "grafana",
        "serverless", "lambda", "s3", "ec2", "dynamodb", "networking", "security",
    ),
    "Testing & Engineering Tools": (
        "git", "unit testing", "integration testing", "pytest", "jest",
        "selenium", "playwright", "cypress", "agile", "scrum", "jira",
    ),
}

COMMUNICATION_COLLAB_TERMS = (
    "collaborated", "collaboration", "cross-functional", "mentored", "mentor",
    "stakeholder", "stakeholders", "presented", "presentation", "documented",
    "documentation", "communication", "communicated", "coordinated", "led",
    "leadership", "client", "clients", "user research", "reviews", "training",
    "negotiated", "partnered", "facilitated", "agile", "scrum", "reporting",
)


def _skill_level(score: int) -> str:
    if score >= 75:
        return "Strong"
    if score >= 55:
        return "Good"
    if score >= 35:
        return "Developing"
    return "Needs Expansion"


def _extract_section_text(lines: list[str], sections: dict[str, Any], target_keys: tuple[str, ...]) -> str:
    positions = sorted(sections.get("positions", []), key=lambda x: x[0])
    chunks: list[str] = []
    for idx, (line_idx, sec_key, _) in enumerate(positions):
        if sec_key not in target_keys:
            continue
        next_idx = positions[idx + 1][0] if idx + 1 < len(positions) else len(lines)
        chunks.extend(lines[line_idx + 1 : next_idx])
    return "\n".join(chunks)


def _analyze_skills_profile(
    text: str,
    lines: list[str],
    sections: dict[str, Any],
    bullets: dict[str, Any],
) -> dict[str, Any]:
    lower_text = text.lower()
    exp_text = _extract_section_text(lines, sections, ("experience", "projects")).lower()
    skills_sec_text = _extract_section_text(lines, sections, ("skills",)).lower()

    categorized: dict[str, list[str]] = {}
    all_tech: set[str] = set()
    for cat_name, terms in TECH_SKILL_CATEGORIES.items():
        matched_terms = [term for term in terms if _term_in_text(term, lower_text)]
        if matched_terms:
            categorized[cat_name] = matched_terms
            all_tech.update(matched_terms)

    demonstrated = sorted(term for term in all_tech if _term_in_text(term, exp_text)) if exp_text else []
    listed_only = sorted(
        term for term in all_tech
        if skills_sec_text and _term_in_text(term, skills_sec_text) and term not in demonstrated
    )

    # Technical score (0-100)
    breadth_pts = min(50, round((len(all_tech) / 12) * 50))
    category_pts = min(25, len(categorized) * 7)
    proof_pts = (
        min(25, round((len(demonstrated) / max(1, len(all_tech))) * 25))
        if all_tech
        else 0
    )
    tech_score = min(100, breadth_pts + category_pts + proof_pts)
    tech_level = _skill_level(tech_score)

    tech_recs: list[str] = []
    if len(all_tech) < 5:
        tech_recs.append(
            "Add specific tools, programming languages, databases, or platforms you have used in a dedicated Technical Skills section."
        )
    if listed_only:
        sample_unproven = ", ".join(listed_only[:5])
        tech_recs.append(
            f"Show practical proof for listed skills ({sample_unproven}) inside your Work Experience or Projects bullets."
        )
    if len(categorized) <= 1 and all_tech:
        tech_recs.append(
            "Broaden visibility across testing, version control (Git), databases, or cloud/deployment tools you use alongside your primary stack."
        )

    tech_summary = (
        f"{len(all_tech)} technical skills detected across {len(categorized)} domain(s); "
        f"{len(demonstrated)} demonstrated in Experience/Projects."
        if all_tech
        else "No recognizable technical stack keywords detected yet."
    )

    # Communication analysis (0-100)
    b_det = bullets["details"]
    total_b = b_det["total_bullets"]
    strong_b = b_det["strong_verb_bullets"]
    weak_b = b_det["weak_phrase_bullets"]
    has_summary = sections["details"]["summary"]["found"]

    collab_found = [
        term for term in COMMUNICATION_COLLAB_TERMS
        if re.search(rf"(?<![A-Za-z]){re.escape(term)}(?![A-Za-z])", lower_text)
    ]

    # Bullet conciseness check (ideal 8-30 words)
    bullet_texts = [
        re.sub(r"^(?:[-*•▪◦‣–]|\d+[.)])\s+", "", ln).strip()
        for ln in lines
        if re.match(r"^(?:[-*•▪◦‣–]|\d+[.)])\s+\S+", ln)
    ]
    concise_bullets = [b for b in bullet_texts if 7 <= len(b.split()) <= 32]
    conciseness_ratio = (len(concise_bullets) / len(bullet_texts)) if bullet_texts else 0.0

    active_voice_pct = round((strong_b / total_b) * 100) if total_b else 0
    first_person_count = sum(
        1 for ln in lines if re.search(r"\b(?:I|my|me|myself)\b", ln) and len(ln.split()) >= 5
    )

    comm_score = 0
    comm_score += round((active_voice_pct / 100) * 35)
    comm_score += round(conciseness_ratio * 25)
    comm_score += 15 if has_summary else 4
    comm_score += min(20, len(collab_found) * 4)
    comm_score += 5 if (weak_b == 0 and first_person_count == 0) else 0
    comm_score = max(0, min(100, comm_score))
    comm_level = _skill_level(comm_score)

    comm_strengths: list[str] = []
    comm_recs: list[str] = []

    if active_voice_pct >= 70:
        comm_strengths.append(f"Clear ownership voice ({active_voice_pct}% of bullets start with strong action verbs).")
    else:
        comm_recs.append("Start more bullet points with direct action verbs ('Led', 'Presented', 'Collaborated', 'Delivered') instead of passive phrasing.")

    if len(collab_found) >= 3:
        comm_strengths.append(
            f"Shows teamwork and stakeholder communication ({', '.join(collab_found[:4])})."
        )
    else:
        comm_recs.append(
            "Highlight collaboration, mentoring, documentation, or stakeholder communication (e.g., 'Collaborated with product & QA teams' or 'Mentored 3 junior engineers')."
        )

    if has_summary:
        comm_strengths.append("Includes an executive/professional summary for quick recruiter framing.")
    else:
        comm_recs.append("Add a 2–3 line Summary at the top to communicate your core strengths clearly.")

    if weak_b > 0 or first_person_count > 0:
        comm_recs.append(
            f"Eliminate {weak_b} passive phrase(s) and {first_person_count} first-person pronoun line(s) for crisp professional tone."
        )

    if bullet_texts and conciseness_ratio < 0.7:
        comm_recs.append("Keep bullets concise (1–2 lines, ~10–25 words each) so key points scan effortlessly.")

    comm_summary = (
        f"Active voice {active_voice_pct}%, {len(collab_found)} collaboration/leadership signal(s) detected."
    )

    return {
        "technical": {
            "score": tech_score,
            "level": tech_level,
            "summary": tech_summary,
            "total_detected": len(all_tech),
            "categories": categorized,
            "demonstrated_in_experience": demonstrated,
            "skills_only_unproven": listed_only,
            "recommendations": tech_recs,
        },
        "communication": {
            "score": comm_score,
            "level": comm_level,
            "summary": comm_summary,
            "signals": {
                "active_voice_pct": active_voice_pct,
                "concise_bullets_pct": round(conciseness_ratio * 100),
                "has_summary": has_summary,
                "collaboration_terms": collab_found[:10],
                "passive_or_first_person_count": weak_b + first_person_count,
            },
            "strengths": comm_strengths,
            "recommendations": comm_recs,
        },
    }


def _infer_seniority_level(text: str, sections: dict[str, Any]) -> str:
    lower = text.lower()
    years_matches = [int(y) for y in re.findall(r"\b(\d{1,2})\+?\s*years?\b", lower)]
    max_years = max(years_matches) if years_matches else 0
    date_count = len(DATE_RANGE_REGEX.findall(text))

    senior_cues = len(
        re.findall(r"\b(?:senior|lead|principal|staff|architect|architected|mentored|head of|manager)\b", lower)
    )
    if max_years >= 5 or senior_cues >= 2 or date_count >= 4:
        return "Senior / Lead"
    if max_years >= 2 or date_count >= 2 or sections["details"]["experience"]["line_count"] >= 6:
        return "Mid-Level"
    return "Entry-Level / Junior"


def _build_job_website_links(query: str) -> list[dict[str, str]]:
    clean_query = " ".join(query.split()).strip()
    encoded = quote_plus(clean_query)
    naukri_slug = re.sub(r"[^a-z0-9]+", "-", clean_query.lower()).strip("-")
    return [
        {
            "site": "LinkedIn",
            "url": f"https://www.linkedin.com/jobs/search/?keywords={encoded}",
        },
        {
            "site": "Indeed",
            "url": f"https://www.indeed.com/jobs?q={encoded}",
        },
        {
            "site": "Glassdoor",
            "url": f"https://www.glassdoor.com/Job/jobs.htm?sc.keyword={encoded}",
        },
        {
            "site": "Naukri",
            "url": f"https://www.naukri.com/{naukri_slug}-jobs",
        },
        {
            "site": "SimplyHired",
            "url": f"https://www.simplyhired.com/search?q={encoded}",
        },
    ]


def _analyze_job_opportunities(
    text: str,
    sections: dict[str, Any],
    bullets: dict[str, Any],
) -> dict[str, Any]:
    lower_text = text.lower()
    estimated_level = _infer_seniority_level(text, sections)
    opportunities: list[dict[str, Any]] = []

    for role_key, profile in ROLE_PROFILES.items():
        if role_key == "general":
            continue
        keywords = profile["keywords"]
        matched = [kw for kw in keywords if _term_in_text(kw, lower_text)]
        missing = [kw for kw in keywords if kw not in matched]
        match_pct = round((len(matched) / len(keywords)) * 100) if keywords else 0

        if match_pct >= 55:
            fit_tier = "Best Match"
        elif match_pct >= 30:
            fit_tier = "Strong Potential"
        else:
            fit_tier = "Emerging / Upskill"

        if matched:
            why_fit = f"Your resume already covers {len(matched)} core skills ({', '.join(matched[:4])})."
        else:
            why_fit = "Entry path if you add foundational skills from this track."

        sample_titles = profile.get("sample_titles", [profile["label"]])
        query_skills = matched[:3] if matched else keywords[:2]
        role_query = f"{sample_titles[0]} {' '.join(query_skills)}".strip()

        opportunities.append(
            {
                "role_key": role_key,
                "title": profile["label"],
                "category": profile.get("category", "General"),
                "match_percentage": match_pct,
                "fit_tier": fit_tier,
                "matched_skills": matched,
                "missing_skills": missing[:6],
                "sample_titles": sample_titles,
                "why_fit": why_fit,
                "search_query": role_query,
                "job_links": _build_job_website_links(role_query),
            }
        )

    opportunities.sort(key=lambda item: (-item["match_percentage"], item["title"]))

    top_matches = opportunities[:6]
    strong_fit_count = sum(1 for item in opportunities if item["match_percentage"] >= 30)

    if strong_fit_count == 0 and bullets["details"]["total_bullets"] > 0:
        headline = "Add specific technical/domain tools to unlock higher-confidence role matches."
    elif top_matches and top_matches[0]["match_percentage"] >= 55:
        headline = f"Strongest fit for {top_matches[0]['title']} ({top_matches[0]['match_percentage']}% skill match)."
    elif top_matches:
        headline = f"Closest alignment with {top_matches[0]['title']}; targeted upskilling can boost your match."
    else:
        headline = "Upload a detailed resume to discover matching job opportunities."

    level_prefix = {
        "Entry-Level / Junior": "Junior",
        "Mid-Level": "",
        "Senior / Lead": "Senior",
    }.get(estimated_level, "")

    if top_matches and top_matches[0]["matched_skills"]:
        top_role_title = top_matches[0]["sample_titles"][0]
        top_skills = top_matches[0]["matched_skills"][:4]
        overall_query = " ".join(part for part in [level_prefix, top_role_title, *top_skills] if part)
    else:
        overall_query = " ".join(part for part in [level_prefix, "Software Developer"] if part)

    return {
        "estimated_level": estimated_level,
        "headline": headline,
        "skill_search_query": overall_query,
        "skill_search_links": _build_job_website_links(overall_query),
        "recommended_roles": top_matches,
    }
