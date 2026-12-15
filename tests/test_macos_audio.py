import unittest
from unittest.mock import patch
from quantum_ai.macos_audio import MacOSAudioError,MacOSAudioHost,MacOSSayTTS,play_pcm16le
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
  self.assertEqual(host.enqueue_pcm16le(b"\\x00\\x00"),1)
  with self.assertRaises(MacOSAudioError): host.enqueue_pcm16le(b"x")
 def test_callback_routes_pcm_through_controller(self):
  host=MacOSAudioHost(self.controller); frame=bytes(host.frame_bytes); output=bytearray(host.frame_bytes)
  host._callback(frame,output,host.samples_per_frame,None,None)
  self.assertEqual(bytes(output),frame)
  cleaned=host.read_clean_microphone_frame(timeout=.01)
  self.assertEqual(len(cleaned),host.frame_bytes)
  self.assertEqual(cleaned,frame)

 def test_long_speech_streams_through_bounded_queue(self):
  class FakeStream:
   def stop(self): pass
   def close(self): pass
  host=MacOSAudioHost(self.controller,queue_frames=10); host._stream=FakeStream()
  pcm=bytes(host.frame_bytes*50)
  count=host.enqueue_pcm16le(pcm)
  self.assertEqual(count,50)
  self.assertIsNotNone(host._producer_thread)
  self.assertLessEqual(host._playback.maxsize,10)
  host.stop()
  self.assertFalse(self.controller.playback_active)

 def test_capture_queue_overrun_fails_closed(self):
  host=MacOSAudioHost(self.controller,queue_frames=10)
  host._cleaned=__import__("queue").Queue(maxsize=1)
  frame=bytes(host.frame_bytes); output=bytearray(host.frame_bytes)
  host._callback(frame,output,host.samples_per_frame,None,None)
  host._callback(frame,output,host.samples_per_frame,None,None)
  self.assertIn("capture integrity lost",host.fault)
  self.assertEqual(bytes(output),bytes(host.frame_bytes))

 def test_faulted_callback_stays_silent_without_more_dsp(self):
  host=MacOSAudioHost(self.controller); frame=bytes(host.frame_bytes); output=bytearray(host.frame_bytes)
  host._callback(frame,output,host.samples_per_frame,None,"input overflow")
  with patch.object(self.controller,"process_frame",side_effect=AssertionError("DSP must remain disabled")):
   output[:]=bytes([1])*host.frame_bytes
   host._callback(frame,output,host.samples_per_frame,None,None)
  self.assertEqual(bytes(output),bytes(host.frame_bytes))

 def test_unexpected_callback_frame_fails_closed(self):
  host=MacOSAudioHost(self.controller); output=bytearray(host.frame_bytes)
  host._callback(bytes(host.frame_bytes),output,host.samples_per_frame+1,None,None)
  self.assertIn("Unexpected audio frame size",host.fault)
  self.assertEqual(bytes(output),bytes(host.frame_bytes))
  with patch.object(self.controller,"process_frame",side_effect=AssertionError("DSP must remain disabled")):
   host._callback(bytes(host.frame_bytes),output,host.samples_per_frame,None,None)

 def test_stopped_host_cannot_be_restarted(self):
  host=MacOSAudioHost(self.controller)
  host.stop()
  with patch.object(host,"_module",side_effect=AssertionError("device must not reopen")):
   with self.assertRaises(MacOSAudioError):
    host.start()

 def test_callback_after_stop_is_silent_and_skips_dsp(self):
  host=MacOSAudioHost(self.controller)
  host.stop()
  frame=bytes(host.frame_bytes)
  output=bytearray([1]*host.frame_bytes)
  with patch.object(self.controller,"process_frame",side_effect=AssertionError("DSP must not run")):
   host._callback(frame,output,host.samples_per_frame,None,None)
  self.assertEqual(bytes(output),bytes(host.frame_bytes))
  self.assertEqual(host._cleaned.qsize(),0)

 def test_tts_rejects_invalid_text(self):
  tts=MacOSSayTTS()
  with self.assertRaises(MacOSAudioError): tts.synthesize("")
  with self.assertRaises(MacOSAudioError): tts.synthesize("x"*4001)


 def test_enqueue_speech_requires_running_host(self):
  host=MacOSAudioHost(self.controller)
  with self.assertRaises(MacOSAudioError): host.enqueue_speech("Hello")

 def test_enqueue_speech_synthesizes_and_queues_after_start(self):
  class FakeTTS:
   sample_rate=16000
   def synthesize(self,text): return bytes(320)
  host=MacOSAudioHost(self.controller); host._stream=object()
  count=host.enqueue_speech("Hello",tts=FakeTTS())
  self.assertEqual(count,1)
  host._producer_thread.join(timeout=1)
  self.assertEqual(host._playback.qsize(),1)

 def test_playback_state_finishes_after_last_queued_frame(self):
  host=MacOSAudioHost(self.controller); host._stream=object()
  host.enqueue_pcm16le(bytes(host.frame_bytes))
  host._producer_thread.join(timeout=1)
  output=bytearray(host.frame_bytes)
  host._callback(bytes(host.frame_bytes),output,host.samples_per_frame,None,None)
  self.assertFalse(self.controller.playback_active)
 def test_device_status_fault_silences_output(self):
  host=MacOSAudioHost(self.controller); self.controller.playback_started()
  output=bytearray([1]*host.frame_bytes)
  host._callback(bytes(host.frame_bytes),output,host.samples_per_frame,None,"input overflow")
  self.assertEqual(bytes(output),bytes(host.frame_bytes))
  self.assertFalse(self.controller.playback_active)
  self.assertIn("underflow/overflow",host.fault)

if __name__=="__main__": unittest.main()


class OutputOnlyPlaybackTests(unittest.TestCase):
    def test_rejects_malformed_pcm_before_opening_device(self):
        with self.assertRaises(MacOSAudioError):
            play_pcm16le(bytes([0]))

    def test_rejects_empty_pcm_before_opening_device(self):
        with self.assertRaises(MacOSAudioError):
            play_pcm16le(bytes())





class DeviceCapabilityDiagnosticsTests(unittest.TestCase):
    def test_inspect_devices_reports_capabilities_and_host_api(self):
        fake_sd = type("FakeSoundDevice", (), {
            "query_hostapis": staticmethod(lambda: [{"name": "Core Audio"}]),
            "query_devices": staticmethod(lambda: [
                {"name": "BlackHole 2ch", "hostapi": 0, "max_input_channels": 2,
                 "max_output_channels": 2, "default_samplerate": 48000},
                {"name": "Built-in Mic", "hostapi": 0, "max_input_channels": 1,
                 "max_output_channels": 0, "default_samplerate": 44100},
            ]),
        })()
        with patch.object(MacOSAudioHost, "_module", return_value=fake_sd):
            devices = MacOSAudioHost.inspect_devices()
        self.assertTrue(devices[0]["input_capable"])
        self.assertTrue(devices[0]["output_capable"])
        self.assertEqual(devices[0]["host_api"], "Core Audio")
        self.assertFalse(devices[1]["output_capable"])

    def test_validate_route_accepts_duplex_virtual_device_without_opening(self):
        devices = [{"index": 4, "name": "BlackHole 2ch", "output_capable": True,
                    "input_capable": True, "host_api": "Core Audio", "default_samplerate": 48000.0}]
        route = MacOSAudioHost.validate_route_devices(
            output_device=4, meet_input_device=4, devices=devices,
        )
        self.assertEqual(route["relationship"], "single duplex device")
        self.assertTrue(route["enumeration_only"])

    def test_validate_route_rejects_output_only_device_as_meet_input(self):
        devices = [{"index": 1, "name": "Monitor", "output_capable": True,
                    "input_capable": False, "host_api": "Core Audio", "default_samplerate": 48000.0}]
        with self.assertRaises(MacOSAudioError):
            MacOSAudioHost.validate_route_devices(output_device=1, meet_input_device=1, devices=devices)

    def test_validate_route_rejects_differently_named_devices(self):
        devices = [
            {"index": 1, "name": "Speakers", "output_capable": True, "input_capable": True,
             "host_api": "Core Audio", "default_samplerate": 48000.0},
            {"index": 2, "name": "Microphone", "output_capable": True, "input_capable": True,
             "host_api": "Core Audio", "default_samplerate": 48000.0},
        ]
        with self.assertRaises(MacOSAudioError):
            MacOSAudioHost.validate_route_devices(output_device=1, meet_input_device=2, devices=devices)

