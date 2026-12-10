import unittest
from quantum_ai.turn_manager import SpeakerRole, TranscriptSegment, TurnAction, TurnManager


class TurnManagerTests(unittest.TestCase):
    def test_partial_and_duplicate(self):
        manager = TurnManager()
        item = TranscriptSegment("1", SpeakerRole.PARTICIPANT, "hello", False)
        self.assertEqual(manager.consume(item).action, TurnAction.IGNORE_PARTIAL)
        self.assertEqual(manager.consume(item).action, TurnAction.DROP_DUPLICATE)

    def test_participant_interrupts_ai(self):
        manager = TurnManager()
        manager.set_ai_speaking(True)
        item = TranscriptSegment("2", SpeakerRole.PARTICIPANT, "wait")
        self.assertEqual(manager.consume(item).action, TurnAction.INTERRUPT_AI)

    def test_founder_priority(self):
        manager = TurnManager()
        item = TranscriptSegment("3", SpeakerRole.FOUNDER, "take over")
        self.assertEqual(manager.consume(item).action, TurnAction.REQUEST_FOUNDER)


if __name__ == "__main__":
    unittest.main()
