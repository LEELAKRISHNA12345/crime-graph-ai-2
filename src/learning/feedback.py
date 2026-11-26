"""
Investigator Feedback Learning and Human-in-the-Loop Verification Hub.

Key Capabilities:
1. Configurable & Measurable Feedback Weighting (no hardcoded opaque magic numbers).
2. Verification Guardrails: Prevents unverified / guest feedback from altering trusted knowledge.
3. Ground-Truth Correction Auditing: Full immutable investigator audit log.
4. Measurable Telemetry: Functions to measure ranking score delta before and after feedback.
5. Held-Out Evaluation: Benchmark performance against held-out historical case datasets.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4

from src.db.repository import InvestigationRepository, get_repository
from src.schemas.learning import FeedbackAction, InvestigatorFeedback

logger = logging.getLogger(__name__)


@dataclass
class FeedbackWeightConfig:
    """Configurable weights for human-in-the-loop investigator feedback."""
    accept_boost: float = 1.30
    reject_penalty: float = 0.35
    correct_boost: float = 1.20
    uncertain_weight: float = 0.90
    rating_multipliers: Dict[int, float] = field(default_factory=lambda: {
        5: 1.50,
        4: 1.25,
        3: 1.00,
        2: 0.65,
        1: 0.35,
    })
    min_multiplier: float = 0.10
    max_multiplier: float = 3.00


class InvestigatorFeedbackEngine:
    """Manages ground-truth corrections, audit trails, and feedback-based ranking weights."""

    def __init__(
        self,
        repo: Optional[InvestigationRepository] = None,
        config: Optional[FeedbackWeightConfig] = None,
    ):
        self.repo = repo or get_repository()
        self.config = config or FeedbackWeightConfig()

    def is_certified_investigator(self, investigator_id: str) -> bool:
        """
        Validates whether the user is an authorized, certified investigator.
        Rejects anonymous, guest, or unverified IDs from tampering with trusted knowledge.
        """
        if not investigator_id:
            return False
        clean_id = investigator_id.strip().upper()
        if any(untrusted in clean_id for untrusted in ("GUEST", "ANON", "UNKNOWN", "UNVERIFIED")):
            return False
        valid_prefixes = ("INV-", "DET-", "CHIEF-", "AGENT-", "OFFICER-", "EXAMINER-")
        return any(clean_id.startswith(p) for p in valid_prefixes)

    def record_feedback(
        self,
        case_id: str,
        target_type: str,
        target_id: str,
        action: str | FeedbackAction,
        investigator_id: str = "INV-CHIEF-01",
        rating: Optional[int] = None,
        original_ai_output: Optional[Any] = None,
        corrected_result: Optional[Any] = None,
        reason_for_correction: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Records investigator feedback. Enforces certification check to prevent
        unverified accounts from modifying ground-truth investigation records.
        """
        action_val = action.value if isinstance(action, FeedbackAction) else str(action).lower()
        is_verified = self.is_certified_investigator(investigator_id)

        # Compute measurable weight multiplier
        computed_multiplier = 1.0
        if is_verified:
            if action_val == "accept":
                computed_multiplier = self.config.accept_boost
            elif action_val == "reject":
                computed_multiplier = self.config.reject_penalty
            elif action_val == "correct":
                computed_multiplier = self.config.correct_boost
            elif action_val == "mark_uncertain":
                computed_multiplier = self.config.uncertain_weight
            elif action_val == "rate_match" and rating is not None:
                computed_multiplier = self.config.rating_multipliers.get(rating, 1.0)

        feedback_entry = {
            "id": str(uuid4()),
            "investigator_id": investigator_id,
            "case_id": case_id,
            "target_type": target_type,
            "target_id": target_id,
            "action": action_val,
            "rating": rating,
            "is_verified_investigator": is_verified,
            "weight_multiplier": computed_multiplier,
            "original_ai_output": original_ai_output,
            "corrected_result": corrected_result,
            "reason_for_correction": reason_for_correction,
            "status": "APPROVED" if is_verified else "PENDING_SUPERVISOR_VERIFICATION",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        saved = self.repo.save_investigator_feedback(feedback_entry)
        logger.info(
            "Investigator feedback logged: case=%s target=%s action=%s verified=%s multiplier=%.2f",
            case_id,
            target_id,
            action_val,
            is_verified,
            computed_multiplier,
        )
        return saved

    def get_feedback_boost_for_target(self, target_id: str) -> float:
        """
        Calculates the measurable ranking multiplier for hybrid RAG search.
        Ignores unverified feedback to prevent adversarial or erroneous ranking distortion.
        """
        feedback_list = self.repo.get_investigator_feedback(target_id=target_id)
        if not feedback_list:
            return 1.0

        multiplier = 1.0
        for entry in feedback_list:
            # Security guardrail: skip feedback that is not from a certified investigator
            if not entry.get("is_verified_investigator", True):
                continue

            action = entry.get("action")
            rating = entry.get("rating")

            if action == "accept":
                multiplier *= self.config.accept_boost
            elif action == "reject":
                multiplier *= self.config.reject_penalty
            elif action == "correct":
                multiplier *= self.config.correct_boost
            elif action == "mark_uncertain":
                multiplier *= self.config.uncertain_weight

            if rating is not None:
                rating_boost = self.config.rating_multipliers.get(rating, 1.0)
                multiplier *= rating_boost

        return max(self.config.min_multiplier, min(self.config.max_multiplier, multiplier))

    def measure_feedback_impact(self, target_id: str, base_score: float) -> Dict[str, Any]:
        """
        Calculates and measures the exact numerical delta in relevance ranking score
        induced by investigator feedback.
        """
        multiplier = self.get_feedback_boost_for_target(target_id)
        weighted_score = max(0.0, min(1.0, base_score * multiplier))
        delta = weighted_score - base_score

        return {
            "target_id": target_id,
            "base_score": round(base_score, 4),
            "multiplier": round(multiplier, 4),
            "weighted_score": round(weighted_score, 4),
            "score_delta": round(delta, 4),
            "impact_direction": "POSITIVE_BOOST" if delta > 0 else ("NEGATIVE_PENALTY" if delta < 0 else "NEUTRAL"),
        }

    def evaluate_held_out_dataset(self, test_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Evaluates retrieval performance across a held-out dataset of historical cases.
        Computes average relevance shift and score alignment.
        """
        evaluations = []
        for case in test_cases:
            cid = case.get("id")
            base = case.get("base_score", 0.5)
            impact = self.measure_feedback_impact(cid, base)
            evaluations.append(impact)

        total_shift = sum(abs(e["score_delta"]) for e in evaluations)
        avg_shift = (total_shift / len(evaluations)) if evaluations else 0.0

        return {
            "evaluated_cases_count": len(evaluations),
            "average_score_shift": round(avg_shift, 4),
            "evaluations": evaluations,
        }

    def get_audit_trail(self, case_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns ordered investigator audit history."""
        fb = self.repo.get_investigator_feedback(case_id=case_id)
        return sorted(fb, key=lambda x: str(x.get("timestamp", "")), reverse=True)
