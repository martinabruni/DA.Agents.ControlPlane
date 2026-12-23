"""Fetch catalog skills into an isolated project before replacing catalog entries."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import tomllib

from .catalog import CATALOG_DIRECTORY
from .engine import ControlPlaneError, _assert_no_reparse_components, _assert_plain_tree


def skill_sources(root: Path = CATALOG_DIRECTORY) -> dict[str, str]:
    manifest = root / "skill-sources.toml"
    try:
        sources = tomllib.loads(manifest.read_text(encoding="utf-8"))["skills"]
    except (OSError, UnicodeError, KeyError, tomllib.TOMLDecodeError) as exc:
        raise ControlPlaneError(f"Cannot read skill sources: {manifest}") from exc
    if not isinstance(sources, dict) or any(
        not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name)
        or not isinstance(source, str)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*", source)
        for name, source in sources.items()
    ):
        raise ControlPlaneError("Invalid skill source manifest; use skill-name = 'owner/repo'.")
    return sources


def update_skills(names: list[str], *, root: Path = CATALOG_DIRECTORY) -> tuple[str, ...]:
    sources = skill_sources(root)
    selected = sorted(set(names or sources))
    unknown = [name for name in selected if name not in sources]
    if unknown:
        raise ControlPlaneError("No registered source for: " + ", ".join(unknown))
    if not selected:
        return ()

    npx = shutil.which("npx.cmd" if os.name == "nt" else "npx")
    if npx is None:
        raise ControlPlaneError("npx was not found. Install Node.js and npm first.")
    catalog_skills = root / "skills"
    _assert_no_reparse_components(catalog_skills)
    groups: dict[str, list[str]] = defaultdict(list)
    for name in selected:
        target = catalog_skills / name
        _assert_no_reparse_components(target)
        if not target.is_dir():
            raise ControlPlaneError(f"Catalog skill directory not found: {name}")
        _assert_plain_tree(target)
        groups[sources[name]].append(name)

    # Keep both the downloads and backups on the catalog volume for directory renames.
    staging = Path(tempfile.mkdtemp(prefix=".skill-update-", dir=root))
    backups = staging / "backups"
    backups.mkdir()
    lock = root / ".skill-update.lock"
    locked = False
    replaced: list[str] = []
    committed = False
    try:
        try:
            lock.mkdir()
        except FileExistsError as exc:
            raise ControlPlaneError(f"Another catalog update holds {lock}.") from exc
        locked = True
        project = staging / "project"
        project.mkdir()
        for source, skills in groups.items():
            result = subprocess.run(
                [npx, "--yes", "skills@latest", "add", source, "--skill", *skills,
                 "--project", "--agent", "codex", "--copy", "--yes", "--no-config", "--no-gitignore"],
                cwd=project,
                check=False,
            )
            if result.returncode:
                raise ControlPlaneError(f"Skill download failed for {source} (exit {result.returncode}).")

        downloaded = project / ".agents" / "skills"
        for name in selected:
            incoming = downloaded / name
            _assert_no_reparse_components(incoming)
            _assert_plain_tree(incoming)
            if not (incoming / "SKILL.md").is_file():
                raise ControlPlaneError(f"Downloaded skill is missing SKILL.md: {name}")

        for name in selected:
            target = catalog_skills / name
            _assert_no_reparse_components(target)
            _assert_plain_tree(target)
            target.rename(backups / name)
            replaced.append(name)
            (downloaded / name).rename(target)
        committed = True
        return tuple(selected)
    except BaseException:
        try:
            for name in reversed(replaced):
                target = catalog_skills / name
                incoming = project / ".agents" / "skills" / name
                if target.exists() and not incoming.exists():
                    target.rename(incoming)
                (backups / name).rename(target)
        except OSError as exc:
            raise ControlPlaneError(f"Catalog rollback failed; original skills are backed up in {backups}.") from exc
        raise
    finally:
        # If rollback itself failed, retain the original directories for recovery.
        try:
            if committed or not any(backups.iterdir()):
                shutil.rmtree(staging)
        finally:
            if locked:
                lock.rmdir()
