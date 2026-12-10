import unittest
from quantum_ai.founder_presence import FounderPresenceMonitor, PresenceState

class FounderPresenceTests(unittest.TestCase):
    def setUp(self):
        self.monitor=FounderPresenceMonitor("users/123456",consecutive_samples=2)
    def test_requires_two_authenticated_active_identity_samples(self):
        payload={"participants":[{"signedinUser":{"user":"users/123456","displayName":"Any"},
                                  "latestEndTime":None}]}
        self.assertEqual(self.monitor.observe(payload).state,PresenceState.UNKNOWN)
        self.assertEqual(self.monitor.observe(payload).state,PresenceState.PRESENT)
    def test_display_name_does_not_prove_identity(self):
        payload={"participants":[{"anonymousUser":{"displayName":"Founder"},
                                  "latestEndTime":None}]}
        self.assertEqual(self.monitor.observe(payload).state,PresenceState.UNKNOWN)
        self.assertEqual(self.monitor.observe(payload).state,PresenceState.ABSENT)
    def test_historical_founder_participant_is_not_present(self):
        payload={"participants":[{"signedinUser":{"user":"users/123456"},
                                  "latestEndTime":"2026-12-10T10:00:00Z"}]}
        self.assertEqual(self.monitor.observe(payload).state,PresenceState.UNKNOWN)
        self.assertEqual(self.monitor.observe(payload).state,PresenceState.ABSENT)
    def test_invalid_snapshot_resets_debounce(self):
        active={"participants":[{"signedinUser":{"user":"users/123456"},"latestEndTime":None}]}
        self.monitor.observe(active)
        self.assertEqual(self.monitor.observe({}).state,PresenceState.UNKNOWN)
        self.assertEqual(self.monitor.observe(active).state,PresenceState.UNKNOWN)
    def test_malformed_records_fail_unknown(self):
        self.assertEqual(self.monitor.observe({"participants":[None]}).state,PresenceState.UNKNOWN)

if __name__=="__main__": unittest.main()
