import contextlib, io, sys, unittest
from unittest.mock import patch
from quantum_ai.cli import main


class AudioRouteCliTests(unittest.TestCase):
    def test_loopback_test_command_validates_devices_and_reports_local_only(self):
        output = io.StringIO()
        devices = [
            {"index": 4, "name": "BlackHole 2ch", "input_capable": True,
             "output_capable": True, "max_input_channels": 2, "max_output_channels": 2,
             "default_samplerate": 48000.0, "host_api": "Core Audio"},
        ]
        fake_sd = type("FakeSoundDevice", (), {
            "query_hostapis": staticmethod(lambda: [{"name": "Core Audio"}]),
            "query_devices": staticmethod(lambda: [{
                "name": "BlackHole 2ch", "hostapi": 0,
                "max_input_channels": 2, "max_output_channels": 2,
                "default_samplerate": 48000.0,
            }]),
            "RawInputStream": None,
            "RawOutputStream": None,
        })()
        class FakeStream:
            def __init__(self, *args, **kwargs): self.device = kwargs.get("device")
            def __enter__(self): return self
            def __exit__(self, *_args): return False
            def write(self, _chunk): pass
            def read(self, frames): return (bytes(frames * 2), False)
        fake_sd.RawInputStream = lambda **kwargs: FakeStream(**kwargs)
        fake_sd.RawOutputStream = lambda **kwargs: FakeStream(**kwargs)
        with patch.object(sys, "argv", ["quantum-ai", "audio", "loopback-test",
                                        "--output-device", "4", "--input-device", "4",
                                        "--seconds", "0.5"]), \
             patch("quantum_ai.macos_audio.MacOSAudioHost.inspect_devices", return_value=devices), \
             patch.dict("sys.modules", {"sounddevice": fake_sd}), \
             contextlib.redirect_stdout(output):
            result = main()
        self.assertEqual(result, 2)  # all-zero fake input is rejected, not misreported as signal
        self.assertIn("FAIL: no usable signal", output.getvalue())
        self.assertIn("does not prove Google Meet", output.getvalue())

    def test_route_check_requires_same_duplex_virtual_device(self):
        output = io.StringIO()
        devices = [
            {"index": 4, "name": "BlackHole 2ch", "max_input_channels": 2,
             "max_output_channels": 2, "default_samplerate": 48000},
        ]
        with patch.object(sys, "argv", ["quantum-ai", "audio", "route-check",
                                        "--output-device", "4", "--meet-input-device", "4"]), \
             patch("quantum_ai.macos_audio.MacOSAudioHost.validate_route_devices", return_value={"device_name":"BlackHole 2ch","output_device":4,"meet_input_device":4,"relationship":"single duplex device","host_api":"Core Audio","rate":48000.0,"enumeration_only":True}), \
             contextlib.redirect_stdout(output):
            result = main()
        self.assertEqual(result, 0)
        self.assertIn("enumeration-only configuration check", output.getvalue())


if __name__ == "__main__":
    unittest.main()
