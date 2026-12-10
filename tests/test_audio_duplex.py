import math
import unittest

from quantum_ai.acoustics import EnergyVAD, NLMSAEC, VoiceEvent, float_to_pcm16le
from quantum_ai.audio_duplex import AudioDuplexController, AudioDuplexError


class AudioDuplexTests(unittest.TestCase):
    def setUp(self):
        self.stopped = []
        self.controller = AudioDuplexController(
            vad=EnergyVAD(sample_rate=16000, min_rms=0.01, hangover_frames=2),
            aec=NLMSAEC(taps=16),
            stop_playback=lambda: self.stopped.append("stop"),
        )
        self.silence = float_to_pcm16le([0.0] * 160)
        self.voice = float_to_pcm16le([
            0.12 * math.sin(2 * math.pi * 440 * i / 16000) for i in range(160)
        ])

    def test_speech_barge_in_cancels_active_playback_once(self):
        self.controller.playback_started()
        result = self.controller.process_frame(self.voice, self.silence)
        self.assertEqual(result.vad.event, VoiceEvent.SPEECH_STARTED)
        self.assertTrue(result.speech_cancelled)
        self.assertEqual(self.stopped, ["stop"])
        self.assertFalse(self.controller.playback_active)
        result = self.controller.process_frame(self.voice, self.silence)
        self.assertFalse(result.speech_cancelled)
        self.assertEqual(self.stopped, ["stop"])

    def test_speech_without_playback_does_not_call_stop(self):
        result = self.controller.process_frame(self.voice, self.silence)
        self.assertEqual(result.vad.event, VoiceEvent.SPEECH_STARTED)
        self.assertFalse(result.speech_cancelled)
        self.assertEqual(self.stopped, [])

    def test_aligned_far_end_reference_is_required(self):
        with self.assertRaises(AudioDuplexError):
            self.controller.process_frame(self.voice, self.silence[:-2])

    def test_invalid_frame_fails_without_claiming_cancellation(self):
        self.controller.playback_started()
        with self.assertRaises(AudioDuplexError):
            self.controller.process_frame(b"bad", b"bad")
        self.assertTrue(self.controller.playback_active)
        self.assertEqual(self.stopped, [])

    def test_playback_callback_failure_surfaces_force_stop_requirement(self):
        def fail():
            raise RuntimeError("device failure")
        controller = AudioDuplexController(
            vad=EnergyVAD(sample_rate=16000, min_rms=0.01),
            aec=NLMSAEC(taps=16), stop_playback=fail,
        )
        controller.playback_started()
        with self.assertRaisesRegex(AudioDuplexError, "force-stop"):
            controller.process_frame(self.voice, self.silence)
        self.assertFalse(controller.playback_active)


if __name__ == "__main__":
    unittest.main()
