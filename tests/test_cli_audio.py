import contextlib
import io
import sys
import unittest
from unittest.mock import patch
from quantum_ai.cli import main

class AudioCliTests(unittest.TestCase):
    def test_audio_devices_command_lists_devices_without_opening_stream(self):
        output=io.StringIO()
        devices=[{"index":0,"name":"Built-in Microphone","max_input_channels":1,
                  "max_output_channels":0,"default_samplerate":48000}]
        with patch.object(sys,"argv",["quantum-ai","audio","devices"]), \
             patch("quantum_ai.macos_audio.MacOSAudioHost._module", return_value=object()), \
             patch("quantum_ai.macos_audio.MacOSAudioHost.inspect_devices",return_value=[{**devices[0],"input_capable":True,"output_capable":False,"host_api":"Core Audio"}]) as listing, \
             contextlib.redirect_stdout(output):
            result=main()
        self.assertEqual(result,0)
        self.assertIn("Built-in Microphone",output.getvalue())
        listing.assert_called_once_with()

if __name__=="__main__": unittest.main()
