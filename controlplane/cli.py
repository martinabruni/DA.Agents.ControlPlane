import argparse
import subprocess
import sys
from pathlib import Path

from .catalog import PROVIDER_FOLDERS, CatalogError, Key, scan_catalog
from .engine import (
    ControlPlaneError,
    adopt_project,
    apply_project,
    clean_project,
    clone_project,
    create_project,
    plan_project,
    save_project_overrides,
    set_mode,
    set_providers,
    status_project,
)
from .skill_updates import skill_sources, update_skills

RESTART_EXIT_CODE = 75


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="controlplane",
        description="Preview and safely apply local AI-agent project configuration.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    repo = commands.add_parser("repo", help="Adopt, clone or create a Git repository.")
    repo_commands = repo.add_subparsers(dest="repo_command", required=True)
    adopt = repo_commands.add_parser("adopt", help="Create local control-plane state for a Git repository.")
    adopt.add_argument("path")
    clone = repo_commands.add_parser("clone", help="Clone a repository URL, then adopt it.")
    clone.add_argument("url", help="Git URL; it is not saved in local state.")
    clone.add_argument("destination")
    create = repo_commands.add_parser("create", help="Create a new local Git repository, then adopt it.")
    create.add_argument("parent")
    create.add_argument("name", help="Single folder name; the folder must not exist yet.")

    profile = commands.add_parser("profile", help="Set the mode and project overrides of a repository.")
    profile_commands = profile.add_subparsers(dest="profile_command", required=True)
    configure = profile_commands.add_parser(
        "configure",
        help="Set the mode and replace this project's overrides for it.",
    )
    configure.add_argument("path")
    configure.add_argument("--mode", help="Mode id; defaults to the repository's current mode.")
    configure.add_argument("--providers", nargs="+", choices=tuple(PROVIDER_FOLDERS),
                           help="Enabled providers; defaults to the repository's current selection.")
    configure.add_argument(
        "--include",
        nargs="+",
        action="extend",
        metavar="section:name",
        help="Entries to add to the mode default, for example agents:reviewer.md.",
    )
    configure.add_argument(
        "--exclude",
        nargs="+",
        action="extend",
        metavar="section:name",
        help="Entries to remove from the mode default.",
    )

    commands.add_parser("catalog", help="List catalog sections, entries and modes.")
    update = commands.add_parser("update-skills", help="Refresh registered catalog skills via npx skills.")
    update.add_argument("names", nargs="*", help="Skill names; defaults to all registered sources.")
    update.add_argument("--list", action="store_true", help="List registered skill sources without downloading.")

    for name, help_text in (
        ("preview", "Show planned project changes without applying them."),
        ("apply", "Apply the current plan after showing it."),
        ("status", "Report owned files and links."),
        ("clean", "Remove only verified engine-owned files and links."),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("path")
        if name in ("apply", "clean"):
            command.add_argument("--yes", action="store_true", help="Confirm this explicit operation without a prompt.")

    tui = commands.add_parser("tui", help="Launch the keyboard- and mouse-driven Textual interface.")
    tui.add_argument("--session", action="store_true", help=argparse.SUPPRESS)
    return parser


def _confirm(action: str, yes: bool) -> bool:
    if yes:
        return True
    if not sys.stdin.isatty():
        print(f"Confirmation required. Re-run with --yes to {action}.", file=sys.stderr)
        return False
    answer = input(f"{action.capitalize()}? Type 'yes' to confirm: ").strip().lower()
    return answer == "yes"


def _show_catalog() -> None:
    catalog = scan_catalog()
    for section, entries in catalog.sections.items():
        print(f"{section}:")
        for entry in entries:
            print(f"  {entry.name}{'/' if entry.is_dir else ''}")
        if not entries:
            print("  (empty)")
    print("modes:")
    for mode in catalog.modes:
        print(f"  {mode.id:14} {mode.name} - {mode.description}")
    if not catalog.modes:
        print("  (none)")


def _parse_selection(text: str) -> Key:
    section, separator, name = text.partition(":")
    if not separator or not section.strip() or not name.strip():
        raise ControlPlaneError(f"Selections must use section:name, got {text!r}.")
    return section.strip(), name.strip()


def _project_overrides(include: list[str] | None, exclude: list[str] | None) -> dict[Key, bool]:
    overrides: dict[Key, bool] = {}
    for text in include or []:
        overrides[_parse_selection(text)] = True
    for text in exclude or []:
        key = _parse_selection(text)
        if key in overrides:
            raise ControlPlaneError(f"{text} is both included and excluded.")
        overrides[key] = False
    return overrides


def main(argv: list[str] | None = None) -> int:
    if sys.version_info < (3, 14):
        print("Python 3.14 or newer is required.", file=sys.stderr)
        return 2
    args = _parser().parse_args(argv)
    try:
        if args.command == "repo":
            if args.repo_command == "adopt":
                state = adopt_project(args.path)
            elif args.repo_command == "clone":
                state = clone_project(args.url, args.destination)
            else:
                state = create_project(args.parent, args.name)
            print(f"Adopted project: {state.repo_root}")
        elif args.command == "profile":
            overrides = _project_overrides(args.include, args.exclude)
            mode_id = args.mode or adopt_project(args.path).mode
            set_mode(args.path, mode_id)
            state = save_project_overrides(args.path, mode_id, overrides)
            if args.providers is not None:
                state = set_providers(args.path, list(dict.fromkeys(args.providers)))
            print(f"Saved profile for {state.repo_root}: mode {mode_id}")
        elif args.command == "catalog":
            _show_catalog()
        elif args.command == "update-skills":
            if args.list:
                for name, source in sorted(skill_sources().items()):
                    print(f"{name}: {source}")
            else:
                updated = update_skills(args.names)
                print("Updated catalog skills: " + (", ".join(updated) or "none"))
        elif args.command == "preview":
            plan = plan_project(args.path)
            if not plan:
                print("No changes planned.")
            for item in plan:
                print(item.display())
        elif args.command == "apply":
            plan = plan_project(args.path)
            for item in plan:
                print(item.display())
            if not any(item.action != "unchanged" for item in plan):
                print("No changes needed.")
                return 0
            if not _confirm("apply the planned changes", args.yes):
                print("Apply cancelled.")
                return 1
            expected_plan = tuple(item.display() for item in plan)
            result = apply_project(args.path, expected_plan=expected_plan)
            print("Changed: " + (", ".join(result.changed) or "none"))
            if result.unchanged:
                print("Already correct: " + ", ".join(result.unchanged))
        elif args.command == "status":
            print("\n".join(status_project(args.path)))
        elif args.command == "clean":
            if not _confirm("remove verified engine-owned outputs", args.yes):
                print("Cleanup cancelled.")
                return 1
            changed = clean_project(args.path)
            print("Removed: " + (", ".join(changed) or "none"))
        elif args.command == "tui":
            if not args.session:
                while True:
                    result = subprocess.run([sys.executable, "-m", "controlplane", "tui", "--session"], check=False)
                    if result.returncode != RESTART_EXIT_CODE:
                        return result.returncode
            try:
                from .tui import run
            except ModuleNotFoundError as exc:
                ui_dependencies = {
                    "textual",
                    "markdown_it",
                    "mdit_py_plugins",
                    "platformdirs",
                    "pygments",
                    "rich",
                    "typing_extensions",
                    "linkify_it",
                    "mdurl",
                }
                if exc.name in ui_dependencies:
                    raise ControlPlaneError(
                        "Textual dependencies are not installed. Follow the hash-locked setup in README.md."
                    ) from exc
                raise

            return RESTART_EXIT_CODE if run() else 0
        return 0
    except (ControlPlaneError, CatalogError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
