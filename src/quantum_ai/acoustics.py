"""Dependency-free acoustic primitives for PCM16 media adapters.

These algorithms are building blocks, not a certified production audio stack.
They do not capture/play audio, isolate speakers, or replace device/platform AEC.
"""
from __future__ import annotations
import math
import struct
from dataclasses import dataclass
from enum import StrEnum
from typing import Sequence

class AcousticError(ValueError):
    pass

class VoiceEvent(StrEnum):
    SILENCE = "silence"
    SPEECH_STARTED = "speech_started"
    SPEECH_CONTINUES = "speech_continues"
    SPEECH_ENDED = "speech_ended"

@dataclass(frozen=True, slots=True)
class VADResult:
    event: VoiceEvent
    rms: float
    threshold: float
    speech_active: bool

def pcm16le_to_float(pcm: bytes) -> tuple[float, ...]:
    if not isinstance(pcm, bytes) or len(pcm) == 0 or len(pcm) % 2:
        raise AcousticError("PCM16LE input must be non-empty bytes with an even length.")
    return tuple(value / 32768.0 for (value,) in struct.iter_unpack("<h", pcm))

def float_to_pcm16le(samples: Sequence[float]) -> bytes:
    if not samples:
        raise AcousticError("At least one audio sample is required.")
    output = bytearray()
    for sample in samples:
        value = float(sample)
        if not math.isfinite(value):
            raise AcousticError("Audio samples must be finite.")
        output.extend(struct.pack("<h", max(-32768, min(32767, round(value * 32768)))))
    return bytes(output)

class EnergyVAD:
    """Adaptive RMS VAD with hysteresis; calibrate against actual microphone noise."""
    def __init__(self, *, sample_rate: int = 16000, min_rms: float = 0.012,
                 noise_multiplier: float = 3.0, noise_alpha: float = 0.08,
                 hangover_frames: int = 8):
        if sample_rate < 8000 or not 0 < min_rms < 1:
            raise AcousticError("Invalid sample rate or minimum RMS.")
        if noise_multiplier <= 1 or not 0 < noise_alpha <= 1 or hangover_frames < 0:
            raise AcousticError("Invalid VAD adaptation parameters.")
        self.sample_rate, self.min_rms = sample_rate, min_rms
        self.noise_multiplier, self.noise_alpha = noise_multiplier, noise_alpha
        self.hangover_frames = hangover_frames
        self.noise_floor = min_rms / noise_multiplier
        self._active, self._hangover = False, 0

    def process(self, pcm_frame: bytes) -> VADResult:
        samples = pcm16le_to_float(pcm_frame)
        duration = len(samples) / self.sample_rate
        if not 0.005 <= duration <= 0.100:
            raise AcousticError("VAD frame must be between 5ms and 100ms.")
        rms = math.sqrt(sum(x*x for x in samples) / len(samples))
        threshold = max(self.min_rms, self.noise_floor * self.noise_multiplier)
        voiced = rms >= threshold
        if voiced:
            self._hangover = self.hangover_frames
            event = VoiceEvent.SPEECH_CONTINUES if self._active else VoiceEvent.SPEECH_STARTED
            self._active = True
        elif self._active and self._hangover > 0:
            self._hangover -= 1
            event = VoiceEvent.SPEECH_CONTINUES
        elif self._active:
            self._active = False
            event = VoiceEvent.SPEECH_ENDED
        else:
            event = VoiceEvent.SILENCE
        if not voiced and not self._active:
            self.noise_floor = ((1-self.noise_alpha)*self.noise_floor + self.noise_alpha*rms)
        return VADResult(event, rms, threshold, self._active)

    def reset(self):
        self._active, self._hangover = False, 0

class NLMSAEC:
    """NLMS echo canceller; requires aligned mic and exact far-end playback reference."""
    def __init__(self, *, taps: int = 128, step_size: float = 0.25, epsilon: float = 1e-8):
        if not 8 <= taps <= 2048 or not 0 < step_size <= 1 or epsilon <= 0:
            raise AcousticError("Invalid NLMS filter configuration.")
        self.taps, self.step_size, self.epsilon = taps, step_size, epsilon
        self._weights, self._history = [0.0]*taps, [0.0]*taps

    def process(self, microphone: Sequence[float], far_end: Sequence[float]) -> tuple[float, ...]:
        if len(microphone) != len(far_end) or not microphone:
            raise AcousticError("Microphone and far-end frames must have equal non-zero length.")
        residuals = []
        for mic, far in zip(microphone, far_end):
            mic, far = float(mic), float(far)
            if not math.isfinite(mic) or not math.isfinite(far):
                raise AcousticError("Audio samples must be finite.")
            self._history.pop()
            self._history.insert(0, far)
            estimate = sum(w*x for w, x in zip(self._weights, self._history))
            error = mic - estimate
            norm = self.epsilon + sum(x*x for x in self._history)
            if abs(estimate) < 0.01 or abs(error) <= abs(estimate)*2.5:
                gain = self.step_size * error / norm
                for i, sample in enumerate(self._history):
                    self._weights[i] += gain * sample
            residuals.append(error)
        return tuple(residuals)
