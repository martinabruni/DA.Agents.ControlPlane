import argparse
import sys
from pathlib import Path

from .catalog import ITEM_KINDS, CatalogError, load_catalog, list_skills
from .engine import (
    ControlPlaneError,
    adopt_project,
    apply_project,
    clean_project,
    clone_project,
    configure_project,
    import_skill,
    plan_project,
    status_project,
)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="controlplane",
        description="Preview and safely apply local AI-agent project configuration.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    repo = commands.add_parser("repo", help="Adopt an existing repository or clone one.")
    repo_commands = repo.add_subparsers(dest="repo_command", required=True)
    adopt = repo_commands.add_parser("adopt", help="Create local control-plane state for a Git repository.")
    adopt.add_argument("path")
    clone = repo_commands.add_parser("clone", help="Clone a repository URL, then adopt it.")
    clone.add_argument("url", help="Git URL; it is not saved in local state.")
    clone.add_argument("destination")

    profile = commands.add_parser("profile", help="Read or update machine-local project selections.")
    profile_commands = profile.add_subparsers(dest="profile_command", required=True)
    show = profile_commands.add_parser("show", help="Show the local selections for a repository.")
    show.add_argument("path")
    configure = profile_commands.add_parser("configure", help="Set project mode, stacks, clients, and explicit selections.")
    configure.add_argument("path")
    configure.add_argument("--mode")
    configure.add_argument("--stack", action="append", dest="stacks")
    configure.add_argument("--client", action="append", dest="clients")
    configure.add_argument("--include", action="append")
    configure.add_argument("--exclude", action="append")

    catalog = commands.add_parser("catalog", help="List built-in catalog entries and local skills.")
    catalog.set_defaults()

    skill = commands.add_parser("skills", help="Import a skill into the neutral local store.")
    skill_commands = skill.add_subparsers(dest="skill_command", required=True)
    skill_import = skill_commands.add_parser("import", help="Copy a chosen skill directory into the neutral store.")
    skill_import.add_argument("name")
    skill_import.add_argument("source_directory")

    for name, help_text in (
        ("preview", "Show planned project changes without applying them."),
        ("apply", "Apply the current plan after showing it."),
        ("status", "Report owned files and skill junctions."),
        ("clean", "Remove only verified engine-owned files and links."),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("path")
        if name in ("apply", "clean"):
            command.add_argument("--yes", action="store_true", help="Confirm this explicit operation without a prompt.")

    commands.add_parser("tui", help="Launch the keyboard- and mouse-driven Textual interface.")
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
    catalog = load_catalog()
    for kind in ITEM_KINDS:
        print(f"{kind}:")
        for item in sorted(catalog[kind].values(), key=lambda value: value.id):
            print(f"  {item.id:14} {item.name} - {item.description}")
    skills = list_skills()
    print("skills:")
    for item_id in skills:
        print(f"  {item_id}")
    if not skills:
        print("  (empty; import a skill before selecting it)")


def _show_profile(path: str) -> None:
    state = adopt_project(path)
    print(f"Project: {state.repo_root}")
    print(f"Mode: {state.mode}")
    print(f"Stack modules: {', '.join(state.stacks) or 'none'}")
    print(f"Target clients: {', '.join(state.clients) or 'none'}")
    for category in ("skills", "instructions", "agents"):
        print(f"Included {category}: {', '.join(state.include[category]) or 'none'}")
        print(f"Excluded {category}: {', '.join(state.exclude[category]) or 'none'}")


def main(argv: list[str] | None = None) -> int:
    if sys.version_info < (3, 14):
        print("Python 3.14 or newer is required.", file=sys.stderr)
        return 2
    args = _parser().parse_args(argv)
    try:
        if args.command == "repo":
            state = adopt_project(args.path) if args.repo_command == "adopt" else clone_project(args.url, args.destination)
            print(f"Adopted project: {state.repo_root}")
        elif args.command == "profile":
            if args.profile_command == "show":
                _show_profile(args.path)
            else:
                state = configure_project(
                    args.path,
                    mode=args.mode,
                    stacks=args.stacks,
                    clients=args.clients,
                    include=args.include,
                    exclude=args.exclude,
                )
                print(f"Saved local selections for {state.repo_root}")
        elif args.command == "catalog":
            _show_catalog()
        elif args.command == "skills":
            location = import_skill(args.name, args.source_directory)
            print(f"Imported skill into the neutral store: {location}")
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

            run()
        return 0
    except (ControlPlaneError, CatalogError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
