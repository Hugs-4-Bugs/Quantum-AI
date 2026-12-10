import unittest
from quantum_ai.speaker_attribution import (
    AttributionBasis, AttributionError, SpeakerAttributionRegistry,
)


class SpeakerAttributionTests(unittest.TestCase):
    def test_unmapped_speaker_stays_unknown(self):
        registry = SpeakerAttributionRegistry()
        self.assertEqual(registry.label_for("vexa:cluster-1"), "Unverified speaker")

    def test_founder_confirmed_mapping_is_explicit(self):
        registry = SpeakerAttributionRegistry()
        item = registry.confirm(
            speaker_id="vexa:cluster-1",
            participant_resource_id="participants/123",
            display_label="Founder",
            basis=AttributionBasis.FOUNDER_LIVE_CONFIRMATION,
            confirmed_by="founder-local-session",
        )
        self.assertEqual(registry.label_for(item.speaker_id), "Founder")

    def test_conflicting_mapping_is_rejected(self):
        registry = SpeakerAttributionRegistry()
        registry.confirm(speaker_id="sp1", participant_resource_id="p1",
                         display_label="A", basis=AttributionBasis.FOUNDER_LIVE_CONFIRMATION,
                         confirmed_by="founder")
        with self.assertRaises(AttributionError):
            registry.confirm(speaker_id="sp1", participant_resource_id="p2",
                             display_label="B", basis=AttributionBasis.AUTHENTICATED_PLATFORM_RESOURCE,
                             confirmed_by="google")

    def test_display_name_is_not_identity_proof(self):
        registry = SpeakerAttributionRegistry()
        with self.assertRaises(AttributionError):
            registry.confirm(speaker_id="sp1", participant_resource_id="Alice",
                             display_label="Alice", basis="display_name",
                             confirmed_by="vexa")


if __name__ == "__main__":
    unittest.main()
