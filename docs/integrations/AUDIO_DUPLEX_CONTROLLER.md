# Frame-level duplex audio controller

## Purpose
`AudioDuplexController` composes the existing PCM16LE NLMS echo-cancellation
and energy-VAD primitives into a deterministic frame pipeline. It invokes a host
playback-stop callback when speech starts while Quantum-AI playback is active.

## Host integration contract
- Host captures microphone PCM16LE and supplies the matching far-end playback
  reference frame from the same audio clock.
- Frames must be aligned, mono PCM16LE, 8–100 ms, and use the configured sample rate.
- Call `playback_started()` before output begins and `playback_finished()` when
  the output device confirms completion.
- On `speech_cancelled=True`, the host must stop/flush its actual output queue.
- If the callback fails, the controller raises an error and requires the host to
  force-stop output. Do not continue speaking after this failure.
- Reset on device changes, stream discontinuity, meeting stop or consent withdrawal.

## Important limitations
This is frame-processing and callback orchestration, not a microphone or speaker
driver. It does not discover devices, synchronize clocks, perform OS-level AEC,
generate speech, or inject audio into Google Meet/Vexa. Energy VAD is not speaker
diarization and requires calibration in the target room. NLMS quality depends on
a correctly aligned far-end reference and must be validated on the actual device.
No real microphone, acoustic environment or meeting media route was tested in CI.
