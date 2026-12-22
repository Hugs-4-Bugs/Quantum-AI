from __future__ import annotations

import ast
from html.parser import HTMLParser
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class DashboardAccessibilityParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.labels_for: set[str] = set()
        self.controls: list[dict[str, str]] = []
        self.tabs: list[dict[str, str]] = []
        self.panels: list[dict[str, str]] = []
        self.ids: list[str] = []
        self.buttons: list[dict[str, str]] = []
        self.main_landmark = False
        self.skip_link = False
        self._button_stack: list[dict[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key: value or "" for key, value in attrs}
        if values.get("id"):
            self.ids.append(values["id"])
        if tag == "label" and values.get("for"):
            self.labels_for.add(values["for"])
        if tag in {"input", "select", "textarea"}:
            self.controls.append(values)
        if tag == "button":
            self._button_stack.append({"text": "", **values})
        if values.get("role") == "tab":
            self.tabs.append(values)
        if values.get("role") == "tabpanel":
            self.panels.append(values)
        if tag == "main":
            self.main_landmark = True
        if tag == "a" and values.get("href") == "#main-content":
            self.skip_link = True

    def handle_data(self, data: str) -> None:
        if self._button_stack:
            self._button_stack[-1]["text"] += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "button" and self._button_stack:
            self.buttons.append(self._button_stack.pop())


class DashboardAccessibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        source = (ROOT / "src/quantum_ai/dashboard.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        page_node = next(
            node.value
            for node in tree.body
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "_PAGE" for target in node.targets)
        )
        cls.page = ast.literal_eval(page_node)
        cls.parser = DashboardAccessibilityParser()
        cls.parser.feed(cls.page)

    def test_all_form_controls_have_programmatic_accessible_names(self):
        unnamed = []
        for control in self.parser.controls:
            control_id = control.get("id", "")
            has_aria_name = bool(control.get("aria-label") or control.get("aria-labelledby"))
            has_label = bool(control_id and control_id in self.parser.labels_for)
            if not has_aria_name and not has_label:
                unnamed.append((control.get("type", control.get("id", "control")), control_id))
        self.assertEqual(unnamed, [], f"Form controls without accessible names: {unnamed}")

    def test_dashboard_tabs_and_panels_have_complete_aria_relationships(self):
        self.assertEqual(len(self.parser.tabs), 9)
        tab_ids = {tab.get("id") for tab in self.parser.tabs}
        panel_ids = {panel.get("id") for panel in self.parser.panels}
        self.assertEqual(len(self.parser.panels), 9)
        for tab in self.parser.tabs:
            self.assertTrue(tab.get("id"), tab)
            self.assertIn(tab.get("aria-controls"), panel_ids, tab)
            self.assertIn(tab.get("aria-selected"), {"true", "false"}, tab)
            self.assertIn(tab.get("tabindex"), {"0", "-1"}, tab)
        for panel in self.parser.panels:
            self.assertIn(panel.get("aria-labelledby"), tab_ids, panel)
            self.assertEqual(panel.get("tabindex"), "0", panel)

    def test_dashboard_has_skip_link_main_landmark_and_language(self):
        self.assertTrue(self.parser.main_landmark)
        self.assertTrue(self.parser.skip_link)
        self.assertIn('<html lang="en">', self.page)

    def test_keyboard_navigation_and_visible_focus_are_implemented(self):
        self.assertIn('event.key==="ArrowDown"', self.page)
        self.assertIn('event.key==="ArrowUp"', self.page)
        self.assertIn('event.key==="Home"', self.page)
        self.assertIn('event.key==="End"', self.page)
        self.assertIn(":focus-visible", self.page)
        self.assertIn('<th scope="col">', self.page)

    def test_static_button_controls_have_visible_or_programmatic_names(self):
        unnamed = [
            button for button in self.parser.buttons
            if not button.get("text", "").strip()
            and not button.get("aria-label")
            and not button.get("aria-labelledby")
        ]
        self.assertEqual(unnamed, [], f"Buttons without accessible names: {unnamed}")

    def test_dashboard_element_ids_are_unique(self):
        duplicates = sorted({value for value in self.parser.ids if self.parser.ids.count(value) > 1})
        self.assertEqual(duplicates, [], f"Duplicate dashboard element IDs: {duplicates}")


if __name__ == "__main__":
    unittest.main()
