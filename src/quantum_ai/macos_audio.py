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
        self._stream=None; self._fault=None; self._lock=threading.Lock()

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

    def start(self):
        with self._lock:
            if self._stream is not None: raise MacOSAudioError("Audio host already running.")
            try:
                stream=self._module().RawStream(samplerate=self.sample_rate,blocksize=self.samples_per_frame,
                    dtype="int16",channels=1,device=(self.input_device,self.output_device),callback=self._callback)
                stream.start()
            except Exception as exc:
                raise MacOSAudioError(f"Could not start audio devices ({type(exc).__name__}).") from None
            self._stream=stream

    def _flush(self):
        while True:
            try: self._playback.get_nowait()
            except queue.Empty: break

    def _callback(self,indata,outdata,frames,_time_info,status):
        if status:
            self._fault="Audio device underflow/overflow; stream must be stopped."
            outdata[:]=bytes(len(outdata)); self._flush(); self.controller.playback_finished(); return
        if frames!=self.samples_per_frame:
            outdata[:]=bytes(len(outdata)); self._fault="Unexpected audio frame size."; return
        try: far=self._playback.get_nowait()
        except queue.Empty: far=bytes(self.frame_bytes)
        outdata[:]=far
        try:
            result=self.controller.process_frame(bytes(indata),far)
            if result.speech_cancelled: self._flush()
            try: self._cleaned.put_nowait(result.cleaned_microphone_pcm16le)
            except queue.Full: self._fault="Clean microphone consumer too slow; frame dropped."
            if self._playback.empty(): self.controller.playback_finished()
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
        if self._playback.qsize()+len(frames)>self._playback.maxsize:
            raise MacOSAudioError("Speech queue capacity exceeded.")
        for frame in frames: self._playback.put_nowait(frame)
        self.controller.playback_started()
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
            stream,self._stream=self._stream,None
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
