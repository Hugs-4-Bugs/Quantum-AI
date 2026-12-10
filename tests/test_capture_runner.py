import unittest
from quantum_ai.capture_runner import CaptureCommandError,parse_aware_datetime
class CaptureRunnerTests(unittest.TestCase):
 def test_parse_timezone_aware_datetime(self):
  self.assertEqual(parse_aware_datetime("2026-12-10T10:00:00+05:30").utcoffset().total_seconds(),19800)
 def test_parse_rejects_naive_datetime(self):
  with self.assertRaises(CaptureCommandError): parse_aware_datetime("2026-12-10T10:00:00")
 def test_parse_rejects_invalid_datetime(self):
  with self.assertRaises(CaptureCommandError): parse_aware_datetime("not-a-date")
if __name__=="__main__": unittest.main()
