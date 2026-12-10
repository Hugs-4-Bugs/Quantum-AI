"""Offline macOS text-to-speech using the built-in 'say' command."""
from __future__ import annotations

import os
import subprocess
import tempfile
import wave
from pathlib import Path

from .macos_audio import MacOSAudioError, MacOSAudioHost


class MacOSTTSError(RuntimeError):
    """Local speech synthesis failed."""


class MacOSSpeech:
    """Synthesize locally with macOS Speech and optionally play to a chosen device.

    No network service, API key, model download, or external billing is used.
    """

    def __init__(self, *, voice: str | None = None, sample_rate: int = 16000):
        if sample_rate not in (16000, 22050, 24000, 44100, 48000):
            raise MacOSTTSError("Unsupported speech sample rate.")
        self.voice = voice
        self.sample_rate = sample_rate

    def synthesize(self, text: str) -> bytes:
        if not isinstance(text, str) or not text.strip() or len(text) > 12000:
            raise MacOSTTSError("Speech text must contain 1-12000 characters.")
        if "\x00" in text:
            raise MacOSTTSError("Speech text contains an invalid null character.")
        if os.uname().sysname != "Darwin":
            raise MacOSTTSError("Built-in 'say' synthesis is available only on macOS.")

        with tempfile.TemporaryDirectory(prefix="quantum-ai-tts-") as directory:
            aiff = Path(directory) / "speech.aiff"
            wav = Path(directory) / "speech.wav"
            command = ["say", "-o", str(aiff), "--data-format", f"LEI16@{self.sample_rate}"]
            if self.voice:
                if len(self.voice) > 100 or any(ch in self.voice for ch in "\r\n\x00"):
                    raise MacOSTTSError("Invalid macOS speech voice name.")
                command.extend(["-v", self.voice])
            command.append(text)
            try:
                subprocess.run(command, check=True, capture_output=True, timeout=90)
                subprocess.run(
                    ["afconvert", "-f", "WAVE", "-d", f"LEI16@{self.sample_rate}", str(aiff), str(wav)],
                    check=True,
                    capture_output=True,
                    timeout=30,
                )
                with wave.open(str(wav), "rb") as source:
                    if source.getsampwidth() != 2 or source.getnchannels() != 1:
                        raise MacOSTTSError("macOS TTS returned an unexpected PCM format.")
                    if source.getframerate() != self.sample_rate:
                        raise MacOSTTSError("macOS TTS returned an unexpected sample rate.")
                    frames = source.readframes(source.getnframes())
                    if not frames:
                        raise MacOSTTSError("macOS TTS returned empty audio.")
                    return frames
            except subprocess.TimeoutExpired:
                raise MacOSTTSError("macOS speech synthesis timed out.") from None
            except subprocess.CalledProcessError as exc:
                # Never surface command arguments or user text in an error.
                raise MacOSTTSError(
                    f"macOS speech synthesis failed (exit {exc.returncode})."
                ) from None
            except (OSError, wave.Error):
                raise MacOSTTSError("Could not decode the local speech audio.") from None

    def speak(self, text: str, *, device: int | None = None, host: MacOSAudioHost | None = None) -> None:
        pcm = self.synthesize(text)
        try:
            (host or MacOSAudioHost()).play_pcm16le(
                pcm, device=device, sample_rate=self.sample_rate, channels=1
            )
        except MacOSAudioError as exc:
            raise MacOSTTSError(str(exc)) from None
