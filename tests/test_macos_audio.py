import unittest
from unittest.mock import patch
from quantum_ai.macos_audio import MacOSAudioError,MacOSAudioHost,MacOSSayTTS
from quantum_ai.acoustics import EnergyVAD,NLMSAEC
from quantum_ai.audio_duplex import AudioDuplexController

class AudioHostTests(unittest.TestCase):
 def setUp(self):
  self.controller=AudioDuplexController(vad=EnergyVAD(sample_rate=16000),aec=NLMSAEC(taps=16),stop_playback=lambda:None)
 def test_invalid_frame_configuration(self):
  with self.assertRaises(ValueError): MacOSAudioHost(self.controller,frame_ms=15)
 def test_enqueue_requires_running_host_and_aligned_pcm(self):
  host=MacOSAudioHost(self.controller)
  with self.assertRaises(MacOSAudioError): host.enqueue_pcm16le(b"\\x00\\x00")
  host._stream=object()
  with self.assertRaises(MacOSAudioError): host.enqueue_pcm16le(b"\\x00")
 def test_callback_routes_pcm_through_controller(self):
  host=MacOSAudioHost(self.controller); frame=bytes(host.frame_bytes); output=bytearray(host.frame_bytes)
  host._callback(frame,output,host.samples_per_frame,None,None)
  self.assertEqual(bytes(output),frame)
  self.assertEqual(len(host.read_clean_microphone_frame(timeout=.01)),host.samples_per_frame)
  self.assertTrue(all(sample==0.0 for sample in host.read_clean_microphone_frame(timeout=.01)))
 def test_tts_rejects_invalid_text(self):
  tts=MacOSSayTTS()
  with self.assertRaises(MacOSAudioError): tts.synthesize("")
  with self.assertRaises(MacOSAudioError): tts.synthesize("x"*4001)
if __name__=="__main__": unittest.main()
