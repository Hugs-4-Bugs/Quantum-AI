"""Frame-level full-duplex coordination for an external audio device adapter.

This module does not open microphones, speakers, devices or meeting media APIs.
A host media adapter supplies aligned PCM16LE microphone and far-end frames.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .acoustics import (
    AcousticError, EnergyVAD, NLMSAEC, VADResult, float_to_pcm16le,
    pcm16le_to_float,
)


class AudioDuplexError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class DuplexFrame:
    cleaned_microphone_pcm16le: bytes
    vad: VADResult
    speech_cancelled: bool


class AudioDuplexController:
    """AEC -> VAD -> TTS cancellation pipeline for fixed-size aligned frames.

    The playback adapter must mark playback active before sending TTS audio and
    provide the exact far-end PCM reference corresponding to the microphone frame.
    """

    def __init__(
        self,
        *,
        vad: EnergyVAD | None = None,
        aec: NLMSAEC | None = None,
        stop_playback: Callable[[], None],
        sample_rate: int = 16000,
    ) -> None:
        if not callable(stop_playback):
            raise ValueError("A playback cancellation callback is required.")
        if sample_rate < 8000:
            raise ValueError("sample_rate must be at least 8000 Hz.")
        self.vad = vad or EnergyVAD(sample_rate=sample_rate)
        self.aec = aec or NLMSAEC()
        self.stop_playback = stop_playback
        self.sample_rate = sample_rate
        self._playback_active = False
        self._last_frame_samples: int | None = None

    @property
    def playback_active(self) -> bool:
        return self._playback_active

    def playback_started(self) -> None:
        self._playback_active = True

    def playback_finished(self) -> None:
        self._playback_active = False

    def process_frame(self, microphone_pcm16le: bytes, far_end_pcm16le: bytes) -> DuplexFrame:
        try:
            microphone = pcm16le_to_float(microphone_pcm16le)
            far_end = pcm16le_to_float(far_end_pcm16le)
            if len(microphone) != len(far_end):
                raise AudioDuplexError("Microphone and far-end frames must be aligned and equal length.")
            duration = len(microphone) / self.sample_rate
            if not 0.005 <= duration <= 0.100:
                raise AudioDuplexError("Audio frames must be between 5ms and 100ms.")
            self._last_frame_samples = len(microphone)
            cleaned = self.aec.process(microphone, far_end)
            cleaned_pcm = float_to_pcm16le(cleaned)
            vad_result = self.vad.process(cleaned_pcm)
        except (AcousticError, TypeError, ValueError) as exc:
            raise AudioDuplexError("Invalid audio frame; playback state was not changed.") from None

        cancelled = False
        if self._playback_active and vad_result.event.value == "speech_started":
            # Clear state before invoking host code to make repeated callbacks idempotent.
            self._playback_active = False
            try:
                self.stop_playback()
            except Exception:
                raise AudioDuplexError("Playback cancellation callback failed; host must force-stop audio.") from None
            cancelled = True
        return DuplexFrame(cleaned_pcm, vad_result, cancelled)

    def reset(self) -> None:
        self.vad.reset()
        self._playback_active = False
        self._last_frame_samples = None
