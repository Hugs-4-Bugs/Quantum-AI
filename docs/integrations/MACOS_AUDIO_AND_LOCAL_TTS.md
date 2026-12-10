# macOS audio host and local TTS

Status: code implemented; optional dependency and real device/meeting routing unverified. Run quantum-ai audio devices after installing the optional audio extra to inspect device indexes.

- Optional sounddevice/PortAudio mono PCM16LE duplex host with explicit input/output selection.
- Existing AEC → VAD → playback-cancel controller processes synchronized frames.
- Offline speech synthesis uses macOS say and afconvert; no cloud API.
- No device opens until explicit start(). Install with python -m pip install -e '.[audio]'.
- Enumerate devices, select physical microphone and intended output, and manually configure a virtual audio device if Meet injection is required.
- Select the matching virtual device as the Google Meet microphone and configure monitoring separately.
- Quantum-AI does not install virtual drivers, alter macOS audio settings, or operate Meet UI.
- TTS bytes can be queued with enqueue_pcm16le after start; content must pass existing policy gates.
- Device permission, stream stability, echo, latency, interruption, device loss and actual Meet audibility require a consenting local test.
- Queue overflow and DSP errors fail explicitly; DSP errors silence output. This is not proof of production AEC or live diarization.
