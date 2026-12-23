import json
import re
import unittest
from pathlib import Path


SKILL = Path(__file__).resolve().parents[1]
ROOT = Path.cwd()
SCENARIOS = ROOT / "tests" / "scenarios" / SKILL.name


class SkillContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = {
            "skill": (SKILL / "SKILL.md").read_text(encoding="utf-8"),
            "execution": (SKILL / "references" / "execution.md").read_text(encoding="utf-8"),
        }

    def test_metadata_and_size(self):
        content = self.documents["skill"]
        frontmatter = re.match(r"\A---\n(.*?)\n---\n", content, re.DOTALL)
        self.assertIsNotNone(frontmatter)
        self.assertIn("name: directus-policy-management", frontmatter.group(1))
        self.assertRegex(frontmatter.group(1), r"(?m)^description: .+")
        self.assertLess(len(content.splitlines()), 500)

    def test_every_approval_gate_is_present_once_and_in_order(self):
        gates = re.findall(r"(?m)^## G(\d) - ", self.documents["skill"])
        self.assertEqual(gates, list("01234567"))
        for gate in range(8):
            start = self.documents["skill"].index(f"## G{gate} - ")
            end = self.documents["skill"].find("\n## ", start + 1)
            section = self.documents["skill"][start:end if end != -1 else None]
            with self.subTest(gate=gate):
                self.assertIn("Completato quando:", section)

    def test_scenario_contracts_are_in_the_authored_documents(self):
        path = SCENARIOS / "scenarios.yaml"
        if not path.is_file():
            self.skipTest("The target project has no BOB scenario fixture.")
        contract = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(contract["config"], {"mode": "static-contract", "network": False})
        scenarios = contract["scenarios"]
        names = [scenario["name"] for scenario in scenarios]
        self.assertEqual(len(names), len(set(names)))
        self.assertGreaterEqual(len(scenarios), 15)
        for scenario in scenarios:
            with self.subTest(scenario=scenario["name"]):
                self.assertTrue(scenario["prompt"].strip())
                self.assertTrue(scenario["mock_response"].strip())
                self.assertTrue(scenario["tags"])
                self.assertTrue(scenario["expected_patterns"])
                document = " ".join(self.documents[scenario["document"]].split()).casefold()
                for pattern in scenario["expected_patterns"]:
                    self.assertIn(" ".join(pattern.split()).casefold(), document)
                for pattern in scenario["forbidden_patterns"]:
                    self.assertNotIn(pattern.casefold(), document)

    def test_relative_markdown_references_resolve(self):
        for file in (SKILL / "SKILL.md", SKILL / "references" / "execution.md"):
            text = file.read_text(encoding="utf-8")
            for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", text):
                if target.startswith(("https://", "#")):
                    continue
                with self.subTest(file=file.name, target=target):
                    self.assertTrue((file.parent / target.split("#", 1)[0]).resolve().is_file())

    def test_transport_paths_resolve_and_no_credentials_are_loaded(self):
        combined = "\n".join(self.documents.values())
        self.assertIn('"<skill-dir>/scripts/directus.py" --root "<project-root>"', combined)
        self.assertNotRegex(combined, r"\.(?:agents|github|claude|codex)[/\\]skills[/\\]")
        transport = SKILL.parent / "directus-cms"
        if transport.is_dir():
            self.assertTrue((transport / "scripts" / "directus.py").is_file())
        self.assertNotRegex(combined, r"\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b")
        self.assertNotIn("--token ", combined)
        self.assertNotIn("--password ", combined)

    def test_existing_manifest_uses_explicit_read_filters_and_fields(self):
        path = ROOT / "docs" / "reference" / "directus-bob-permissions.json"
        if not path.is_file():
            self.skipTest("The target project has no BOB permission manifest.")
        manifest = json.loads(path.read_text(encoding="utf-8"))
        self.assertTrue(manifest)
        self.assertEqual(len(manifest), len({entry["collection"] for entry in manifest}))
        for entry in manifest:
            with self.subTest(collection=entry["collection"]):
                self.assertEqual(set(entry), {"collection", "action", "permissions", "fields"})
                self.assertEqual(entry["action"], "read")
                self.assertIsInstance(entry["permissions"], dict)
                self.assertTrue(entry["permissions"])
                self.assertTrue(entry["fields"])
                self.assertNotIn("*", entry["fields"])
                self.assertNotIn("user_created", entry["fields"])
                self.assertNotIn("user_updated", entry["fields"])

    def test_project_acceptance_criteria_are_offline(self):
        path = SCENARIOS / "acceptance-criteria.md"
        if not path.is_file():
            self.skipTest("The target project has no BOB acceptance criteria.")
        criteria = path.read_text(encoding="utf-8")
        self.assertIn("do **not** execute an LLM", criteria)


if __name__ == "__main__":
    unittest.main()
