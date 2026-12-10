import unittest
from quantum_ai.state_machine import InvalidTransition, MeetingState, transition


class StateMachineTests(unittest.TestCase):
    def test_happy_path_transition(self):
        self.assertEqual(transition(MeetingState.IDLE, MeetingState.DELEGATED), MeetingState.DELEGATED)

    def test_cannot_join_before_consent_authorization(self):
        with self.assertRaises(InvalidTransition):
            transition(MeetingState.PREPARED, MeetingState.JOINING)

    def test_complete_is_terminal(self):
        with self.assertRaises(InvalidTransition):
            transition(MeetingState.COMPLETE, MeetingState.IN_MEETING)


if __name__ == "__main__":
    unittest.main()
