import unittest
from unittest.mock import patch

from quantum_ai.macos_tts import MacOSSpeech, MacOSTTSError


class MacOSSpeechTests(unittest.TestCase):
    def test_rejects_empty_or_oversized_text(self):
        speech = MacOSSpeech()
        with self.assertRaises(MacOSTTSError):
            speech.synthesize(" ")
        with self.assertRaises(MacOSTTSError):
            speech.synthesize("x" * 12001)

    def test_rejects_non_macos_without_running_commands(self):
        speech = MacOSSpeech()
        with patch("quantum_ai.macos_tts.os.uname") as uname:
            uname.return_value.sysname = "Linux"
            with patch("quantum_ai.macos_tts.subprocess.run") as run:
                with self.assertRaises(MacOSTTSError):
                    speech.synthesize("Hello")
                run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
