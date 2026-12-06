"""
Component 1: Job Description NLP Skill Extraction Pipeline.

Extracts canonical technical skills from raw job descriptions, distinguishes
required vs. preferred skills from contextual cues, and ranks extracted
terms using TF-IDF relevance without inventing requirements outside the
curated skill taxonomy.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer

try:
    import spacy
    _SPACY_NLP = None
    for model_name in ("en_core_web_sm",):
        try:
            _SPACY_NLP = spacy.load(model_name)
            break
        except Exception:
            _SPACY_NLP = None
except Exception:
    _SPACY_NLP = None


PREFERRED_CUES = (
    "preferred",
    "nice to have",
    "good to have",
    "bonus",
    "plus",
    "optional",
    "desirable",
    "advantage",
)

REQUIRED_CUES = (
    "required",
    "must have",
    "essential",
    "proficient in",
    "mandatory",
    "strong",
    "minimum",
    "looking for",
    "seeking",
)


@dataclass
class ExtractedSkill:
    skill_name: str
    category: str
    requirement_type: str  # "required" or "preferred"
    matched_phrase: str
    tfidf_score: float


class JobDescriptionSkillExtractor:
    """Extracts and normalizes technical skills from job description text."""

    def __init__(self, skills_catalog: List[dict], corpus_texts: Optional[List[str]] = None):
        self.skills_catalog = skills_catalog
        self.alias_to_skill: Dict[str, dict] = {}
        self.phrase_patterns: List[Tuple[str, re.Pattern, dict]] = []

        for skill in skills_catalog:
            canonical = skill["skill_name"]
            terms = [canonical] + skill.get("aliases", [])
            # Also allow splitting compound skill labels like "Pandas & NumPy" or "AWS / Cloud Platforms"
            expanded_terms = set()
            for term in terms:
                clean = self._normalize_text(term)
                if clean:
                    expanded_terms.add(clean)
                if "&" in term or "/" in term:
                    for part in re.split(r"[&/]", term):
                        part_clean = self._normalize_text(part)
                        if len(part_clean) >= 3:
                            expanded_terms.add(part_clean)

            for term in expanded_terms:
                self.alias_to_skill[term] = skill
                escaped = re.escape(term)
                pattern = re.compile(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])", re.IGNORECASE)
                self.phrase_patterns.append((term, pattern, skill))

        # Longer phrases match first so "machine learning" precedes "ml" or "learning"
        self.phrase_patterns.sort(key=lambda item: len(item[0]), reverse=True)

        self.vectorizer: Optional[TfidfVectorizer] = None
        if corpus_texts:
            cleaned_corpus = [self._normalize_text(t) for t in corpus_texts if t]
            if cleaned_corpus:
                self.vectorizer = TfidfVectorizer(ngram_range=(1, 3), stop_words="english")
                self.vectorizer.fit(cleaned_corpus)

    @staticmethod
    def _normalize_text(text: str) -> str:
        text = text.lower()
        text = re.sub(r"\s+", " ", text).strip()
        return text

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        if _SPACY_NLP is not None:
            doc = _SPACY_NLP(text)
            return [tok.lemma_.lower() for tok in doc if not tok.is_punct and not tok.is_space]
        return re.findall(r"[a-z0-9+#./-]+", text.lower())

    def _split_clauses(self, text: str) -> List[Tuple[str, str]]:
        """Split text into sentences/clauses and label each clause's cue context."""
        clauses = re.split(r"[.\n;]+", text)
        labeled: List[Tuple[str, str]] = []
        current_mode = "required"
        for raw_clause in clauses:
            clause = raw_clause.strip()
            if not clause:
                continue
            lower = clause.lower()
            if any(cue in lower for cue in PREFERRED_CUES):
                current_mode = "preferred"
            elif any(cue in lower for cue in REQUIRED_CUES):
                current_mode = "required"
            labeled.append((clause, current_mode))
        return labeled

    def _term_tfidf(self, normalized_doc: str, phrase: str) -> float:
        if self.vectorizer is None:
            # Fallback normalized term frequency
            count = len(re.findall(re.escape(phrase), normalized_doc))
            return round(min(1.0, count * 0.25), 4)
        vec = self.vectorizer.transform([normalized_doc])
        vocab = self.vectorizer.vocabulary_
        if phrase in vocab:
            return round(float(vec[0, vocab[phrase]]), 4)
        tokens = [t for t in phrase.split() if t in vocab]
        if tokens:
            scores = [float(vec[0, vocab[t]]) for t in tokens]
            return round(sum(scores) / len(scores), 4)
        return 0.15

    def extract(self, description: str) -> List[ExtractedSkill]:
        """Extract canonical required and preferred skills from a job description."""
        if not description or not description.strip():
            return []

        clauses = self._split_clauses(description)
        normalized_full = self._normalize_text(description)
        found: Dict[str, ExtractedSkill] = {}

        for clause_text, clause_mode in clauses:
            for phrase, pattern, skill_meta in self.phrase_patterns:
                canonical = skill_meta["skill_name"]
                if canonical in found:
                    continue
                match = pattern.search(clause_text)
                if match:
                    tfidf_val = self._term_tfidf(normalized_full, phrase)
                    found[canonical] = ExtractedSkill(
                        skill_name=canonical,
                        category=skill_meta["category"],
                        requirement_type=clause_mode,
                        matched_phrase=match.group(0),
                        tfidf_score=tfidf_val,
                    )

        results = list(found.values())
        results.sort(key=lambda item: (0 if item.requirement_type == "required" else 1, -item.tfidf_score, item.skill_name))
        return results

    def extract_summary(self, description: str) -> dict:
        extracted = self.extract(description)
        tokens = self._tokenize(description)
        return {
            "nlp_backend": "spacy+tfidf" if _SPACY_NLP is not None else "regex-phrase+tfidf",
            "token_count": len(tokens),
            "required_skills": [s.__dict__ for s in extracted if s.requirement_type == "required"],
            "preferred_skills": [s.__dict__ for s in extracted if s.requirement_type == "preferred"],
            "all_extracted_names": [s.skill_name for s in extracted],
        }
