from __future__ import annotations

import logging
import math
from typing import Any

from ats_checker.core.models import CandidateRecord, MatchResult, ParsedJD, Skill, SkillMatch
from ats_checker.matchers.base import BaseMatcher

logger = logging.getLogger(__name__)

_DEFAULT_MODEL_NAME = "all-MiniLM-L6-v2"
_DEFAULT_MODEL_REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"


class SemanticMatcher(BaseMatcher):
    """Embedding-based semantic matcher with lazy sentence-transformers loading."""

    PREFERRED_MATCH_WEIGHT = 1.5
    REQUIRED_MATCH_WEIGHT = 2.0

    def __init__(self, model_name: str = _DEFAULT_MODEL_NAME, threshold: float = 0.50) -> None:
        self.model_name = model_name
        self.threshold = threshold
        self._model: Any | None = None
        self._load_attempted = False

    def match(self, candidate: CandidateRecord, parsed_jd: ParsedJD) -> MatchResult:
        if not self._ensure_model():
            return MatchResult()

        cv_segments = self._build_cv_segments(candidate)
        if not cv_segments:
            return MatchResult(
                missing_required=list(parsed_jd.required.skills),
                missing_preferred=list(parsed_jd.preferred.skills),
            )

        responsibility_context = " ".join(parsed_jd.responsibilities).strip()
        jd_requirements = [
            ("required", skill, self._build_jd_text(skill, responsibility_context))
            for skill in parsed_jd.required.skills
        ]
        jd_requirements.extend(
            ("preferred", skill, self._build_jd_text(skill, responsibility_context))
            for skill in parsed_jd.preferred.skills
        )

        if not jd_requirements:
            return MatchResult()

        jd_embeddings = self._encode([text for _, _, text in jd_requirements])
        cv_embeddings = self._encode([text for _, text in cv_segments])
        similarity_matrix = self._compute_similarity(jd_embeddings, cv_embeddings)

        matches: list[SkillMatch] = []
        missing_required: list[str] = []
        missing_preferred: list[str] = []

        for row_index, (bucket, skill, _) in enumerate(jd_requirements):
            row = similarity_matrix[row_index] if row_index < len(similarity_matrix) else []
            if not row:
                if bucket == "required":
                    missing_required.append(skill)
                else:
                    missing_preferred.append(skill)
                continue

            best_index, best_score = max(enumerate(row), key=lambda item: item[1])
            if best_score >= self.threshold:
                location = cv_segments[best_index][0]
                matches.append(
                    SkillMatch(
                        skill=skill,
                        match_type="semantic",
                        confidence=round(best_score, 4),
                        cv_location=location,
                        jd_requirement=bucket,
                    )
                )
            elif bucket == "required":
                missing_required.append(skill)
            else:
                missing_preferred.append(skill)

        achieved = (
            (len(parsed_jd.required.skills) - len(missing_required)) * self.REQUIRED_MATCH_WEIGHT
        ) + (
            (len(parsed_jd.preferred.skills) - len(missing_preferred)) * self.PREFERRED_MATCH_WEIGHT
        )
        possible = (len(parsed_jd.required.skills) * self.REQUIRED_MATCH_WEIGHT) + (
            len(parsed_jd.preferred.skills) * self.PREFERRED_MATCH_WEIGHT
        )
        overall = round((achieved / possible) * 100, 2) if possible else 0.0

        return MatchResult(
            skill_matches=matches,
            missing_required=missing_required,
            missing_preferred=missing_preferred,
            experience_match_score=0.0,
            education_match_score=0.0,
            overall_match_pct=overall,
        )

    def _encode(self, texts: list[str]) -> Any:
        """Encode texts with the loaded sentence-transformers model."""
        if self._model is None:
            raise RuntimeError("sentence-transformers model is not loaded")
        return self._model.encode(texts, convert_to_tensor=False, normalize_embeddings=True)

    def _compute_similarity(self, jd_embeddings: Any, cv_embeddings: Any) -> list[list[float]]:
        """Compute a cosine similarity matrix for JD and CV embedding collections."""
        jd_vectors = self._as_vectors(jd_embeddings)
        cv_vectors = self._as_vectors(cv_embeddings)
        similarity: list[list[float]] = []
        for jd_vector in jd_vectors:
            similarity.append(
                [self._cosine_similarity(jd_vector, cv_vector) for cv_vector in cv_vectors]
            )
        return similarity

    @property
    def available(self) -> bool:
        """Return whether the sentence-transformers model can be used."""
        return self._ensure_model()

    def _ensure_model(self) -> bool:
        if self._model is not None:
            return True
        if self._load_attempted:
            return False
        self._load_attempted = True
        try:
            from sentence_transformers import SentenceTransformer

            revision = _DEFAULT_MODEL_REVISION if self.model_name == _DEFAULT_MODEL_NAME else None
            self._model = SentenceTransformer(self.model_name, revision=revision)
        except ImportError:
            logger.info("sentence-transformers is unavailable; semantic matching disabled")
            self._model = None
        except Exception:
            logger.exception("failed to load semantic matcher model %s", self.model_name)
            self._model = None
        return self._model is not None

    @staticmethod
    def _build_cv_segments(candidate: CandidateRecord) -> list[tuple[str, str]]:
        segments: list[tuple[str, str]] = []
        if candidate.summary.strip():
            segments.append(("summary", candidate.summary.strip()))
        for skill in candidate.skills:
            skill_text = SemanticMatcher._skill_text(skill)
            if skill_text:
                segments.append(("skills", skill_text))
        for entry in candidate.experience:
            blob = " ".join(
                filter(
                    None,
                    [
                        entry.title or "",
                        entry.company or "",
                        entry.description,
                        " ".join(entry.skills),
                    ],
                )
            ).strip()
            if blob:
                segments.append(("experience", blob))
        return segments

    @staticmethod
    def _build_jd_text(skill: str, responsibility_context: str) -> str:
        if not responsibility_context:
            return skill
        return f"{skill}. Responsibilities: {responsibility_context}"

    @staticmethod
    def _skill_text(skill: Skill) -> str:
        if skill.esco_uri and skill.canonical_name:
            return skill.canonical_name.strip()
        return (skill.name or skill.canonical_name or "").strip()

    @staticmethod
    def _as_vectors(embeddings: Any) -> list[list[float]]:
        if hasattr(embeddings, "tolist"):
            embeddings = embeddings.tolist()
        if not embeddings:
            return []
        if isinstance(embeddings[0], (int, float)):
            return [[float(value) for value in embeddings]]
        return [[float(value) for value in vector] for vector in embeddings]

    @staticmethod
    def _cosine_similarity(left: list[float], right: list[float]) -> float:
        if not left or not right or len(left) != len(right):
            return 0.0
        numerator = sum(a * b for a, b in zip(left, right, strict=False))
        left_norm = math.sqrt(sum(a * a for a in left))
        right_norm = math.sqrt(sum(b * b for b in right))
        if left_norm == 0.0 or right_norm == 0.0:
            return 0.0
        return numerator / (left_norm * right_norm)
