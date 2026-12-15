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
        fake_host = type("FakeAudioHost", (), {
            "validate_route_devices": staticmethod(lambda **_kwargs: {
                "device_name": "BlackHole 2ch", "output_device": 4, "meet_input_device": 4,
                "relationship": "single duplex device", "host_api": "Core Audio",
                "rate": 48000.0, "enumeration_only": True,
            }),
        })
        with patch.object(sys, "argv", ["quantum-ai", "audio", "route-check",
                                        "--output-device", "4", "--meet-input-device", "4"]), \
             patch("quantum_ai.macos_audio.MacOSAudioHost", fake_host), \
             contextlib.redirect_stdout(output):
            result = main()
        self.assertEqual(result, 0)
        self.assertIn("enumeration-only configuration check", output.getvalue())


if __name__ == "__main__":
    unittest.main()
