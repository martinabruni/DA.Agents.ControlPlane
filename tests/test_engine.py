import ctypes
import json
import os
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from controlplane.catalog import scan_catalog
from controlplane.engine import (
    ControlPlaneError,
    _create_junction,
    adopt_project,
    apply_project,
    clean_project,
    clone_project,
    desired_links,
    get_project_overrides,
    plan_project,
    save_project_overrides,
    set_mode,
    set_providers,
    status_project,
)
from controlplane.paths import project_state_directory

SKILL = "test-driven-design"
LINK_REVIEWER = ".agents/agents/reviewer.md"
LINK_SKILL = f".agents/skills/{SKILL}"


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
        self.catalog = self.write_catalog()
        self.catalog_skill = self.catalog.root / "skills" / SKILL
        self.catalog_reviewer = self.catalog.root / "agents" / "reviewer.md"
        self.junction = self.repo / ".agents" / "skills" / SKILL
        self.hard_link = self.repo / ".agents" / "agents" / "reviewer.md"
        self.exclude = self.repo / ".git" / "info" / "exclude"

    def write_catalog(self):
        root = self.base / "catalog"
        skill = root / "skills" / SKILL
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("# Test-driven design\n", encoding="utf-8")
        (root / "agents").mkdir()
        (root / "agents" / "reviewer.md").write_text("# Reviewer\n", encoding="utf-8")
        modes = root / "modes"
        modes.mkdir()
        (modes / "mvp.toml").write_text(
            f'name = "MVP"\ndescription = "Default set."\nskills = ["{SKILL}/"]\nagents = ["reviewer.md"]\n',
            encoding="utf-8",
        )
        (modes / "hardening.toml").write_text(
            'name = "Hardening"\ndescription = "Review set."\nagents = ["reviewer.md"]\n',
            encoding="utf-8",
        )
        return scan_catalog(root)

    def git(self, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[bytes]:
        return subprocess.run(["git", "-C", str(cwd or self.repo), *args], check=True, capture_output=True)

    def commit_file(self, relative: str, content: str) -> None:
        path = self.repo.joinpath(*relative.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        self.git("add", "--", relative)
        self.git("commit", "--quiet", "-m", "fixture")

    def state_file(self) -> Path:
        return next(project_state_directory().glob("*.json"))

    def test_preview_and_apply_link_selected_entries_to_catalog(self) -> None:
        adopt_project(self.repo)
        plan = plan_project(self.repo, catalog=self.catalog)
        self.assertEqual(
            {(change.action, change.path) for change in plan},
            {("create", LINK_REVIEWER), ("create", LINK_SKILL), ("create", "Git info/exclude")},
        )
        result = apply_project(self.repo, catalog=self.catalog)
        self.assertIn(LINK_REVIEWER, result.changed)
        self.assertTrue(self.junction.is_junction())
        self.assertTrue(os.path.samefile(self.junction, self.catalog_skill))
        self.assertTrue(os.path.samefile(self.hard_link, self.catalog_reviewer))
        self.assertEqual(self.hard_link.read_text(encoding="utf-8"), "# Reviewer\n")
        self.assertIn(b"/" + LINK_REVIEWER.encode(), self.exclude.read_bytes())
        self.assertEqual(sum(row.startswith("ok") for row in status_project(self.repo)), 2)
        self.assertEqual(self.git("status", "--porcelain").stdout, b"")

    def test_hard_link_failure_raises_without_copying(self) -> None:
        adopt_project(self.repo)
        with patch("controlplane.engine.os.link", side_effect=OSError(18, "Invalid cross-device link")):
            with self.assertRaisesRegex(ControlPlaneError, "same drive"):
                apply_project(self.repo, catalog=self.catalog)
        self.assertFalse(os.path.lexists(self.hard_link))

    def test_apply_is_idempotent_and_preserves_existing_excludes(self) -> None:
        self.exclude.write_bytes(b"# keep this comment\n*.local\n")
        adopt_project(self.repo)
        apply_project(self.repo, catalog=self.catalog)
        second = apply_project(self.repo, catalog=self.catalog)
        self.assertFalse(second.changed)
        self.assertEqual(set(second.unchanged), {LINK_REVIEWER, LINK_SKILL})
        contents = self.exclude.read_bytes()
        self.assertTrue(contents.startswith(b"# keep this comment\n*.local\n"))
        self.assertEqual(contents.count(b"/" + LINK_REVIEWER.encode()), 1)

    def test_apply_refuses_a_plan_changed_after_preview(self) -> None:
        adopt_project(self.repo)
        expected = tuple(change.display() for change in plan_project(self.repo, catalog=self.catalog))
        set_mode(self.repo, "hardening", catalog=self.catalog)
        with self.assertRaisesRegex(ControlPlaneError, "plan changed since preview"):
            apply_project(self.repo, expected_plan=expected, catalog=self.catalog)
        self.assertFalse(os.path.lexists(self.hard_link))

    def test_tracked_collision_is_refused_without_modification(self) -> None:
        self.hard_link.parent.mkdir(parents=True)
        self.hard_link.write_text("repository-owned reviewer\n", encoding="utf-8")
        self.git("add", "--", LINK_REVIEWER)
        adopt_project(self.repo)
        with self.assertRaisesRegex(ControlPlaneError, "tracked by Git"):
            apply_project(self.repo, catalog=self.catalog)
        self.assertEqual(self.hard_link.read_text(encoding="utf-8"), "repository-owned reviewer\n")

    def test_path_tracked_in_head_is_not_recreated_after_staged_deletion(self) -> None:
        self.commit_file(LINK_REVIEWER, "committed reviewer\n")
        self.git("rm", "--quiet", "--", LINK_REVIEWER)
        adopt_project(self.repo)
        with self.assertRaisesRegex(ControlPlaneError, "tracked by Git"):
            apply_project(self.repo, catalog=self.catalog)
        self.assertFalse(os.path.lexists(self.hard_link))

    @unittest.skipUnless(os.name == "nt", "Windows tracked paths are case-insensitive")
    def test_differently_cased_head_path_is_not_recreated(self) -> None:
        relative = ".AGENTS/AGENTS/REVIEWER.MD"
        self.commit_file(relative, "committed reviewer\n")
        self.git("rm", "--quiet", "--", relative)
        adopt_project(self.repo)
        with self.assertRaisesRegex(ControlPlaneError, "tracked by Git"):
            apply_project(self.repo, catalog=self.catalog)
        self.assertFalse(os.path.lexists(self.hard_link))

    def test_unmanaged_file_at_target_is_a_conflict_not_overwritten(self) -> None:
        self.hard_link.parent.mkdir(parents=True)
        self.hard_link.write_text("my own file\n", encoding="utf-8")
        adopt_project(self.repo)
        with self.assertRaisesRegex(ControlPlaneError, "not engine-owned"):
            apply_project(self.repo, catalog=self.catalog)
        self.assertEqual(self.hard_link.read_text(encoding="utf-8"), "my own file\n")
        self.assertEqual(self.catalog_reviewer.read_text(encoding="utf-8"), "# Reviewer\n")

    def test_clean_removes_hard_link_and_keeps_catalog_file(self) -> None:
        adopt_project(self.repo)
        apply_project(self.repo, catalog=self.catalog)
        removed = clean_project(self.repo)
        self.assertIn(LINK_REVIEWER, removed)
        self.assertFalse(os.path.lexists(self.hard_link))
        self.assertEqual(self.catalog_reviewer.read_text(encoding="utf-8"), "# Reviewer\n")

    def test_clean_removes_junction_and_leaves_other_excludes(self) -> None:
        self.exclude.write_bytes(b"*.local\n")
        adopt_project(self.repo)
        apply_project(self.repo, catalog=self.catalog)
        removed = clean_project(self.repo)
        self.assertIn(LINK_SKILL, removed)
        self.assertFalse(os.path.lexists(self.junction))
        self.assertTrue((self.catalog_skill / "SKILL.md").is_file())
        self.assertEqual(self.exclude.read_bytes(), b"*.local\n")

    @unittest.skipUnless(os.name == "nt", "NTFS short-name aliases are Windows-specific")
    def test_junction_short_path_alias_is_idempotent_and_cleanable(self) -> None:
        buffer = ctypes.create_unicode_buffer(32768)
        get_short_path = ctypes.WinDLL("kernel32", use_last_error=True).GetShortPathNameW
        get_short_path.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
        get_short_path.restype = ctypes.c_uint32
        length = get_short_path(str(self.catalog_skill), buffer, len(buffer))
        if not length:
            self.skipTest("Windows did not provide an 8.3 path alias for the temporary catalog.")
        short_target = Path(buffer.value)
        if os.path.normcase(str(short_target)) == os.path.normcase(str(self.catalog_skill)):
            self.skipTest("8.3 aliases are disabled for the temporary catalog.")
        adopt_project(self.repo)
        apply_project(self.repo, catalog=self.catalog)
        self.junction.rmdir()
        _create_junction(self.junction, short_target)
        state_file = self.state_file()
        state = json.loads(state_file.read_text(encoding="utf-8"))
        state["owned_links"][LINK_SKILL] = str(short_target)
        state_file.write_text(json.dumps(state), encoding="utf-8")

        second = apply_project(self.repo, catalog=self.catalog)
        self.assertFalse(second.changed)
        self.assertIn(LINK_SKILL, second.unchanged)
        clean_project(self.repo)
        self.assertTrue((self.catalog_skill / "SKILL.md").is_file())
        self.assertFalse(os.path.lexists(self.junction))

    def test_clean_refuses_replaced_hard_link(self) -> None:
        adopt_project(self.repo)
        apply_project(self.repo, catalog=self.catalog)
        self.hard_link.unlink()
        self.hard_link.write_text("replacement\n", encoding="utf-8")
        with self.assertRaisesRegex(ControlPlaneError, "Refusing to remove changed"):
            clean_project(self.repo)
        self.assertEqual(self.hard_link.read_text(encoding="utf-8"), "replacement\n")

    @unittest.skipUnless(os.name == "nt", "NTFS junctions are Windows-specific")
    def test_clean_refuses_replaced_junction(self) -> None:
        adopt_project(self.repo)
        apply_project(self.repo, catalog=self.catalog)
        other = self.base / "other-source"
        other.mkdir()
        self.junction.rmdir()
        _create_junction(self.junction, other)
        with self.assertRaisesRegex(ControlPlaneError, "Refusing to remove changed"):
            clean_project(self.repo)
        self.assertTrue(os.path.lexists(self.junction))
        self.assertTrue(other.is_dir())

    def test_non_repository_is_rejected(self) -> None:
        with self.assertRaisesRegex(ControlPlaneError, "not inside a Git repository"):
            adopt_project(self.base)

    def test_set_mode_rejects_unknown_mode(self) -> None:
        adopt_project(self.repo)
        with self.assertRaisesRegex(ControlPlaneError, "Unknown mode"):
            set_mode(self.repo, "missing-mode", catalog=self.catalog)

    def test_clone_refuses_credentials_in_url_without_saving_them(self) -> None:
        self.commit_file("seed.txt", "fixture\n")
        for index, query in enumerate(("sig=fixture-sas", "Signature=fixture-signature", "token=fixture-token")):
            destination = self.base / f"credential-clone-{index}"
            with self.subTest(query=query), self.assertRaisesRegex(ControlPlaneError, "query strings"):
                clone_project(f"{self.repo.as_uri()}?{query}", destination)
            self.assertFalse(destination.exists())
        with self.assertRaisesRegex(ControlPlaneError, "query strings"):
            clone_project("https://fixture-user:fixture-secret@example.invalid/repository.git", self.base / "userinfo-clone")
        self.assertFalse((self.base / "userinfo-clone").exists())

        safe_destination = self.base / "safe-clone"
        clone_project(str(self.repo), safe_destination)
        remote_url = self.git("config", "--get", "remote.origin.url", cwd=safe_destination).stdout.decode("utf-8")
        self.assertNotRegex(remote_url.casefold(), r"(sig|signature|token|password)=")

    def test_clean_preserves_shared_exclude_entries_for_another_worktree(self) -> None:
        self.commit_file("seed.txt", "fixture\n")
        linked = self.base / "linked-worktree"
        self.git("worktree", "add", "--quiet", "--detach", str(linked), "HEAD")
        adopt_project(self.repo)
        adopt_project(linked)
        apply_project(self.repo, catalog=self.catalog)
        apply_project(linked, catalog=self.catalog)
        first_exclude = Path(
            self.git("rev-parse", "--path-format=absolute", "--git-path", "info/exclude").stdout.decode("utf-8").strip()
        )
        second_exclude = Path(
            self.git("rev-parse", "--path-format=absolute", "--git-path", "info/exclude", cwd=linked)
            .stdout.decode("utf-8")
            .strip()
        )
        self.assertEqual(os.path.normcase(first_exclude), os.path.normcase(second_exclude))

        clean_project(self.repo)
        expected_entry = b"/" + LINK_REVIEWER.encode()
        self.assertIn(expected_entry, first_exclude.read_bytes())
        self.assertEqual(self.git("status", "--porcelain", "--untracked-files=all", cwd=linked).stdout, b"")
        clean_project(linked)
        self.assertNotIn(expected_entry, first_exclude.read_bytes())

    def test_malformed_state_collection_shapes_raise_control_plane_error(self) -> None:
        adopt_project(self.repo)
        state_file = self.state_file()
        baseline = json.loads(state_file.read_text(encoding="utf-8"))
        malformed = {
            "mode": 3,
            "overrides": [],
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

    def test_state_version_two_round_trip(self) -> None:
        adopt_project(self.repo)
        set_mode(self.repo, "hardening", catalog=self.catalog)
        save_project_overrides(self.repo, "mvp", {("agents", "reviewer.md"): False}, catalog=self.catalog)
        state = adopt_project(self.repo)
        self.assertEqual(state.mode, "hardening")
        self.assertEqual(state.overrides, {"mvp": {"agents:reviewer.md": False}})
        self.assertEqual(json.loads(self.state_file().read_text(encoding="utf-8"))["version"], 2)

    def test_old_version_state_is_discarded(self) -> None:
        adopt_project(self.repo)
        self.state_file().write_text(
            json.dumps({"version": 1, "repo_root": str(self.repo), "mode": "hardening", "stacks": ["python"]}),
            encoding="utf-8",
        )
        state = adopt_project(self.repo)
        self.assertEqual(state.mode, "mvp")
        self.assertEqual(state.owned_links, {})
        self.assertTrue(status_project(self.repo))

    def test_desired_links_cover_directory_and_file_entries_and_honour_overrides(self) -> None:
        state = adopt_project(self.repo)
        expected = {LINK_SKILL: self.catalog_skill, LINK_REVIEWER: self.catalog_reviewer}
        self.assertEqual(desired_links(state, self.catalog), expected)
        save_project_overrides(self.repo, "mvp", {("agents", "reviewer.md"): False}, catalog=self.catalog)
        self.assertEqual(
            desired_links(adopt_project(self.repo), self.catalog),
            {LINK_SKILL: self.catalog_skill},
        )

    def test_overrides_are_isolated_per_project_and_mode(self) -> None:
        other = self.base / "repo-two"
        subprocess.run(["git", "init", "--quiet", str(other)], check=True)
        adopt_project(self.repo)
        adopt_project(other)
        save_project_overrides(self.repo, "mvp", {("agents", "reviewer.md"): False}, catalog=self.catalog)
        self.assertEqual(get_project_overrides(self.repo, "mvp"), {("agents", "reviewer.md"): False})
        self.assertEqual(get_project_overrides(self.repo, "hardening"), {})
        self.assertEqual(get_project_overrides(other, "mvp"), {})
        save_project_overrides(self.repo, "mvp", {}, catalog=self.catalog)
        self.assertEqual(get_project_overrides(self.repo, "mvp"), {})

    def test_deselected_entry_is_removed_on_apply(self) -> None:
        adopt_project(self.repo)
        apply_project(self.repo, catalog=self.catalog)
        save_project_overrides(self.repo, "mvp", {("agents", "reviewer.md"): False}, catalog=self.catalog)
        self.assertIn(("remove", LINK_REVIEWER), {(c.action, c.path) for c in plan_project(self.repo, catalog=self.catalog)})
        result = apply_project(self.repo, catalog=self.catalog)
        self.assertIn(LINK_REVIEWER, result.changed)
        self.assertFalse(os.path.lexists(self.hard_link))
        self.assertTrue(self.junction.is_junction())
        self.assertTrue(self.catalog_reviewer.is_file())
        self.assertNotIn(b"/" + LINK_REVIEWER.encode(), self.exclude.read_bytes())
        self.assertFalse(self.hard_link.parent.exists())

    def test_apply_removes_empty_sections_and_preserves_local_content(self) -> None:
        adopt_project(self.repo)
        apply_project(self.repo, catalog=self.catalog)
        stale = self.repo / ".claude" / "skills"
        stale.mkdir(parents=True)
        local = self.repo / ".agents" / "skills" / "local.md"
        local.write_text("local", encoding="utf-8")
        set_mode(self.repo, "hardening", catalog=self.catalog)
        plan = plan_project(self.repo, catalog=self.catalog)
        self.assertIn(("remove", ".claude/skills"), {(change.action, change.path) for change in plan})
        apply_project(self.repo, catalog=self.catalog)
        self.assertFalse(stale.parent.exists())
        self.assertTrue(local.is_file())
        self.assertFalse(self.junction.exists())
        self.assertTrue(self.hard_link.exists())
        self.assertFalse(apply_project(self.repo, catalog=self.catalog).changed)

    def test_clean_removes_empty_provider_root(self) -> None:
        adopt_project(self.repo)
        apply_project(self.repo, catalog=self.catalog)
        clean_project(self.repo)
        self.assertFalse((self.repo / ".agents").exists())
        self.assertTrue(self.catalog_skill.is_dir())

    def native_catalog(self):
        root = self.catalog.root
        mcp = root / "mcp"
        mcp.mkdir()
        (mcp / "docs.json").write_text(json.dumps({
            "type": "streamable-http", "url": "https://example.invalid/mcp",
        }), encoding="utf-8")
        (mcp / "browser.json").write_text(json.dumps({
            "type": "stdio", "command": "npx", "args": ["example-mcp"],
        }), encoding="utf-8")
        plugin = root / "plugins" / "browser-tools"
        (plugin / ".claude-plugin").mkdir(parents=True)
        manifest = json.dumps({"name": "browser-tools", "version": "1.0.0"})
        (plugin / "plugin.json").write_text(manifest, encoding="utf-8")
        (plugin / ".claude-plugin" / "plugin.json").write_text(manifest, encoding="utf-8")
        instructions = root / "instructions"
        instructions.mkdir()
        (instructions / "mvp.instructions.md").write_text("# MVP\n", encoding="utf-8")
        (root / "modes" / "native.toml").write_text(
            'name = "Native"\nguidance = "Build the essential flow."\n'
            'instructions = ["mvp.instructions.md"]\nmcp = ["docs.json", "browser.json"]\n'
            'plugins = ["browser-tools/"]\n', encoding="utf-8",
        )
        return scan_catalog(root)

    def test_native_mcp_and_plugin_apply_update_and_clean(self) -> None:
        catalog = self.native_catalog()
        adopt_project(self.repo)
        set_mode(self.repo, "native", catalog=catalog)
        set_providers(self.repo, ["standard", "claude"])
        codex_config = self.repo / ".codex" / "config.toml"
        claude_mcp = self.repo / ".mcp.json"
        marketplace = self.repo / ".agents" / "plugins" / "marketplace.json"
        plan = plan_project(self.repo, catalog=catalog)
        self.assertIn(("create", ".codex/config.toml"), {(change.action, change.path) for change in plan})
        apply_project(self.repo, catalog=catalog)
        config = tomllib.loads(codex_config.read_text(encoding="utf-8"))
        self.assertIn("Build the essential flow.", config["developer_instructions"])
        self.assertIn(".agents/instructions/mvp.instructions.md", config["developer_instructions"])
        self.assertEqual(config["mcp_servers"]["docs"]["url"], "https://example.invalid/mcp")
        self.assertEqual(config["mcp_servers"]["browser"]["args"], ["example-mcp"])
        self.assertTrue(config["plugins"]["browser-tools@da-control-plane"]["enabled"])
        self.assertEqual(json.loads(claude_mcp.read_text())["mcpServers"]["docs"]["type"], "http")
        self.assertEqual(json.loads(marketplace.read_text())["plugins"][0]["source"]["path"], "./.agents/plugins/browser-tools")
        self.assertTrue((self.repo / ".claude/skills/browser-tools").is_junction())
        self.assertEqual(self.git("status", "--porcelain").stdout, b"")
        self.assertFalse(apply_project(self.repo, catalog=catalog).changed)

        save_project_overrides(self.repo, "native", {("mcp", "docs.json"): False}, catalog=catalog)
        update = apply_project(self.repo, catalog=catalog)
        self.assertIn(".codex/config.toml", update.changed)
        self.assertNotIn("docs", tomllib.loads(codex_config.read_text())["mcp_servers"])
        self.assertNotIn("docs", json.loads(claude_mcp.read_text())["mcpServers"])
        clean_project(self.repo)
        self.assertFalse(codex_config.exists())
        self.assertFalse(claude_mcp.exists())
        self.assertFalse(marketplace.exists())
        self.assertFalse((self.repo / ".agents").exists())
        self.assertFalse((self.repo / ".claude").exists())
        self.assertTrue((catalog.root / "plugins/browser-tools/plugin.json").is_file())
        self.assertNotIn(b"/.codex/config.toml", self.exclude.read_bytes())

    def test_native_config_conflicts_preserve_user_files(self) -> None:
        catalog = self.native_catalog()
        adopt_project(self.repo)
        set_mode(self.repo, "native", catalog=catalog)
        path = self.repo / ".codex/config.toml"
        path.parent.mkdir()
        path.write_text('model = "custom"\n', encoding="utf-8")
        with self.assertRaisesRegex(ControlPlaneError, "configuration already exists"):
            apply_project(self.repo, catalog=catalog)
        self.assertEqual(path.read_text(encoding="utf-8"), 'model = "custom"\n')
        self.assertFalse((self.repo / ".agents/plugins/browser-tools").exists())
        path.unlink()
        apply_project(self.repo, catalog=catalog)
        path.write_text('model = "external"\n', encoding="utf-8")
        with self.assertRaisesRegex(ControlPlaneError, "configuration was changed"):
            clean_project(self.repo)
        self.assertEqual(path.read_text(encoding="utf-8"), 'model = "external"\n')
        self.assertTrue((self.repo / ".agents/plugins/browser-tools").is_junction())


if __name__ == "__main__":
    unittest.main()
