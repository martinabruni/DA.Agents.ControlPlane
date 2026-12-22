import ctypes
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from controlplane.engine import (
    _create_junction,
    ControlPlaneError,
    adopt_project,
    apply_project,
    clean_project,
    clone_project,
    configure_project,
    import_skill,
    plan_project,
)
from controlplane.paths import project_state_directory


class EngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="control-plane-test-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.home = self.base / "local-data"
        subprocess.run(["git", "init", "--quiet", str(self.repo)], check=True)
        subprocess.run(["git", "-C", str(self.repo), "config", "user.name", "Fixture"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "config", "user.email", "fixture@example.invalid"], check=True)
        self.home_patch = patch.dict(os.environ, {"DA_CONTROLPLANE_HOME": str(self.home)})
        self.home_patch.start()
        self.addCleanup(self.home_patch.stop)

    def test_preview_and_apply_generate_machine_owned_guidance(self) -> None:
        adopt_project(self.repo)
        plan = plan_project(self.repo)
        self.assertEqual([change.action for change in plan], ["create", "exclude"])
        self.assertIn("Make the smallest complete change", "\n".join(change.display() for change in plan))
        self.assertIn("+/.github/instructions/da-control-plane.instructions.md", "\n".join(change.display() for change in plan))
        result = apply_project(self.repo)
        output = self.repo / ".github" / "instructions" / "da-control-plane.instructions.md"
        self.assertTrue(output.is_file())
        self.assertIn("## MVP", output.read_text(encoding="utf-8"))
        self.assertIn('applyTo: "**"', output.read_text(encoding="utf-8"))
        self.assertIn(".github/instructions/da-control-plane.instructions.md", result.changed)
        exclude = self.repo / ".git" / "info" / "exclude"
        self.assertIn(b"/.github/instructions/da-control-plane.instructions.md", exclude.read_bytes())
        status = subprocess.run(
            ["git", "-C", str(self.repo), "status", "--porcelain"],
            check=True,
            capture_output=True,
        )
        self.assertEqual(status.stdout, b"")

    def test_profile_composes_mode_stacks_and_client_specific_artifacts(self) -> None:
        instructions = self.repo / "AGENTS.md"
        instructions.write_text("repository-owned instructions\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", "AGENTS.md"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "--quiet", "-m", "instructions"], check=True)
        adopt_project(self.repo)
        configure_project(
            self.repo,
            mode="hardening",
            stacks=["python"],
            clients=["copilot", "claude", "cursor"],
            include=["instructions:quality", "agents:reviewer"],
            exclude=["instructions:quality"],
        )
        apply_project(self.repo)
        copilot_instructions = self.repo / ".github" / "instructions" / "da-control-plane.instructions.md"
        claude_agent = self.repo / ".claude" / "agents" / "da-control-plane.md"
        cursor_rules = self.repo / ".cursor" / "rules" / "da-control-plane.mdc"
        content = copilot_instructions.read_text(encoding="utf-8")
        self.assertIn("## Hardening", content)
        self.assertIn("## Python", content)
        self.assertNotIn("## Reviewable changes", content)
        self.assertTrue(claude_agent.is_file())
        self.assertIn("name: da-control-plane", claude_agent.read_text(encoding="utf-8"))
        self.assertTrue(cursor_rules.is_file())
        self.assertEqual(instructions.read_text(encoding="utf-8"), "repository-owned instructions\n")

    def test_apply_is_idempotent_and_preserves_existing_excludes(self) -> None:
        info_exclude = self.repo / ".git" / "info" / "exclude"
        info_exclude.write_bytes(b"# keep this comment\n*.local\n")
        adopt_project(self.repo)
        apply_project(self.repo)
        second = apply_project(self.repo)
        self.assertFalse(second.changed)
        self.assertTrue(second.unchanged)
        contents = info_exclude.read_bytes()
        self.assertTrue(contents.startswith(b"# keep this comment\n*.local\n"))
        self.assertEqual(contents.count(b"/.github/instructions/da-control-plane.instructions.md"), 1)

    def test_apply_refuses_a_plan_changed_after_preview(self) -> None:
        adopt_project(self.repo)
        expected = tuple(change.display() for change in plan_project(self.repo))
        configure_project(self.repo, mode="hardening")
        with self.assertRaisesRegex(ControlPlaneError, "plan changed since preview"):
            apply_project(self.repo, expected_plan=expected)
        output = self.repo / ".github" / "instructions" / "da-control-plane.instructions.md"
        self.assertFalse(output.exists())

    def test_tracked_collision_is_refused_without_modification(self) -> None:
        output = self.repo / ".github" / "instructions" / "da-control-plane.instructions.md"
        output.parent.mkdir(parents=True)
        output.write_text("repository-owned instructions\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", str(output.relative_to(self.repo))], check=True)
        adopt_project(self.repo)
        with self.assertRaisesRegex(ControlPlaneError, "tracked by Git"):
            apply_project(self.repo)
        self.assertEqual(output.read_text(encoding="utf-8"), "repository-owned instructions\n")

    def test_path_tracked_in_head_is_not_recreated_after_staged_deletion(self) -> None:
        output = self.repo / ".github" / "instructions" / "da-control-plane.instructions.md"
        output.parent.mkdir(parents=True)
        output.write_text("committed repository instructions\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "--quiet", "-m", "fixture"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "rm", "--quiet", str(output.relative_to(self.repo))], check=True)
        adopt_project(self.repo)
        with self.assertRaisesRegex(ControlPlaneError, "tracked by Git"):
            apply_project(self.repo)
        self.assertFalse(output.exists())

    @unittest.skipUnless(os.name == "nt", "Windows tracked paths are case-insensitive")
    def test_differently_cased_head_path_is_not_recreated(self) -> None:
        relative = ".GITHUB/INSTRUCTIONS/DA-CONTROL-PLANE.INSTRUCTIONS.MD"
        tracked = self.repo.joinpath(*relative.split("/"))
        tracked.parent.mkdir(parents=True)
        tracked.write_text("committed instructions\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", "--", relative], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "--quiet", "-m", "upper-case path"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "rm", "--quiet", "--", relative], check=True)
        adopt_project(self.repo)
        with self.assertRaisesRegex(ControlPlaneError, "tracked by Git"):
            apply_project(self.repo)
        self.assertFalse((self.repo / ".github" / "instructions" / "da-control-plane.instructions.md").exists())

    def test_clean_removes_owned_outputs_and_leaves_other_excludes(self) -> None:
        info_exclude = self.repo / ".git" / "info" / "exclude"
        info_exclude.write_bytes(b"*.local\n")
        adopt_project(self.repo)
        apply_project(self.repo)
        removed = clean_project(self.repo)
        output = self.repo / ".github" / "instructions" / "da-control-plane.instructions.md"
        self.assertFalse(output.exists())
        self.assertIn(".github/instructions/da-control-plane.instructions.md", removed)
        self.assertEqual(info_exclude.read_bytes(), b"*.local\n")

    def test_skill_junction_targets_neutral_store_and_clean_keeps_source(self) -> None:
        skill_source = self.base / "source-skill"
        skill_source.mkdir()
        (skill_source / "SKILL.md").write_text("# Fixture skill\n", encoding="utf-8")
        imported = import_skill("fixture-skill", skill_source)
        configure_project(
            self.repo,
            clients=["copilot"],
            include=["skills:fixture-skill"],
        )
        result = apply_project(self.repo)
        self.assertIn(".github/skills/fixture-skill", result.changed)
        junction = self.repo / ".github" / "skills" / "fixture-skill"
        self.assertTrue(junction.is_dir())
        self.assertTrue(junction.is_junction())
        self.assertTrue(os.path.samefile(junction, imported))
        clean_project(self.repo)
        self.assertTrue((imported / "SKILL.md").is_file())
        self.assertFalse(os.path.lexists(junction))

    @unittest.skipUnless(os.name == "nt", "NTFS short-name aliases are Windows-specific")
    def test_skill_junction_short_path_alias_is_idempotent_and_cleanable(self) -> None:
        skill_source = self.base / "aliased-source-skill"
        skill_source.mkdir()
        (skill_source / "SKILL.md").write_text("# Fixture skill\n", encoding="utf-8")
        long_home = self.home.resolve()
        with patch.dict(os.environ, {"DA_CONTROLPLANE_HOME": str(long_home)}):
            imported = import_skill("aliased-skill", skill_source)
            buffer = ctypes.create_unicode_buffer(32768)
            get_short_path = ctypes.WinDLL("kernel32", use_last_error=True).GetShortPathNameW
            get_short_path.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
            get_short_path.restype = ctypes.c_uint32
            length = get_short_path(str(imported), buffer, len(buffer))
            if not length:
                self.skipTest("Windows did not provide an 8.3 path alias for the temporary skill store.")
            short_target = Path(buffer.value)
            if os.path.normcase(str(short_target)) == os.path.normcase(str(imported)):
                self.skipTest("8.3 aliases are disabled for the temporary skill store.")
            configure_project(
                self.repo,
                clients=["copilot"],
                include=["skills:aliased-skill"],
            )
            first = apply_project(self.repo)
            self.assertTrue(first.changed)
            junction = self.repo / ".github" / "skills" / "aliased-skill"
            junction.rmdir()
            _create_junction(junction, short_target)
            state_file = next(project_state_directory().glob("*.json"))
            state = json.loads(state_file.read_text(encoding="utf-8"))
            state["owned_links"][".github/skills/aliased-skill"] = str(short_target)
            state_file.write_text(json.dumps(state), encoding="utf-8")

            second = apply_project(self.repo)
            self.assertFalse(second.changed)
            self.assertTrue(second.unchanged)
            clean_project(self.repo)
            self.assertTrue((imported / "SKILL.md").is_file())
            self.assertFalse(os.path.lexists(junction))

    def test_invalid_selection_and_non_repository_are_rejected(self) -> None:
        with self.assertRaisesRegex(ControlPlaneError, "not inside a Git repository"):
            adopt_project(self.base)
        adopt_project(self.repo)
        with self.assertRaisesRegex(ControlPlaneError, "category:id"):
            configure_project(self.repo, include=["bad-selection"])
        with self.assertRaisesRegex(ControlPlaneError, "Unknown mode"):
            configure_project(self.repo, mode="missing-mode")

    def test_clone_refuses_credentials_in_url_without_saving_them(self) -> None:
        seed = self.repo / "seed.txt"
        seed.write_text("fixture\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", "seed.txt"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "--quiet", "-m", "seed"], check=True)
        for index, query in enumerate(("sig=fixture-sas", "Signature=fixture-signature", "token=fixture-token")):
            destination = self.base / f"credential-clone-{index}"
            with self.subTest(query=query), self.assertRaisesRegex(
                ControlPlaneError, "query strings"
            ):
                clone_project(f"{self.repo.as_uri()}?{query}", destination)
            self.assertFalse(destination.exists())
        with self.assertRaisesRegex(ControlPlaneError, "query strings"):
            clone_project("https://fixture-user:fixture-secret@example.invalid/repository.git", self.base / "userinfo-clone")
        self.assertFalse((self.base / "userinfo-clone").exists())

        safe_destination = self.base / "safe-clone"
        clone_project(str(self.repo), safe_destination)
        remote_url = subprocess.run(
            ["git", "-C", str(safe_destination), "config", "--get", "remote.origin.url"],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        ).stdout
        self.assertNotRegex(remote_url.casefold(), r"(sig|signature|token|password)=")

    def test_clean_preserves_shared_exclude_entries_for_another_worktree(self) -> None:
        seed = self.repo / "seed.txt"
        seed.write_text("fixture\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(self.repo), "add", "seed.txt"], check=True)
        subprocess.run(["git", "-C", str(self.repo), "commit", "--quiet", "-m", "seed"], check=True)
        linked = self.base / "linked-worktree"
        subprocess.run(
            ["git", "-C", str(self.repo), "worktree", "add", "--quiet", "--detach", str(linked), "HEAD"],
            check=True,
        )
        adopt_project(self.repo)
        adopt_project(linked)
        apply_project(self.repo)
        apply_project(linked)
        first_exclude = subprocess.run(
            ["git", "-C", str(self.repo), "rev-parse", "--path-format=absolute", "--git-path", "info/exclude"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        second_exclude = subprocess.run(
            ["git", "-C", str(linked), "rev-parse", "--path-format=absolute", "--git-path", "info/exclude"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        self.assertEqual(os.path.normcase(first_exclude), os.path.normcase(second_exclude))

        clean_project(self.repo)
        expected_entry = b"/.github/instructions/da-control-plane.instructions.md"
        self.assertIn(expected_entry, Path(first_exclude).read_bytes())
        linked_status = subprocess.run(
            ["git", "-C", str(linked), "status", "--porcelain", "--untracked-files=all"],
            check=True,
            capture_output=True,
        ).stdout
        self.assertEqual(linked_status, b"")
        clean_project(linked)
        self.assertNotIn(expected_entry, Path(first_exclude).read_bytes())

    def test_malformed_state_collection_shapes_raise_control_plane_error(self) -> None:
        adopt_project(self.repo)
        state_file = next((self.home / "projects").glob("*.json"))
        baseline = json.loads(state_file.read_text(encoding="utf-8"))
        malformed = {
            "include": [],
            "exclude": [],
            "stacks": {},
            "clients": {},
            "owned_outputs": [],
            "owned_links": [],
            "owned_excludes": {},
        }
        for field, invalid_value in malformed.items():
            with self.subTest(field=field):
                broken = dict(baseline)
                broken[field] = invalid_value
                state_file.write_text(json.dumps(broken), encoding="utf-8")
                with self.assertRaises(ControlPlaneError):
                    adopt_project(self.repo)

    def test_cleanup_refuses_modified_owned_file(self) -> None:
        adopt_project(self.repo)
        apply_project(self.repo)
        output = self.repo / ".github" / "instructions" / "da-control-plane.instructions.md"
        output.write_text("user change\n", encoding="utf-8")
        with self.assertRaisesRegex(ControlPlaneError, "Refusing to remove changed"):
            clean_project(self.repo)
        self.assertEqual(output.read_text(encoding="utf-8"), "user change\n")


if __name__ == "__main__":
    unittest.main()
