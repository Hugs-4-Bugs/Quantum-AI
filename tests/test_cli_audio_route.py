import contextlib, io, sys, unittest
from unittest.mock import patch
from quantum_ai.cli import main


class AudioRouteCliTests(unittest.TestCase):
    def test_route_check_requires_same_duplex_virtual_device(self):
        output = io.StringIO()
        devices = [
            {"index": 4, "name": "BlackHole 2ch", "max_input_channels": 2,
             "max_output_channels": 2, "default_samplerate": 48000},
        ]
        with patch.object(sys, "argv", ["quantum-ai", "audio", "route-check",
                                        "--output-device", "4", "--meet-input-device", "4"]), \
             patch("quantum_ai.macos_audio.MacOSAudioHost.list_devices", return_value=devices), \
             contextlib.redirect_stdout(output):
            result = main()
        self.assertEqual(result, 0)
        self.assertIn("configuration check only", output.getvalue())


if __name__ == "__main__":
    unittest.main()
