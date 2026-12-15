"""Optional macOS duplex audio host and offline speech synthesis."""
from __future__ import annotations
import os, queue, shutil, subprocess, sys, tempfile, threading, wave
from pathlib import Path
from .audio_duplex import AudioDuplexController, AudioDuplexError

class MacOSAudioError(RuntimeError):
    pass

class MacOSAudioHost:
    """Explicit mono PCM16LE duplex host; no device opens until start()."""
    def __init__(self, controller: AudioDuplexController, *, input_device=None, output_device=None,
                 sample_rate=16000, frame_ms=10, queue_frames=200):
        if sample_rate < 8000 or frame_ms not in (10,20,30) or queue_frames < 10:
            raise ValueError("Invalid audio configuration.")
        if controller.sample_rate != sample_rate:
            raise ValueError("Audio host and duplex controller sample rates must match.")
        self.controller=controller
        self.input_device,self.output_device=input_device,output_device
        self.sample_rate,self.frame_ms=sample_rate,frame_ms
        self.samples_per_frame=sample_rate*frame_ms//1000
        self.frame_bytes=self.samples_per_frame*2
        self._playback=queue.Queue(maxsize=queue_frames)
        self._cleaned=queue.Queue(maxsize=queue_frames)
        self._stream=None; self._fault=None; self._stopped=False; self._lock=threading.Lock()
        self._producer_lock=threading.Lock()
        self._producer_cancel=threading.Event()
        self._producer_thread=None
        self._producer_active=False
        self._producer_done=threading.Event()
        self._producer_done.set()

    @staticmethod
    def _module():
        try:
            import sounddevice
            return sounddevice
        except ImportError:
            raise MacOSAudioError("Install the optional audio extra in the project venv.") from None

    @staticmethod
    def list_devices():
        sd=MacOSAudioHost._module()
        try:
            return [{"index":i,"name":d["name"],"max_input_channels":d["max_input_channels"],
                     "max_output_channels":d["max_output_channels"],"default_samplerate":d["default_samplerate"]}
                    for i,d in enumerate(sd.query_devices())]
        except Exception as exc:
            raise MacOSAudioError(f"Device enumeration failed ({type(exc).__name__}).") from None


    @staticmethod
    def inspect_devices():
        """Return device capabilities and host API metadata without opening streams."""
        sd = MacOSAudioHost._module()
        try:
            host_apis = sd.query_hostapis()
            devices = []
            for index, raw in enumerate(sd.query_devices()):
                api_index = raw.get("hostapi")
                api_name = None
                if isinstance(api_index, int) and 0 <= api_index < len(host_apis):
                    api_name = str(host_apis[api_index].get("name") or "")[:120] or None
                devices.append({
                    "index": index,
                    "name": str(raw.get("name", "Unknown device"))[:200],
                    "host_api": api_name,
                    "max_input_channels": int(raw.get("max_input_channels", 0)),
                    "max_output_channels": int(raw.get("max_output_channels", 0)),
                    "default_samplerate": float(raw.get("default_samplerate", 0.0)),
                    "input_capable": int(raw.get("max_input_channels", 0)) >= 1,
                    "output_capable": int(raw.get("max_output_channels", 0)) >= 1,
                })
            return devices
        except Exception as exc:
            raise MacOSAudioError(f"Device capability inspection failed ({type(exc).__name__}).") from None

    @staticmethod
    def validate_route_devices(*, output_device: int, meet_input_device: int,
                               devices: list[dict] | None = None) -> dict:
        """Validate candidate loopback direction using enumeration only; do not open devices."""
        catalog = devices if devices is not None else MacOSAudioHost.inspect_devices()
        by_id = {int(item["index"]): item for item in catalog}
        output = by_id.get(output_device)
        meet_input = by_id.get(meet_input_device)
        if output is None or meet_input is None:
            raise MacOSAudioError("Selected audio device index does not exist; re-run audio devices.")
        if not output.get("output_capable"):
            raise MacOSAudioError("Selected Quantum-AI output device does not expose an output channel.")
        if not meet_input.get("input_capable"):
            raise MacOSAudioError("Selected Google Meet microphone device does not expose an input channel.")
        if str(output.get("name", "")).strip().casefold() != str(meet_input.get("name", "")).strip().casefold():
            raise MacOSAudioError("Selected devices do not identify the same virtual loopback device.")
        if output_device != meet_input_device:
            # PortAudio may expose aggregate/input and output endpoints under separate
            # indexes with the same display name; the match is descriptive only.
            relationship = "same-name separate input/output endpoints"
        else:
            relationship = "single duplex device"
        return {
            "device_name": str(output.get("name", "")),
            "output_device": output_device,
            "meet_input_device": meet_input_device,
            "relationship": relationship,
            "host_api": output.get("host_api"),
            "rate": output.get("default_samplerate"),
            "enumeration_only": True,
        }

    def start(self):
        with self._lock:
            if self._stopped: raise MacOSAudioError("Stopped audio host instances cannot be restarted.")
            if self._stream is not None: raise MacOSAudioError("Audio host already running.")
            if self._fault is not None: raise MacOSAudioError("Faulted audio host cannot be started.")
            try:
                stream=self._module().RawStream(samplerate=self.sample_rate,blocksize=self.samples_per_frame,
                    dtype="int16",channels=1,device=(self.input_device,self.output_device),callback=self._callback)
                stream.start()
            except Exception as exc:
                raise MacOSAudioError(f"Could not start audio devices ({type(exc).__name__}).") from None
            self._stream=stream

    def _cancel_producer(self):
        self._producer_cancel.set()
        thread=self._producer_thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)
        with self._producer_lock:
            if thread is self._producer_thread and (thread is None or not thread.is_alive()):
                self._producer_thread=None
                self._producer_active=False
                self._producer_done.set()

    def _flush(self):
        # Called from the real-time audio callback: never join or block here.
        self._producer_cancel.set()
        while True:
            try: self._playback.get_nowait()
            except queue.Empty: break

    def _feed_playback(self, frames):
        try:
            for frame in frames:
                while not self._producer_cancel.is_set():
                    try:
                        self._playback.put(frame, timeout=0.1)
                        break
                    except queue.Full:
                        continue
                if self._producer_cancel.is_set():
                    break
        except Exception:
            self._fault="Speech producer failed; output silenced."
            self._flush()
        finally:
            with self._producer_lock:
                self._producer_active=False
                self._producer_thread=None
                self._producer_done.set()

    def _callback(self,indata,outdata,frames,_time_info,status):
        # Some host APIs can deliver a final callback while a stream is closing.
        # A stopped instance must remain terminal and must not run DSP or enqueue mic data.
        if self._stopped:
            outdata[:]=bytes(len(outdata))
            return
        if self._fault is not None:
            outdata[:]=bytes(len(outdata)); self._flush(); self.controller.playback_finished(); return
        if status:
            self._fault="Audio device underflow/overflow; stream must be stopped."
            outdata[:]=bytes(len(outdata)); self._flush(); self.controller.playback_finished(); return
        if frames!=self.samples_per_frame:
            outdata[:]=bytes(len(outdata)); self._fault="Unexpected audio frame size."
            self._flush(); self.controller.playback_finished(); return
        if self._producer_cancel.is_set():
            self._flush()
            far=bytes(self.frame_bytes)
        else:
            try: far=self._playback.get_nowait()
            except queue.Empty: far=bytes(self.frame_bytes)
        outdata[:]=far
        try:
            result=self.controller.process_frame(bytes(indata),far)
            if result.speech_cancelled: self._flush()
            try: self._cleaned.put_nowait(result.cleaned_microphone_pcm16le)
            except queue.Full:
                self._fault="Clean microphone consumer too slow; capture integrity lost."
                outdata[:]=bytes(len(outdata))
                self._flush()
                self.controller.playback_finished()
                return
            if self._playback.empty() and self._producer_done.is_set():
                self.controller.playback_finished()
        except (AudioDuplexError,ValueError):
            outdata[:]=bytes(len(outdata)); self._fault="DSP failed; output silenced."
            self.controller.playback_finished()

    def enqueue_pcm16le(self,pcm:bytes)->int:
        if not isinstance(pcm,bytes) or not pcm or len(pcm)%2:
            raise MacOSAudioError("Speech must be non-empty mono PCM16LE.")
        remainder=len(pcm)%self.frame_bytes
        if remainder: pcm += bytes(self.frame_bytes-remainder)
        if self._stream is None: raise MacOSAudioError("Start audio host before queuing speech.")
        frames=[pcm[i:i+self.frame_bytes] for i in range(0,len(pcm),self.frame_bytes)]
        with self._producer_lock:
            if self._producer_active:
                raise MacOSAudioError("Speech playback is already being produced.")
            self._producer_cancel.clear()
            self._producer_done.clear()
            self._producer_active=True
            self.controller.playback_started()
            producer=threading.Thread(target=self._feed_playback,args=(frames,),
                                      name="quantum-audio-playback-producer",daemon=True)
            self._producer_thread=producer
            producer.start()
        return len(frames)

    def enqueue_speech(self, text: str, tts=None) -> int:
        """Synthesize offline speech and queue it through the live duplex host.

        The host must already be started. The caller is responsible for checking
        meeting consent, delegation and speech authority before invoking this.
        """
        if self._stream is None:
            raise MacOSAudioError("Start audio host before queuing speech.")
        engine = tts or MacOSSayTTS(sample_rate=self.sample_rate)
        if getattr(engine, "sample_rate", self.sample_rate) != self.sample_rate:
            raise MacOSAudioError("TTS and audio host sample rates must match.")
        return self.enqueue_pcm16le(engine.synthesize(text))

    def read_clean_microphone_frame(self,timeout=None):
        if self._fault: raise MacOSAudioError(self._fault)
        try: return self._cleaned.get(timeout=timeout)
        except queue.Empty: raise MacOSAudioError("Microphone frame timeout.") from None

    def stop(self):
        with self._lock:
            self._stopped=True
            stream,self._stream=self._stream,None
            self._cancel_producer()
            self._flush(); self.controller.playback_finished()
            if stream is not None:
                try: stream.stop()
                finally: stream.close()

    @property
    def fault(self): return self._fault


class MacOSSayTTS:
    """Offline macOS say + afconvert synthesis to mono PCM16LE."""
    def __init__(self,*,sample_rate=16000,voice=None,timeout=30):
        if sample_rate not in (16000,22050,24000,44100,48000): raise ValueError("Unsupported sample rate.")
        self.sample_rate,self.voice,self.timeout=sample_rate,voice,timeout
    def synthesize(self,text):
        if not isinstance(text,str) or not text.strip() or len(text)>4000:
            raise MacOSAudioError("Speech text must contain 1-4000 characters.")
        if sys.platform!="darwin" or not shutil.which("say") or not shutil.which("afconvert"):
            raise MacOSAudioError("macOS say and afconvert commands are required.")
        with tempfile.TemporaryDirectory(prefix="quantum-ai-tts-") as directory:
            source,target=Path(directory)/"speech.aiff",Path(directory)/"speech.wav"
            text_file=Path(directory)/"speech.txt"
            text_file.write_text(text,encoding="utf-8")
            text_file.chmod(0o600)
            cmd=["say","-f",str(text_file),"-o",str(source)]
            if self.voice: cmd.extend(["-v",self.voice])
            convert=["afconvert","-f","WAVE","-d",f"LEI16@{self.sample_rate}","-c","1",str(source),str(target)]
            try:
                subprocess.run(cmd,check=True,capture_output=True,timeout=self.timeout)
                subprocess.run(convert,check=True,capture_output=True,timeout=self.timeout)
                with wave.open(str(target),"rb") as wav:
                    if wav.getnchannels()!=1 or wav.getsampwidth()!=2 or wav.getframerate()!=self.sample_rate:
                        raise MacOSAudioError("Unexpected speech audio format.")
                    pcm=wav.readframes(wav.getnframes())
            except subprocess.TimeoutExpired: raise MacOSAudioError("Speech synthesis timed out.") from None
            except subprocess.CalledProcessError as exc: raise MacOSAudioError(f"Speech synthesis failed ({exc.returncode}).") from None
            except (OSError,wave.Error): raise MacOSAudioError("Could not read generated speech.") from None
        if not pcm or len(pcm)%2: raise MacOSAudioError("Speech synthesis returned malformed audio.")
        return pcm


def play_pcm16le(pcm: bytes, *, output_device=None, sample_rate: int = 16000,
                 frame_samples: int = 320) -> None:
    """Play mono PCM16LE to one explicitly selected local output device.

    This output-only helper does not open a microphone and does not imply a
    Google Meet route. The caller must use a verified virtual loopback device
    if the audio is intended to enter another application's microphone input.
    """
    if not isinstance(pcm, bytes) or not pcm or len(pcm) % 2:
        raise MacOSAudioError("Speech must be non-empty mono PCM16LE.")
    if sample_rate < 8000 or frame_samples < 1:
        raise MacOSAudioError("Invalid speaker playback configuration.")
    sd = MacOSAudioHost._module()
    frame_bytes = frame_samples * 2
    try:
        with sd.RawOutputStream(
            samplerate=sample_rate, blocksize=frame_samples,
            dtype="int16", channels=1, device=output_device,
        ) as stream:
            for offset in range(0, len(pcm), frame_bytes):
                stream.write(pcm[offset:offset + frame_bytes])
    except Exception as exc:
        raise MacOSAudioError(
            f"Speaker playback failed ({type(exc).__name__})."
        ) from None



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

