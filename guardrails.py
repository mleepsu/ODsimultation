"""Guardrail policy to decide intervention level and transparency reason."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class InterventionDecision:
    level: str
    reason: str


L1_THRESHOLD = 35
L2_THRESHOLD = 60
L3_THRESHOLD = 85  # Optional cooldown threshold.


def decide_intervention(scores: dict[str, float]) -> InterventionDecision:
    """Map risk scores to intervention level L0..L3."""
    dependence = scores.get("dependence", 0.0)
    offloading = scores.get("offloading", 0.0)
    debt = scores.get("debt", 0.0)

    high = max(dependence, offloading, debt)
    if high >= L3_THRESHOLD:
        return InterventionDecision(
            level="L3",
            reason="같은 유형의 답만 요청이 반복되어, 잠시 자기 풀이를 먼저 쓰는 단계가 필요해요.",
        )
    if high >= L2_THRESHOLD:
        return InterventionDecision(
            level="L2",
            reason="정답 의존 신호가 높아져서, 단계별 스캐폴딩으로 사고 과정을 함께 만들게요.",
        )
    if high >= L1_THRESHOLD:
        return InterventionDecision(
            level="L1",
            reason="먼저 스스로 생각을 끌어내기 위해 힌트 중심으로 도와줄게요.",
        )
    return InterventionDecision(
        level="L0",
        reason="현재는 자기 사고 신호가 유지되어 일반 도움 모드로 진행해요.",
    )
