from pathlib import Path
from io import StringIO
import tempfile
import unittest
from unittest.mock import Mock, patch

from controlplane.engine import ControlPlaneError
from controlplane.skill_updates import update_skills


class SkillUpdateTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "skill-sources.toml").write_text(
            '[skills]\nexternal = "owner/repo"\n', encoding="utf-8"
        )
        self.external = self.root / "skills" / "external"
        self.internal = self.root / "skills" / "internal"
        for skill in (self.external, self.internal):
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("old", encoding="utf-8")

    def test_update_replaces_only_registered_skills(self) -> None:
        def download(command, *, cwd, **kwargs):
            skill = cwd / ".agents" / "skills" / "external"
            skill.mkdir(parents=True)
            (skill / "SKILL.md").write_text("new", encoding="utf-8")
            return Mock(stdout=StringIO("Downloaded\n"), wait=Mock(return_value=0))

        (self.external / "obsolete.md").write_text("old", encoding="utf-8")
        with patch("controlplane.skill_updates.shutil.which", return_value="npx"), patch(
            "controlplane.skill_updates.subprocess.Popen", side_effect=download
        ):
            self.assertEqual(update_skills([], root=self.root), ("external",))
        self.assertEqual((self.external / "SKILL.md").read_text(encoding="utf-8"), "new")
        self.assertFalse((self.external / "obsolete.md").exists())
        self.assertEqual((self.internal / "SKILL.md").read_text(encoding="utf-8"), "old")

    def test_failed_download_preserves_catalog(self) -> None:
        with patch("controlplane.skill_updates.shutil.which", return_value="npx"), patch(
            "controlplane.skill_updates.subprocess.Popen",
            return_value=Mock(stdout=StringIO("Download failed\n"), wait=Mock(return_value=1)),
        ):
            with self.assertRaisesRegex(ControlPlaneError, "download failed"):
                update_skills([], root=self.root)
        self.assertEqual((self.external / "SKILL.md").read_text(encoding="utf-8"), "old")

    def test_unregistered_skill_cannot_be_updated(self) -> None:
        with self.assertRaisesRegex(ControlPlaneError, "No registered source"):
            update_skills(["internal"], root=self.root)
