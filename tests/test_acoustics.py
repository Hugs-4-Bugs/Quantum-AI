import math, random, unittest
from quantum_ai.acoustics import AcousticError, EnergyVAD, NLMSAEC, VoiceEvent, float_to_pcm16le

class AcousticTests(unittest.TestCase):
    def test_vad_start_hangover_end(self):
        vad=EnergyVAD(sample_rate=16000,min_rms=0.01,hangover_frames=2)
        silence=float_to_pcm16le([0.0]*160)
        voice=float_to_pcm16le([0.12*math.sin(2*math.pi*440*i/16000) for i in range(160)])
        self.assertEqual(vad.process(silence).event,VoiceEvent.SILENCE)
        self.assertEqual(vad.process(voice).event,VoiceEvent.SPEECH_STARTED)
        self.assertEqual(vad.process(silence).event,VoiceEvent.SPEECH_CONTINUES)
        self.assertEqual(vad.process(silence).event,VoiceEvent.SPEECH_CONTINUES)
        self.assertEqual(vad.process(silence).event,VoiceEvent.SPEECH_ENDED)
    def test_vad_rejects_bad_frame(self):
        with self.assertRaises(AcousticError): EnergyVAD().process(b"\\x00")
    def test_nlms_reduces_correlated_echo(self):
        random.seed(7); far=[random.uniform(-0.2,0.2) for _ in range(4000)]
        mic=[0.6*(far[i-3] if i>=3 else 0.0) for i in range(len(far))]
        residual=NLMSAEC(taps=32,step_size=0.5).process(mic,far)
        before=sum(x*x for x in mic)/len(mic)
        after=sum(x*x for x in residual[1000:])/len(residual[1000:])
        self.assertLess(after,before*0.35)
    def test_aec_rejects_mismatch_and_nonfinite(self):
        with self.assertRaises(AcousticError): NLMSAEC().process([0.1],[])
        with self.assertRaises(AcousticError): NLMSAEC().process([float("nan")],[0.0])

if __name__ == "__main__": unittest.main()
