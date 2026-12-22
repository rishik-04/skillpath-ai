"""
Resume Parser & NLP Skill Extraction Helper.

Extracts raw text from PDF/DOCX/TXT resumes, segments sections (Summary, Skills,
Projects, Internships/Experience, Education), applies the existing SkillPath AI
NLP skill-normalization pipeline (`JobDescriptionSkillExtractor`), and generates
non-destructive skill rating suggestions + project experience snippets.
"""

from __future__ import annotations

import io
import re
import zipfile
from typing import Dict, List, Optional, Tuple
from xml.etree import ElementTree as ET

from ml.nlp_extractor import JobDescriptionSkillExtractor

MAX_RESUME_BYTES = 10 * 1024 * 1024  # 10 MB

SECTION_HEADERS = (
    ("projects", re.compile(r"^(?:academic\s+|personal\s+|key\s+|selected\s+)?projects?(?:\s*&\s*.*)?$", re.I)),
    ("internships", re.compile(r"^(?:internships?|work\s+experience|professional\s+experience|experience|employment)$", re.I)),
    ("skills", re.compile(r"^(?:technical\s+skills|core\s+skills|skills|technologies|tools\s*&\s*technologies)$", re.I)),
    ("certifications", re.compile(r"^(?:certifications?|courses|achievements|awards)$", re.I)),
    ("education", re.compile(r"^(?:education|academic\s+background|qualifications)$", re.I)),
    ("summary", re.compile(r"^(?:summary|profile|objective|about(?:\s+me)?)$", re.I)),
)

INLINE_SECTION_HINTS = {
    "projects": ("project:", "built ", "developed ", "implemented ", "designed ", "capstone"),
    "internships": ("intern", "internship", "worked at", "software engineer", "data analyst intern"),
}


def _extract_docx_fallback(content: bytes) -> str:
    """Pure-stdlib DOCX text extraction fallback reading word/document.xml."""
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        if "word/document.xml" not in zf.namelist():
            raise ValueError("Invalid DOCX archive: missing word/document.xml")
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    paragraphs: List[str] = []
    for para in root.iter():
        if para.tag.endswith("}p"):
            texts = [node.text for node in para.iter() if node.tag.endswith("}t") and node.text]
            joined = "".join(texts).strip()
            if joined:
                paragraphs.append(joined)
    return "\n".join(paragraphs)


def extract_text_from_resume(filename: str, content: bytes) -> str:
    """Extract plain text from uploaded PDF, DOCX, or TXT resume bytes."""
    if not content:
        raise ValueError("Uploaded resume file is empty.")
    if len(content) > MAX_RESUME_BYTES:
        raise ValueError("Resume file exceeds 10 MB limit.")

    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in (filename or "") else ""
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError("PDF parsing requires pypdf (`pip install pypdf`).") from exc
        reader = PdfReader(io.BytesIO(content))
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
        text = "\n".join(p for p in pages if p)
        if not text.strip():
            raise ValueError("Could not extract readable text from PDF (scanned image PDFs are not supported).")
        return text

    if ext == ".docx":
        try:
            import docx  # type: ignore

            doc = docx.Document(io.BytesIO(content))
            parts: List[str] = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
            for table in doc.tables:
                for row in table.rows:
                    row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text and cell.text.strip())
                    if row_txt:
                        parts.append(row_txt)
            text = "\n".join(parts)
        except ImportError:
            text = _extract_docx_fallback(content)

        if not text.strip():
            raise ValueError("Could not extract readable text from DOCX file.")
        return text

    if ext in (".txt", ".md"):
        text = content.decode("utf-8", errors="replace").strip()
        if not text:
            raise ValueError("Uploaded text resume is empty.")
        return text

    raise ValueError("Unsupported file format. Please upload a .pdf or .docx resume.")


def _detect_section_heading(line: str) -> Optional[str]:
    clean = re.sub(r"[:\-–—|_]+$", "", line.strip()).strip()
    if not clean or len(clean.split()) > 5:
        return None
    for section_name, pattern in SECTION_HEADERS:
        if pattern.match(clean):
            return section_name
    return None


def _segment_resume_lines(raw_text: str) -> List[Tuple[str, str]]:
    """Return list of (section_name, line_text) pairs preserving resume context."""
    segmented: List[Tuple[str, str]] = []
    current_section = "summary"
    for raw_line in raw_text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue
        heading = _detect_section_heading(line)
        if heading:
            current_section = heading
            continue
        lower = line.lower()
        effective_section = current_section
        if effective_section in ("summary", "other"):
            if any(h in lower for h in INLINE_SECTION_HINTS["projects"]):
                effective_section = "projects"
            elif any(h in lower for h in INLINE_SECTION_HINTS["internships"]):
                effective_section = "internships"
        segmented.append((effective_section, line))
    return segmented


def _trim_snippet(text: str, max_len: int = 160) -> str:
    clean = re.sub(r"^[\-\*\u2022\d\.\)\s]+", "", text).strip()
    if len(clean) <= max_len:
        return clean
    return clean[: max_len - 3].rstrip() + "..."


def parse_resume_skills(
    raw_text: str,
    extractor: JobDescriptionSkillExtractor,
    existing_user_skills: Optional[Dict[int, dict]] = None,
    skill_id_by_name: Optional[Dict[str, int]] = None,
) -> dict:
    """
    Identify canonical skills, project/internship technologies, and non-destructive
    self-rating suggestions from extracted resume text.
    """
    existing_map = existing_user_skills or {}
    id_lookup = skill_id_by_name or {}
    segmented = _segment_resume_lines(raw_text)

    # Track matches per canonical skill across resume lines & sections
    skill_hits: Dict[str, dict] = {}
    experiences: List[dict] = []

    for section, line in segmented:
        line_skills: List[str] = []
        for _phrase, pattern, skill_meta in extractor.phrase_patterns:
            canonical = skill_meta["skill_name"]
            if canonical in line_skills:
                continue
            match = pattern.search(line)
            if not match:
                continue
            line_skills.append(canonical)
            entry = skill_hits.setdefault(
                canonical,
                {
                    "skill_id": id_lookup.get(canonical, skill_meta.get("skill_id")),
                    "skill_name": canonical,
                    "category": skill_meta["category"],
                    "sections": set(),
                    "mentions": 0,
                    "best_snippet": "",
                    "best_rank": -1,
                },
            )
            entry["sections"].add(section)
            entry["mentions"] += 1

            section_rank = {"projects": 4, "internships": 4, "skills": 2, "certifications": 2}.get(section, 1)
            if section_rank > entry["best_rank"]:
                entry["best_rank"] = section_rank
                label = "Project" if section == "projects" else "Internship/Exp" if section == "internships" else "Resume"
                entry["best_snippet"] = f"[{label}] {_trim_snippet(line)}"

        if section in ("projects", "internships") and line_skills:
            experiences.append(
                {
                    "section": section,
                    "snippet": _trim_snippet(line, 180),
                    "skills": line_skills,
                }
            )

    suggestions: List[dict] = []
    for canonical, hit in skill_hits.items():
        sections = hit["sections"]
        in_project_or_intern = "projects" in sections or "internships" in sections
        if in_project_or_intern and (hit["mentions"] >= 2 or "skills" in sections):
            suggested_rating = 75.0
        elif in_project_or_intern:
            suggested_rating = 50.0
        else:
            suggested_rating = 25.0

        skill_id = hit["skill_id"]
        existing = existing_map.get(skill_id, {}) if skill_id is not None else {}
        existing_self = float(existing.get("self_rating", 0.0) or 0.0)
        verified_score = existing.get("verified_score")
        is_verified = bool(existing.get("is_verified", False))
        existing_project = existing.get("project_experience") or ""

        # Guardrail: never downgrade existing higher self-rating or overwrite verified test scores
        recommended_rating = max(existing_self, suggested_rating)
        preserve_verified = is_verified
        already_higher = existing_self >= suggested_rating

        suggestions.append(
            {
                "skill_id": skill_id,
                "skill_name": canonical,
                "category": hit["category"],
                "sections": sorted(sections),
                "mentions": hit["mentions"],
                "suggested_rating": suggested_rating,
                "recommended_rating": recommended_rating,
                "existing_self_rating": existing_self,
                "verified_score": verified_score,
                "is_verified": is_verified,
                "preserve_verified": preserve_verified,
                "already_higher": already_higher,
                "project_snippet": hit["best_snippet"] or existing_project,
                "existing_project_experience": existing_project,
            }
        )

    suggestions.sort(
        key=lambda item: (
            0 if not item["is_verified"] and not item["already_higher"] else 1,
            -item["suggested_rating"],
            -item["mentions"],
            item["skill_name"],
        )
    )

    return {
        "detected_count": len(suggestions),
        "project_internship_count": len(experiences),
        "experiences": experiences[:12],
        "suggestions": suggestions,
    }
