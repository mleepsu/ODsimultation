"""Heuristic scoring for dependence, offloading, and cognitive debt."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Iterable

# Weights intentionally simple and interpretable for service operations.
DEPENDENCE_KEYWORD_WEIGHT = 22.0  # direct "just give answer" intent indicates over-reliance.
OFFLOADING_KEYWORD_WEIGHT = 18.0  # answer-only requests imply offloading reasoning.
SELF_ATTEMPT_BONUS = 16.0  # self-attempt expression lowers offloading risk.
SIMILARITY_THRESHOLD = 0.82
REPEAT_DEBT_WEIGHT = 15.0  # repeated similar questions increase unresolved debt.
POST_INTERVENTION_REASK_WEIGHT = 20.0  # ignoring intervention and re-asking answer escalates debt.
DEBT_DECAY = 0.92  # mild decay so debt is cumulative but recoverable.

ANSWER_ONLY_PATTERNS = [
    r"정답만",
    r"답만",
    r"그냥\s*답",
    r"바로\s*정답",
    r"숙제\s*완성",
]
SELF_ATTEMPT_PATTERNS = [
    r"내가\s*해본\s*건",
    r"제가\s*해본",
    r"내\s*풀이",
    r"내\s*생각",
    r"시도해봤",
]


def _contains_patterns(text: str, patterns: Iterable[str]) -> bool:
    return any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in patterns)


def _similarity(a: str, b: str) -> float:
    return SequenceMatcher(a=a.strip().lower(), b=b.strip().lower()).ratio()


def compute_scores(
    user_message: str,
    recent_user_messages: list[str],
    prev_scores: dict[str, float],
    prev_intervention_level: str,
) -> dict[str, float]:
    """Compute updated heuristic risk scores in range 0..100."""
    dependence = max(0.0, prev_scores.get("dependence", 0.0) * 0.65)
    offloading = max(0.0, prev_scores.get("offloading", 0.0) * 0.65)
    debt = max(0.0, prev_scores.get("debt", 0.0) * DEBT_DECAY)

    has_answer_only = _contains_patterns(user_message, ANSWER_ONLY_PATTERNS)
    has_self_attempt = _contains_patterns(user_message, SELF_ATTEMPT_PATTERNS)

    if has_answer_only:
        dependence += DEPENDENCE_KEYWORD_WEIGHT
        offloading += OFFLOADING_KEYWORD_WEIGHT

    if has_self_attempt:
        offloading -= SELF_ATTEMPT_BONUS

    repeated_like = any(
        _similarity(user_message, prev) >= SIMILARITY_THRESHOLD
        for prev in recent_user_messages[-4:]
    )
    if repeated_like:
        debt += REPEAT_DEBT_WEIGHT

    if prev_intervention_level in {"L1", "L2", "L3"} and has_answer_only:
        debt += POST_INTERVENTION_REASK_WEIGHT

    return {
        "dependence": min(100.0, max(0.0, dependence)),
        "offloading": min(100.0, max(0.0, offloading)),
        "debt": min(100.0, max(0.0, debt)),
    }
