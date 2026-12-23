#!/usr/bin/env python3
"""Safely install and update skills from a file of `npx skills add` commands."""

from __future__ import annotations

import argparse
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

TARGET_AGENTS = ("codex", "github-copilot", "opencode", "claude-code")
AGENT_SKILLS_DIRS = {
    "codex": Path.home() / ".codex" / "skills",
    "github-copilot": Path.home() / ".copilot" / "skills",
    "opencode": Path.home() / ".config" / "opencode" / "skills",
    "claude-code": Path.home() / ".claude" / "skills",
}


def parse_add_command(line: str, line_number: int) -> list[str]:
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return []
    if any(token in stripped for token in (";", "&&", "||", "|", ">", "<", "$(", "`", "\\\n")):
        raise ValueError(f"line {line_number}: shell operators and continuations are not allowed")

    try:
        tokens = shlex.split(stripped, posix=True)
    except ValueError as exc:
        raise ValueError(f"line {line_number}: invalid quoting: {exc}") from exc

    if len(tokens) < 4 or tokens[:3] != ["npx", "skills", "add"]:
        raise ValueError(f"line {line_number}: expected an `npx skills add ...` command")
    return tokens


def normalize_command(tokens: list[str]) -> list[str]:
    normalized = list(tokens)
    if "--global" not in normalized and "-g" not in normalized:
        normalized.append("--global")
    targets_all_agents = "--all" in normalized or any(
        token in ("--agent=*", "-a=*") for token in normalized
    )
    if not targets_all_agents:
        for agent in TARGET_AGENTS:
            if agent not in normalized:
                normalized.extend(["--agent", agent])
    if "--yes" not in normalized and "-y" not in normalized:
        normalized.append("--yes")
    if "--copy" in normalized:
        raise ValueError("the --copy option is not allowed; symlink installation is required")
    return normalized


def run(command: list[str]) -> int:
    print("$ " + shlex.join(command))
    result = subprocess.run(command, check=False)
    return result.returncode


def report_link_status(agent: str, skills_dir: Path) -> None:
    if not skills_dir.exists():
        print(f"Symlink check ({agent}): {skills_dir} does not exist")
        return
    real_entries = [
        entry.name
        for entry in skills_dir.iterdir()
        if entry.is_dir() and not entry.is_symlink()
    ]
    if real_entries:
        print(
            f"Symlink check ({agent}): real directories were preserved (not replaced): "
            + ", ".join(sorted(real_entries))
        )
    else:
        print(f"Symlink check ({agent}): no conflicting real skill directories found")


def npx_command(*arguments: str) -> list[str]:
    executable_name = "npx.cmd" if os.name == "nt" else "npx"
    executable = shutil.which(executable_name)
    if executable is None:
        raise RuntimeError("npx was not found on PATH")
    return [executable, *arguments]


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Install/update global skills for Codex, GitHub Copilot, OpenCode, "
            "and Claude Code from npx skills add commands."
        )
    )
    parser.add_argument("commands_file", type=Path)
    args = parser.parse_args()

    if not args.commands_file.is_file():
        print(f"error: file not found: {args.commands_file}", file=sys.stderr)
        return 2

    commands: list[list[str]] = []
    errors: list[str] = []
    for line_number, line in enumerate(
        args.commands_file.read_text(encoding="utf-8").splitlines(), start=1
    ):
        try:
            tokens = parse_add_command(line, line_number)
            if tokens:
                commands.append(normalize_command(tokens))
        except ValueError as exc:
            errors.append(str(exc))

    if not commands:
        errors.append("no valid `npx skills add` commands found")

    failures = 0
    for command in commands:
        if run([*npx_command(), *command[1:]]) != 0:
            failures += 1

    update_command = npx_command("skills", "update", "--global", "--yes")
    if run(update_command) != 0:
        failures += 1

    for agent in TARGET_AGENTS:
        print(f"\nGlobal skills for {agent}:")
        listing = subprocess.run(
            npx_command("skills", "ls", "--global", "--agent", agent),
            check=False,
        )
        if listing.returncode != 0:
            failures += 1
        report_link_status(agent, AGENT_SKILLS_DIRS[agent])

    if errors:
        print("\nInput errors:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        failures += len(errors)

    print(
        f"\nSummary: {len(commands)} source command(s), "
        f"{failures} failure(s). Symlink mode was preserved (no --copy)."
    )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
