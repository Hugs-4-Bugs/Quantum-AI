"""Transcript turn decisions. This module performs no audio capture or speech I/O."""
from __future__ import annotations
from dataclasses import dataclass
from enum import StrEnum


class SpeakerRole(StrEnum):
    FOUNDER = "founder"
    PARTICIPANT = "participant"
    AI = "ai"
    UNKNOWN = "unknown"


class TurnAction(StrEnum):
    IGNORE_PARTIAL = "ignore_partial"
    COLLECT = "collect"
    INTERRUPT_AI = "interrupt_ai"
    REQUEST_FOUNDER = "request_founder"
    DROP_DUPLICATE = "drop_duplicate"


@dataclass(frozen=True, slots=True)
class TranscriptSegment:
    segment_id: str
    speaker_role: SpeakerRole
    text: str
    final: bool = True


@dataclass(frozen=True, slots=True)
class TurnDecision:
    action: TurnAction
    reason: str


class TurnManager:
    """Deduplicates transcript segments and prioritizes founder/participant barge-in."""
    def __init__(self) -> None:
        self._seen: set[str] = set()
        self._ai_speaking = False

    def set_ai_speaking(self, speaking: bool) -> None:
        self._ai_speaking = speaking

    def consume(self, segment: TranscriptSegment) -> TurnDecision:
        if segment.segment_id in self._seen:
            return TurnDecision(TurnAction.DROP_DUPLICATE, "segment already processed")
        self._seen.add(segment.segment_id)
        if not segment.final:
            return TurnDecision(TurnAction.IGNORE_PARTIAL, "wait for final transcript segment")
        if segment.speaker_role is SpeakerRole.FOUNDER:
            self._ai_speaking = False
            return TurnDecision(TurnAction.REQUEST_FOUNDER, "founder speech takes priority")
        if segment.speaker_role is SpeakerRole.PARTICIPANT and self._ai_speaking:
            self._ai_speaking = False
            return TurnDecision(TurnAction.INTERRUPT_AI, "participant barge-in signals speech cancellation")
        return TurnDecision(TurnAction.COLLECT, "transcript segment retained for approved processing")
