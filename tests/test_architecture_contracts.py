from __future__ import annotations

import ast
from pathlib import Path
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]


class ArchitectureContractTests(unittest.TestCase):
    def test_security_policy_has_no_platform_or_io_adapter_dependencies(self):
        source = (ROOT / "src/quantum_ai/policy.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".", 1)[0])
        forbidden = {
            "quantum_ai", "requests", "httpx", "urllib", "socket", "subprocess",
            "keyring", "google", "imaplib", "sqlite3", "fastapi", "flask",
        }
        self.assertEqual(imported & forbidden, set(), "policy must remain independent of platform/I/O adapters")

    def test_policy_contracts_are_immutable_typed_dataclasses(self):
        source = (ROOT / "src/quantum_ai/policy.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        expected = {"Delegation", "RuntimeReadiness", "PolicyResult", "FounderApprovalEvidence"}
        found = {}
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name in expected:
                decorators = {
                    ast.unparse(item) for item in node.decorator_list
                }
                found[node.name] = decorators
                annotated = {
                    item.target.id for item in node.body
                    if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name)
                }
                self.assertTrue(annotated, f"{node.name} must expose typed fields")
        self.assertEqual(set(found), expected)
        for name, decorators in found.items():
            self.assertTrue(
                any("dataclass" in item and "frozen=True" in item and "slots=True" in item
                    for item in decorators),
                f"{name} must be frozen and slotted",
            )

    def test_project_dependencies_are_declared_in_project_metadata(self):
        with (ROOT / "pyproject.toml").open("rb") as stream:
            metadata = tomllib.load(stream)
        project = metadata["project"]
        self.assertTrue(project.get("requires-python"))
        self.assertTrue(project.get("dependencies"))
        for group in project.get("optional-dependencies", {}).values():
            self.assertIsInstance(group, list)
            self.assertTrue(all(isinstance(item, str) and item for item in group))


if __name__ == "__main__":
    unittest.main()
