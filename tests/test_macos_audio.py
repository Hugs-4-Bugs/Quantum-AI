import unittest
from unittest.mock import patch

from quantum_ai.macos_audio import MacOSAudioError, MacOSAudioHost, MacOSSayTTS, play_pcm16le


class MacOSAudioTests(unittest.TestCase):
    def test_device_listing_uses_existing_duplex_host_backend(self):
        class FakeSD:
            @staticmethod
            def query_devices():
                return [{"name": "Built-in Mic", "max_input_channels": 1,
                         "max_output_channels": 0, "default_samplerate": 48000}]
        with patch.object(MacOSAudioHost, "_module", return_value=FakeSD):
            self.assertEqual(MacOSAudioHost.list_devices(), [{
                "index": 0, "name": "Built-in Mic", "max_input_channels": 1,
                "max_output_channels": 0, "default_samplerate": 48000,
            }])

    def test_invalid_pcm_rejected_before_device_open(self):
        with self.assertRaises(MacOSAudioError):
            play_pcm16le(b"\x00", sample_rate=16000)

    def test_empty_playback_rejected(self):
        with self.assertRaises(MacOSAudioError):
            play_pcm16le(b"")

    def test_tts_rejects_empty_text(self):
        with self.assertRaises(MacOSAudioError):
            MacOSSayTTS().synthesize(" ")


if __name__ == "__main__":
    unittest.main()
