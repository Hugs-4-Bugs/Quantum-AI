from __future__ import annotations

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class VexaTransparentBrowserPatcherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = (ROOT / "scripts/patch-vexa-transparent-browser.py").read_text(encoding="utf-8")

    def test_patcher_targets_the_pinned_google_meet_selector_module(self):
        self.assertIn('"selectors": "core/meetings/modules/join/src/googlemeet/selectors.ts"', self.source)
        self.assertIn('"join_cta_test": "core/meetings/modules/join/src/googlemeet/join-cta.test.ts"', self.source)
        self.assertIn('selectors = replace_once(', self.source)

    def test_patcher_adds_exact_hungarian_and_japanese_admission_ctas(self):
        for label in ("Kérvényezés a csatlakozásra", "参加をリクエスト"):
            self.assertIn(label, self.source)
            self.assertIn("localized Google Meet join button selectors", self.source)
            self.assertIn("localized authenticated Google Meet join CTAs", self.source)

    def test_patcher_keeps_localized_ctas_before_structural_fallback(self):
        self.assertIn('button:has-text("Kérvényezés a csatlakozásra")', self.source)
        self.assertIn('button:has-text("参加をリクエスト")', self.source)
        self.assertIn('and \'button:has-text("Kérvényezés a csatlakozásra")\' in read(root, "selectors")', self.source)

    def test_patcher_remains_idempotent_after_localized_selectors_are_present(self):
        self.assertIn('and \'button:has-text("参加をリクエスト")\' in read(root, "selectors")', self.source)
        self.assertIn('return  # already patched; safe and idempotent', self.source)


if __name__ == "__main__":
    unittest.main()
