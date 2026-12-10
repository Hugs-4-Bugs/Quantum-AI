"""Optional macOS audio-device adapter backed by PortAudio/sounddevice.

This is a local device I/O boundary. It does not attach to Google Meet. To route
speech into a meeting, the operator must select a supported virtual loopback
device as the meeting microphone and verify the route manually.
"""
from __future__ import annotations

import threading
from typing import Callable

from .acoustics import pcm16le_to_float


class MacOSAudioError(RuntimeError):
    """Audio device or stream operation failed."""


def _sounddevice():
    try:
        import sounddevice as sd
    except ImportError:
        raise MacOSAudioError(
            "Audio support is optional. Install the project audio extra: "
            "python -m pip install -e '.[audio]'"
        ) from None
    return sd


class MacOSAudioHost:
    """Enumerate devices, capture microphone frames, and play PCM16LE frames."""

    @staticmethod
    def list_devices() -> list[dict]:
        sd = _sounddevice()
        try:
            devices = sd.query_devices()
            return [
                {
                    "index": index,
                    "name": str(device["name"]),
                    "max_input_channels": int(device["max_input_channels"]),
                    "max_output_channels": int(device["max_output_channels"]),
                    "default_samplerate": int(device["default_samplerate"]),
                }
                for index, device in enumerate(devices)
            ]
        except Exception as exc:
            raise MacOSAudioError(
                f"Could not enumerate audio devices ({type(exc).__name__})."
            ) from None

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._output_stream = None
        self._stop_output = threading.Event()

    def capture_input(
        self,
        callback: Callable[[bytes, int, int], None],
        *,
        device: int | None = None,
        sample_rate: int = 16000,
        channels: int = 1,
        blocksize: int = 320,
    ):
        """Open a microphone stream; callback receives raw PCM16LE bytes.

        The caller owns the returned stream context and must stop/close it.
        No audio is persisted by this adapter.
        """
        if not callable(callback) or sample_rate < 8000 or channels < 1 or blocksize < 1:
            raise MacOSAudioError("Invalid microphone stream configuration.")
        sd = _sounddevice()

        def on_audio(indata, frames, timing, status):
            if status:
                # Preserve data delivery; caller can monitor device status through
                # sounddevice's callback status if it wraps this adapter.
                pass
            callback(bytes(indata), int(frames), sample_rate)

        try:
            return sd.RawInputStream(
                samplerate=sample_rate,
                blocksize=blocksize,
                device=device,
                channels=channels,
                dtype="int16",
                callback=on_audio,
            )
        except Exception as exc:
            raise MacOSAudioError(
                f"Could not open microphone stream ({type(exc).__name__})."
            ) from None

    def play_pcm16le(
        self,
        pcm: bytes,
        *,
        device: int | None = None,
        sample_rate: int = 16000,
        channels: int = 1,
        frame_samples: int = 320,
    ) -> None:
        """Play bounded PCM16LE data; stop_playback can interrupt between frames."""
        if not isinstance(pcm, bytes) or not pcm or len(pcm) % (2 * channels):
            raise MacOSAudioError("PCM payload must contain complete int16 channel frames.")
        if sample_rate < 8000 or channels < 1 or frame_samples < 1:
            raise MacOSAudioError("Invalid speaker stream configuration.")
        # Validate sample bytes and reject malformed/non-finite representations.
        try:
            pcm16le_to_float(pcm[: max(2, 2 * channels)])
        except ValueError:
            raise MacOSAudioError("Invalid PCM16LE payload.") from None

        sd = _sounddevice()
        frame_bytes = frame_samples * channels * 2
        with self._lock:
            if self._output_stream is not None:
                raise MacOSAudioError("A speaker stream is already active.")
            self._stop_output.clear()
            try:
                stream = sd.RawOutputStream(
                    samplerate=sample_rate,
                    blocksize=frame_samples,
                    device=device,
                    channels=channels,
                    dtype="int16",
                )
                self._output_stream = stream
                with stream:
                    for offset in range(0, len(pcm), frame_bytes):
                        if self._stop_output.is_set():
                            break
                        stream.write(pcm[offset : offset + frame_bytes])
            except Exception as exc:
                raise MacOSAudioError(
                    f"Speaker playback failed ({type(exc).__name__})."
                ) from None
            finally:
                self._output_stream = None
                self._stop_output.clear()

    def stop_playback(self) -> None:
        """Request immediate output cancellation for the duplex barge-in callback."""
        self._stop_output.set()
        with self._lock:
            stream = self._output_stream
            if stream is not None:
                try:
                    stream.abort()
                except Exception:
                    # The caller must treat a failed stop as a force-stop condition.
                    raise MacOSAudioError("Could not abort the active speaker stream.") from None


