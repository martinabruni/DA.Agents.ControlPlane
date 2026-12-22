from __future__ import annotations

from dataclasses import asdict, dataclass, field
import ctypes
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import tempfile
from typing import Any
from urllib.parse import urlsplit

from .catalog import CLIENTS, CatalogError, CatalogItem, load_catalog, list_skills, validate_identifier
from .paths import project_state_directory, skill_store


STATE_VERSION = 1
REPARSE_ATTRIBUTE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


class ControlPlaneError(RuntimeError):
    pass


@dataclass
class ProjectState:
    repo_root: str
    mode: str = "mvp"
    stacks: list[str] = field(default_factory=list)
    clients: list[str] = field(default_factory=lambda: ["copilot"])
    include: dict[str, list[str]] = field(default_factory=lambda: {"skills": [], "instructions": [], "agents": []})
    exclude: dict[str, list[str]] = field(default_factory=lambda: {"skills": [], "instructions": [], "agents": []})
    owned_outputs: dict[str, str] = field(default_factory=dict)
    owned_links: dict[str, str] = field(default_factory=dict)
    owned_excludes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {"version": STATE_VERSION, **asdict(self)}


@dataclass(frozen=True)
class PlannedChange:
    action: str
    path: str
    detail: str
    preview: str | None = None

    def display(self) -> str:
        header = f"{self.action:10} {self.path}  {self.detail}".rstrip()
        if not self.preview:
            return header
        lines = "\n".join(f"    {line}" for line in self.preview.rstrip("\n").splitlines())
        return f"{header}\n{lines}"


@dataclass(frozen=True)
class ApplyResult:
    changed: tuple[str, ...]
    unchanged: tuple[str, ...]


CLIENT_PATHS: dict[str, dict[str, str | None]] = {
    "copilot": {
        "skills": ".github/skills",
        "instructions": ".github/instructions/da-control-plane.instructions.md",
        "agents": ".github/agents/da-control-plane.agent.md",
    },
    "claude": {
        "skills": ".claude/skills",
        "instructions": ".claude/rules/da-control-plane.md",
        "agents": ".claude/agents/da-control-plane.md",
    },
    "cursor": {
        "skills": ".cursor/skills",
        "instructions": ".cursor/rules/da-control-plane.mdc",
        "agents": None,
    },
}


def _is_reparse(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & REPARSE_ATTRIBUTE)


def _assert_no_reparse_components(path: Path) -> None:
    absolute = Path(os.path.abspath(path))
    current = Path(absolute.anchor)
    for part in absolute.parts[1:]:
        current = current / part
        if os.path.lexists(current) and _is_reparse(current):
            raise ControlPlaneError(f"Refusing to follow an unmanaged link or reparse point: {current}")


def _git(args: list[str], cwd: Path, *, check: bool = True, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    for key in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_COMMON_DIR",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_CEILING_DIRECTORIES",
        "GIT_CONFIG_PARAMETERS",
        "GIT_CONFIG_COUNT",
        "GIT_PREFIX",
    ):
        environment.pop(key, None)
    if env is not None:
        environment.update(env)
    try:
        result = subprocess.run(
            ["git", "-C", str(cwd), *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            env=environment,
        )
    except FileNotFoundError as exc:
        raise ControlPlaneError("Git was not found. Install Git for Windows and retry.") from exc
    if check and result.returncode:
        command = args[0] if args else "command"
        raise ControlPlaneError(f"Git {command} failed with exit code {result.returncode}.")
    return result


def repository_root(path: str | Path) -> Path:
    candidate = Path(path).expanduser().absolute()
    if not os.path.lexists(candidate):
        raise ControlPlaneError("The selected project directory does not exist.")
    _assert_no_reparse_components(candidate)
    if not candidate.is_dir():
        raise ControlPlaneError("The selected project directory does not exist.")
    result = _git(["rev-parse", "--show-toplevel"], candidate, check=False)
    if result.returncode:
        raise ControlPlaneError("The selected directory is not inside a Git repository.")
    root = Path(result.stdout.strip()).absolute()
    _assert_no_reparse_components(root)
    return root


def _state_path(root: Path) -> Path:
    normalized = os.path.normcase(str(root))
    key = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
    return project_state_directory() / f"{key}.json"


def _serialize_state(state: ProjectState) -> bytes:
    return (json.dumps(state.to_dict(), indent=2, sort_keys=True) + "\n").encode("utf-8")


def _atomic_write(path: Path, content: bytes) -> None:
    _assert_no_reparse_components(path.parent)
    path.parent.mkdir(parents=True, exist_ok=True)
    _assert_no_reparse_components(path.parent)
    if os.path.lexists(path) and _is_reparse(path):
        raise ControlPlaneError(f"Refusing to replace a link or reparse point: {path.name}")
    descriptor, temporary_name = tempfile.mkstemp(prefix=".da-control-plane-", dir=path.parent)
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        try:
            temporary.unlink(missing_ok=True)
        except OSError as cleanup_error:
            raise ControlPlaneError(
                f"File write failed and temporary output remains: {temporary.name}"
            ) from cleanup_error
        raise


def _save_state(state: ProjectState) -> None:
    path = _state_path(Path(state.repo_root))
    _assert_no_reparse_components(path)
    content = _serialize_state(state)
    if path.exists() and path.read_bytes() == content:
        return
    _atomic_write(path, content)


def _load_state(root: Path, *, create: bool) -> ProjectState:
    path = _state_path(root)
    _assert_no_reparse_components(path)
    if not path.exists():
        state = ProjectState(repo_root=str(root))
        if create:
            _save_state(state)
        return state
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ControlPlaneError(f"Project state is unreadable: {path.name}") from exc
    if not isinstance(data, dict) or data.get("version") != STATE_VERSION:
        raise ControlPlaneError("Project state has an unsupported format version.")
    if not isinstance(data.get("repo_root"), str) or not isinstance(data.get("mode"), str):
        raise ControlPlaneError("Project state is incomplete or invalid.")
    for key in ("stacks", "clients", "owned_excludes"):
        value = data.get(key)
        if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
            raise ControlPlaneError("Project state is incomplete or invalid.")
    for key in ("include", "exclude"):
        value = data.get(key)
        if (
            not isinstance(value, dict)
            or set(value) != {"skills", "instructions", "agents"}
            or any(
                not isinstance(items, list) or any(not isinstance(item, str) for item in items)
                for items in value.values()
            )
        ):
            raise ControlPlaneError("Project state is incomplete or invalid.")
    for key in ("owned_outputs", "owned_links"):
        value = data.get(key)
        if not isinstance(value, dict) or not all(
            isinstance(path, str) and isinstance(item, str) for path, item in value.items()
        ):
            raise ControlPlaneError("Project state is incomplete or invalid.")
    try:
        state = ProjectState(
            repo_root=data["repo_root"],
            mode=data["mode"],
            stacks=list(data["stacks"]),
            clients=list(data["clients"]),
            include={key: list(value) for key, value in data["include"].items()},
            exclude={key: list(value) for key, value in data["exclude"].items()},
            owned_outputs=dict(data["owned_outputs"]),
            owned_links=dict(data["owned_links"]),
            owned_excludes=list(data["owned_excludes"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ControlPlaneError("Project state is incomplete or invalid.") from exc
    if os.path.normcase(state.repo_root) != os.path.normcase(str(root)):
        raise ControlPlaneError("Project state path does not match the selected repository.")
    _validate_ownership(state)
    return state


def _ensure_repo_state(path: str | Path) -> tuple[Path, ProjectState]:
    root = repository_root(path)
    return root, _load_state(root, create=False)


def adopt_project(path: str | Path) -> ProjectState:
    root = repository_root(path)
    state = _load_state(root, create=True)
    _validate_profile(state)
    return state


def clone_project(url: str, destination: str | Path) -> ProjectState:
    if not isinstance(url, str) or not url.strip():
        raise ControlPlaneError("A Git clone URL is required.")
    url = url.strip()
    try:
        parsed_url = urlsplit(url)
    except ValueError as exc:
        raise ControlPlaneError("The Git clone URL is invalid.") from exc
    if parsed_url.username is not None or parsed_url.password is not None or parsed_url.query or parsed_url.fragment:
        raise ControlPlaneError(
            "Credential-bearing URL components, query strings, and fragments are refused because Git may save "
            "them in repository metadata. "
            "Use Git Credential Manager or a credential-free SSH URL."
        )
    target = Path(destination).expanduser().absolute()
    if os.path.lexists(target):
        raise ControlPlaneError("The clone destination must not already exist.")
    _assert_no_reparse_components(target.parent)
    target.parent.mkdir(parents=True, exist_ok=True)
    _assert_no_reparse_components(target.parent)
    environment = os.environ.copy()
    environment["GIT_TERMINAL_PROMPT"] = "0"
    environment["GCM_INTERACTIVE"] = "Never"
    environment["GIT_ALLOW_PROTOCOL"] = "https:http:ssh:git:file"
    try:
        result = subprocess.run(
            ["git", "clone", "--", url, str(target)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            env=environment,
        )
    except FileNotFoundError as exc:
        raise ControlPlaneError("Git was not found. Install Git for Windows and retry.") from exc
    if result.returncode:
        raise ControlPlaneError(
            f"Git clone failed with exit code {result.returncode}; the URL was not saved."
        )
    return adopt_project(target)


def _validated_manifest_selection(state: ProjectState) -> tuple[dict[str, dict[str, CatalogItem]], dict[str, CatalogItem]]:
    try:
        catalog = load_catalog()
        skill_ids = list_skills()
    except CatalogError as exc:
        raise ControlPlaneError(f"Catalog error: {exc}") from exc
    if state.mode not in catalog["modes"]:
        raise ControlPlaneError(f"Unknown mode: {state.mode}")
    for stack in state.stacks:
        if stack not in catalog["stacks"]:
            raise ControlPlaneError(f"Unknown stack module: {stack}")
    if len(set(state.clients)) != len(state.clients) or any(client not in CLIENTS for client in state.clients):
        raise ControlPlaneError("Choose only supported target clients: copilot, claude, cursor.")
    groups = ("skills", "instructions", "agents")
    if set(state.include) != set(groups) or set(state.exclude) != set(groups):
        raise ControlPlaneError("Project selections contain an unsupported category.")
    for group in groups:
        ids = state.include[group] + state.exclude[group]
        if len(set(state.include[group])) != len(state.include[group]) or len(set(state.exclude[group])) != len(state.exclude[group]):
            raise ControlPlaneError(f"Duplicate selection in {group}.")
        for item_id in ids:
            try:
                validate_identifier(item_id)
            except CatalogError as exc:
                raise ControlPlaneError(str(exc)) from exc
    skills = {item_id: CatalogItem("skills", item_id, item_id, "", "") for item_id in skill_ids}
    for item_id in state.include["skills"] + state.exclude["skills"]:
        if item_id not in skills:
            raise ControlPlaneError(f"Skill is not present in the neutral store: {item_id}")
    for kind in ("instructions", "agents"):
        for item_id in state.include[kind] + state.exclude[kind]:
            if item_id not in catalog[kind]:
                raise ControlPlaneError(f"Unknown {kind[:-1]} catalog item: {item_id}")
    return catalog, skills


def _validate_profile(state: ProjectState) -> None:
    _validate_profile_shape(state)
    if len(set(state.stacks)) != len(state.stacks):
        raise ControlPlaneError("Duplicate stack modules are not allowed.")
    _validated_manifest_selection(state)


def _validate_profile_shape(state: ProjectState) -> None:
    if not isinstance(state.mode, str):
        raise ControlPlaneError("The selected mode is invalid.")
    if not isinstance(state.stacks, list) or any(not isinstance(item, str) for item in state.stacks):
        raise ControlPlaneError("Stack module selections must be a list of identifiers.")
    if not isinstance(state.clients, list) or any(not isinstance(item, str) for item in state.clients):
        raise ControlPlaneError("Target client selections must be a list of identifiers.")
    for selection in (state.include, state.exclude):
        if not isinstance(selection, dict) or set(selection) != {"skills", "instructions", "agents"}:
            raise ControlPlaneError("Project selections contain an unsupported category.")
        if any(
            not isinstance(items, list) or any(not isinstance(item, str) for item in items)
            for items in selection.values()
        ):
            raise ControlPlaneError("Project selections must be lists of identifiers.")


def _validate_ownership(state: ProjectState) -> None:
    if (
        not isinstance(state.owned_outputs, dict)
        or not all(isinstance(path, str) and isinstance(digest, str) for path, digest in state.owned_outputs.items())
        or not isinstance(state.owned_links, dict)
        or not all(isinstance(path, str) and isinstance(target, str) for path, target in state.owned_links.items())
        or not isinstance(state.owned_excludes, list)
        or not all(isinstance(entry, str) for entry in state.owned_excludes)
    ):
        raise ControlPlaneError("Project ownership records are invalid.")
    valid_outputs = {
        path
        for client in CLIENTS
        for path in (CLIENT_PATHS[client]["instructions"], CLIENT_PATHS[client]["agents"])
        if path is not None
    }
    valid_skill_paths: dict[str, str] = {}
    for client in CLIENTS:
        root = CLIENT_PATHS[client]["skills"]
        assert root is not None
        for relative in state.owned_links:
            prefix = root + "/"
            if relative.startswith(prefix):
                name = relative[len(prefix):]
                try:
                    validate_identifier(name)
                except CatalogError as exc:
                    raise ControlPlaneError("Project state contains an invalid owned skill path.") from exc
                valid_skill_paths[relative] = name
    if any(relative not in valid_outputs for relative in state.owned_outputs):
        raise ControlPlaneError("Project state contains an unsupported owned output path.")
    if any(
        not isinstance(digest, str)
        or len(digest) != 64
        or any(character not in "0123456789abcdef" for character in digest)
        for digest in state.owned_outputs.values()
    ):
        raise ControlPlaneError("Project state contains an invalid output fingerprint.")
    if set(state.owned_links) != set(valid_skill_paths):
        raise ControlPlaneError("Project state contains an unsupported owned skill junction.")
    for relative, name in valid_skill_paths.items():
        expected = _path_comparison_key(skill_store() / name)
        actual = _path_comparison_key(state.owned_links[relative])
        if actual != expected:
            raise ControlPlaneError("Project state contains a junction outside the neutral skill store.")
    allowed_excludes = {
        _exclude_line(relative)
        for relative in list(valid_outputs) + list(valid_skill_paths)
    }
    if any(entry not in allowed_excludes for entry in state.owned_excludes):
        raise ControlPlaneError("Project state contains an unsupported Git exclude entry.")


def configure_project(
    path: str | Path,
    *,
    mode: str | None = None,
    stacks: list[str] | None = None,
    clients: list[str] | None = None,
    include: list[str] | None = None,
    exclude: list[str] | None = None,
) -> ProjectState:
    root, state = _ensure_repo_state(path)
    if mode is not None:
        state.mode = mode
    if stacks is not None:
        state.stacks = stacks
    if clients is not None:
        state.clients = clients
    for specification, target in ((include, state.include), (exclude, state.exclude)):
        if specification is None:
            continue
        target.update({"skills": [], "instructions": [], "agents": []})
        for value in specification:
            try:
                category, item_id = value.split(":", 1)
                validate_identifier(item_id)
            except (ValueError, CatalogError) as exc:
                raise ControlPlaneError("Selections must use category:id, such as instructions:quality.") from exc
            if category not in target:
                raise ControlPlaneError("Selection category must be skills, instructions, or agents.")
            target[category].append(item_id)
    state.repo_root = str(root)
    _validate_profile(state)
    _save_state(state)
    return state


def _safe_repo_path(root: Path, relative: str, *, allow_leaf_reparse: bool = False) -> Path:
    pure = PurePosixPath(relative)
    if pure.is_absolute() or not pure.parts or any(part in ("", ".", "..") for part in pure.parts):
        raise ControlPlaneError("Unsafe generated path.")
    target = root.joinpath(*pure.parts)
    _assert_no_reparse_components(target.parent if allow_leaf_reparse else target)
    return target


def _tracked(root: Path, relative: str) -> bool:
    if os.name == "nt":
        wanted = os.path.normcase(relative.replace("/", os.sep)).casefold()
        indexed = _git(["ls-files", "-z"], root)
        if any(os.path.normcase(path.replace("/", os.sep)).casefold() == wanted for path in indexed.stdout.split("\0")):
            return True
        committed = _git(["ls-tree", "-r", "--name-only", "-z", "HEAD"], root, check=False)
        if committed.returncode not in (0, 128):
            raise ControlPlaneError(f"Git could not verify whether {relative} is committed.")
        return committed.returncode == 0 and any(
            os.path.normcase(path.replace("/", os.sep)).casefold() == wanted
            for path in committed.stdout.split("\0")
        )
    result = _git(["ls-files", "--error-unmatch", "--", relative], root, check=False)
    if result.returncode == 0:
        return True
    if result.returncode != 1:
        raise ControlPlaneError(f"Git could not verify whether {relative} is tracked.")
    committed = _git(["ls-tree", "-r", "--name-only", "HEAD", "--", relative], root, check=False)
    if committed.returncode not in (0, 128):
        raise ControlPlaneError(f"Git could not verify whether {relative} is committed.")
    return committed.returncode == 0 and bool(committed.stdout.strip())


def _render_instruction(client: str, sections: list[tuple[str, str]]) -> str:
    if client == "copilot":
        header = "---\napplyTo: \"**\"\n---\n\n"
    elif client == "cursor":
        header = "---\ndescription: Project working mode managed by DA Agents Control Plane\nglobs: \"**/*\"\nalwaysApply: true\n---\n\n"
    else:
        header = "# Project working mode\n\n"
    body = "\n\n".join(f"## {title}\n\n{content}" for title, content in sections)
    return header + body.rstrip() + "\n"


def _render_agent(client: str, items: list[CatalogItem]) -> str:
    body = "\n\n".join(f"## {item.name}\n\n{item.content}" for item in items)
    if client == "copilot":
        return "---\nname: da-control-plane\ndescription: Apply the selected local project guidance.\n---\n\n" + body.rstrip() + "\n"
    return "---\nname: da-control-plane\ndescription: Apply the selected local project guidance.\n---\n\n" + body.rstrip() + "\n"


def _desired_content(state: ProjectState) -> tuple[dict[str, bytes], dict[str, Path]]:
    catalog, _ = _validated_manifest_selection(state)
    selected_instructions = [
        catalog["instructions"][item_id]
        for item_id in state.include["instructions"]
        if item_id not in state.exclude["instructions"]
    ]
    selected_agents = [
        catalog["agents"][item_id]
        for item_id in state.include["agents"]
        if item_id not in state.exclude["agents"]
    ]
    selected_skills = [
        item_id for item_id in state.include["skills"] if item_id not in state.exclude["skills"]
    ]
    mode = catalog["modes"][state.mode]
    stack_items = [catalog["stacks"][item_id] for item_id in state.stacks]
    base_sections = [(mode.name, mode.content)] + [(item.name, item.content) for item in stack_items]
    output_files: dict[str, bytes] = {}
    output_links: dict[str, Path] = {}
    for client in state.clients:
        instruction_path = CLIENT_PATHS[client]["instructions"]
        if instruction_path:
            client_sections = base_sections + [
                (item.name, item.content)
                for item in selected_instructions
                if not item.targets or client in item.targets
            ]
            output_files[instruction_path] = _render_instruction(client, client_sections).encode("utf-8")
        agent_path = CLIENT_PATHS[client]["agents"]
        client_agents = [item for item in selected_agents if not item.targets or client in item.targets]
        if agent_path and client_agents:
            output_files[agent_path] = _render_agent(client, client_agents).encode("utf-8")
        skills_path = CLIENT_PATHS[client]["skills"]
        for item_id in selected_skills:
            assert skills_path is not None
            source = skill_store() / item_id
            _assert_skill_tree(source)
            output_links[f"{skills_path}/{item_id}"] = source
    return output_files, output_links


def _assert_skill_tree(source: Path) -> None:
    if _is_reparse(source) or not source.is_dir():
        raise ControlPlaneError("A selected skill is missing or is not a regular directory.")
    for current, directories, files in os.walk(source, followlinks=False):
        current_path = Path(current)
        if _is_reparse(current_path):
            raise ControlPlaneError("A skill contains a link or reparse point.")
        for name in directories + files:
            child = current_path / name
            if _is_reparse(child):
                raise ControlPlaneError("A skill contains a link or reparse point.")
    skill_file = source / "SKILL.md"
    if not skill_file.is_file():
        raise ControlPlaneError("Every imported skill must contain a SKILL.md file.")


def _exclude_path(root: Path) -> Path:
    result = _git(["rev-parse", "--path-format=absolute", "--git-path", "info/exclude"], root)
    path = Path(result.stdout.strip())
    _assert_no_reparse_components(path)
    return path


def _exclude_line(relative: str) -> str:
    return "/" + relative.replace("\\", "/")


def _exclude_content(original: bytes, entries: list[str], *, remove: bool = False) -> bytes:
    lines = original.splitlines(keepends=True)
    bare = [line.rstrip(b"\r\n") for line in lines]
    if remove:
        for entry in entries:
            encoded = entry.encode("ascii")
            for index, value in enumerate(bare):
                if value == encoded:
                    del lines[index]
                    del bare[index]
                    break
        return b"".join(lines)
    newline = b"\r\n" if b"\r\n" in original else b"\n"
    missing = [entry.encode("ascii") for entry in entries if entry.encode("ascii") not in bare]
    if not missing:
        return original
    result = original
    if result and not result.endswith((b"\n", b"\r")):
        result += newline
    for entry in missing:
        result += entry + newline
    return result


def _file_digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _strip_windows_path_prefix(value: str) -> str:
    if value.startswith("\\\\?\\UNC\\"):
        return "\\\\" + value[8:]
    if value.startswith("\\\\?\\"):
        return value[4:]
    if value.startswith("\\??\\"):
        return value[4:]
    return value


def _path_comparison_key(path: str | Path) -> str:
    value = os.fspath(path)
    if os.name != "nt":
        return os.path.normcase(os.path.normpath(value))
    absolute = Path(os.path.abspath(_strip_windows_path_prefix(value)))
    _assert_no_reparse_components(absolute)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    get_long_path = kernel.GetLongPathNameW
    get_long_path.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32]
    get_long_path.restype = ctypes.c_uint32
    current = Path(absolute.anchor)
    missing_component = False
    for component in absolute.parts[1:]:
        next_path = current / component
        if missing_component or not os.path.lexists(next_path):
            current = next_path
            missing_component = True
            continue
        buffer = ctypes.create_unicode_buffer(32768)
        length = get_long_path(str(next_path), buffer, len(buffer))
        if length >= len(buffer):
            buffer = ctypes.create_unicode_buffer(length + 1)
            length = get_long_path(str(next_path), buffer, len(buffer))
        if not length:
            raise ControlPlaneError(f"Could not resolve a Windows path alias: {next_path.name}")
        current = Path(_strip_windows_path_prefix(buffer.value))
    return os.path.normcase(os.path.normpath(str(current)))


def _junction_target(path: Path) -> str | None:
    if not _is_reparse(path):
        return None
    is_junction = getattr(path, "is_junction", None)
    if path.is_symlink() or (is_junction is not None and not is_junction()):
        return None
    try:
        target = os.readlink(path)
    except OSError:
        return None
    return _path_comparison_key(target)


def _expected_junction_target(path: Path) -> str:
    return _path_comparison_key(path)


def _create_junction(link: Path, target: Path) -> None:
    if os.name != "nt":
        raise ControlPlaneError("NTFS skill junctions are supported only on Windows.")
    _assert_no_reparse_components(link.parent)
    link.parent.mkdir(parents=True, exist_ok=True)
    _assert_no_reparse_components(link.parent)
    link.mkdir()
    handle = None
    kernel = None
    failure: OSError | ctypes.ArgumentError | None = None
    try:
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        create_file = kernel.CreateFileW
        create_file.argtypes = [
            ctypes.c_wchar_p,
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_void_p,
        ]
        create_file.restype = ctypes.c_void_p
        handle = create_file(
            str(link),
            0x40000000,
            0,
            None,
            3,
            0x02000000 | 0x00200000,
            None,
        )
        invalid_handle = ctypes.c_void_p(-1).value
        if handle == invalid_handle:
            raise OSError(ctypes.get_last_error(), "Could not open junction directory.")
        substitute = ("\\??\\" + str(target.absolute())).encode("utf-16-le")
        printed = str(target.absolute()).encode("utf-16-le")
        substitute_length = len(substitute)
        printed_length = len(printed)
        reparse_data_length = substitute_length + printed_length + 12
        if reparse_data_length > 0xFFFF:
            raise OSError("Junction target path is too long.")
        header = (
            (0xA0000003).to_bytes(4, "little")
            + reparse_data_length.to_bytes(2, "little")
            + b"\x00\x00"
            + b"\x00\x00"
            + substitute_length.to_bytes(2, "little")
            + (substitute_length + 2).to_bytes(2, "little")
            + printed_length.to_bytes(2, "little")
        )
        buffer = header + substitute + b"\x00\x00" + printed + b"\x00\x00"
        bytes_returned = ctypes.c_ulong()
        device_io = kernel.DeviceIoControl
        device_io.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_ulong),
            ctypes.c_void_p,
        ]
        device_io.restype = ctypes.c_int
        input_buffer = ctypes.create_string_buffer(buffer)
        success = device_io(
            handle,
            0x000900A4,
            ctypes.byref(input_buffer),
            len(buffer),
            None,
            0,
            ctypes.byref(bytes_returned),
            None,
        )
        if not success:
            raise OSError(ctypes.get_last_error(), "Could not create NTFS junction.")
    except (OSError, ctypes.ArgumentError) as exc:
        failure = exc
    finally:
        if handle is not None and kernel is not None:
            kernel.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel.CloseHandle.restype = ctypes.c_int
            kernel.CloseHandle(handle)
    if failure is not None:
        try:
            link.rmdir()
        except OSError as cleanup_error:
            raise ControlPlaneError(
                f"Junction creation failed and left an empty destination: {link.name}"
            ) from cleanup_error
        raise ControlPlaneError(f"Could not create NTFS junction: {failure}") from failure


def _plan_for_state(root: Path, state: ProjectState) -> list[PlannedChange]:
    _validate_profile(state)
    files, links = _desired_content(state)
    plan: list[PlannedChange] = []
    for relative, content in sorted(files.items()):
        target = _safe_repo_path(root, relative)
        if _tracked(root, relative):
            raise ControlPlaneError(f"Generated file is tracked by Git and will not be changed: {relative}")
        if os.path.lexists(target):
            if _is_reparse(target) or relative not in state.owned_outputs:
                raise ControlPlaneError(f"Generated file already exists and is not engine-owned: {relative}")
            if not target.is_file():
                raise ControlPlaneError(f"Generated path is not a regular file: {relative}")
            if _file_digest(target.read_bytes()) != state.owned_outputs[relative]:
                raise ControlPlaneError(f"Generated file has unexpected edits; refusing to overwrite: {relative}")
            action = "unchanged" if target.read_bytes() == content else "update"
        else:
            if relative in state.owned_outputs:
                raise ControlPlaneError(f"Engine-owned file is missing; refusing to recreate it: {relative}")
            action = "create"
        preview = content.decode("utf-8") if action != "unchanged" else None
        plan.append(PlannedChange(action, relative, "assistant-specific guidance", preview))
    for relative, source in sorted(links.items()):
        target = _safe_repo_path(root, relative, allow_leaf_reparse=True)
        if _tracked(root, relative):
            raise ControlPlaneError(f"Skill destination is tracked by Git: {relative}")
        if os.path.lexists(target):
            if relative not in state.owned_links:
                raise ControlPlaneError(f"Skill destination already exists and is not engine-owned: {relative}")
            if _junction_target(target) != _expected_junction_target(Path(state.owned_links[relative])):
                raise ControlPlaneError(f"Skill junction was changed outside the control plane: {relative}")
            if _expected_junction_target(Path(state.owned_links[relative])) != _expected_junction_target(source):
                raise ControlPlaneError(f"Skill junction target changed in the profile: {relative}")
            plan.append(PlannedChange("unchanged", relative, f"junction to {source.name}"))
        else:
            if relative in state.owned_links:
                raise ControlPlaneError(f"Engine-owned skill junction is missing: {relative}")
            plan.append(PlannedChange("junction", relative, f"to neutral skill {source}"))
    exclude = _exclude_path(root)
    original_exclude = exclude.read_bytes() if exclude.exists() else b""
    desired_entries = [_exclude_line(item.path) for item in plan if item.action != "unchanged"]
    desired_entries.extend(_exclude_line(relative) for relative in files)
    desired_entries.extend(_exclude_line(relative) for relative in links)
    desired_entries.extend(_exclude_line(relative) for relative in state.owned_outputs)
    desired_entries.extend(_exclude_line(relative) for relative in state.owned_links)
    new_entries = sorted(set(desired_entries))
    updated_exclude = _exclude_content(original_exclude, new_entries)
    if updated_exclude != original_exclude:
        existing_entries = set(original_exclude.splitlines())
        additions = [
            f"+{entry}"
            for entry in new_entries
            if entry.encode("ascii") not in existing_entries
        ]
        plan.append(
            PlannedChange(
                "exclude",
                "Git info/exclude",
                "anchored entries for engine-owned outputs",
                "\n".join(additions),
            )
        )
    return plan


def plan_project(path: str | Path) -> list[PlannedChange]:
    root, state = _ensure_repo_state(path)
    return _plan_for_state(root, state)


def apply_project(path: str | Path, *, expected_plan: tuple[str, ...] | None = None) -> ApplyResult:
    root, state = _ensure_repo_state(path)
    plan = _plan_for_state(root, state)
    if expected_plan is not None and tuple(item.display() for item in plan) != expected_plan:
        raise ControlPlaneError("The plan changed since preview; review it again before applying.")
    files, links = _desired_content(state)
    exclude = _exclude_path(root)
    original_exclude = exclude.read_bytes() if exclude.exists() else b""
    desired_entries = sorted(
        {
            _exclude_line(relative)
            for relative in list(files) + list(links) + list(state.owned_outputs) + list(state.owned_links)
        }
    )
    new_exclude = _exclude_content(original_exclude, desired_entries)

    previous_state_path = _state_path(root)
    previous_state = previous_state_path.read_bytes() if previous_state_path.exists() else None
    originals: dict[Path, bytes | None] = {}
    created_links: list[Path] = []
    changed: list[str] = []
    unchanged: list[str] = []
    try:
        for relative, content in sorted(files.items()):
            target = _safe_repo_path(root, relative)
            if os.path.lexists(target) and _is_reparse(target):
                raise ControlPlaneError(f"Generated file became a link during apply: {relative}")
            if target.is_file() and target.read_bytes() == content:
                unchanged.append(relative)
                state.owned_outputs[relative] = _file_digest(content)
                continue
            originals[target] = target.read_bytes() if target.is_file() else None
            _atomic_write(target, content)
            state.owned_outputs[relative] = _file_digest(content)
            changed.append(relative)
        for relative, source in sorted(links.items()):
            target = _safe_repo_path(root, relative, allow_leaf_reparse=True)
            if os.path.lexists(target):
                if _junction_target(target) != _expected_junction_target(source):
                    raise ControlPlaneError(f"Skill junction changed during apply: {relative}")
                unchanged.append(relative)
                state.owned_links[relative] = str(source.absolute())
                continue
            _create_junction(target, source)
            created_links.append(target)
            state.owned_links[relative] = str(source.absolute())
            changed.append(relative)
        if new_exclude != original_exclude:
            originals[exclude] = original_exclude if exclude.exists() else None
            _atomic_write(exclude, new_exclude)
            changed.append("Git info/exclude")
        original_lines = set(original_exclude.splitlines())
        state.owned_excludes = sorted(
            set(state.owned_excludes)
            | {
                _exclude_line(relative)
                for relative in list(files) + list(links)
                if _exclude_line(relative).encode("ascii") not in original_lines
            }
        )
        _save_state(state)
    except BaseException as failure:
        rollback_errors: list[str] = []
        for link in reversed(created_links):
            try:
                link.rmdir()
            except OSError as exc:
                rollback_errors.append(f"{link.name}: {exc}")
        for target, content in reversed(list(originals.items())):
            try:
                if content is None:
                    target.unlink(missing_ok=True)
                else:
                    _atomic_write(target, content)
            except (OSError, ControlPlaneError) as exc:
                rollback_errors.append(f"{target.name}: {exc}")
        try:
            if previous_state is None:
                previous_state_path.unlink(missing_ok=True)
            else:
                _atomic_write(previous_state_path, previous_state)
        except (OSError, ControlPlaneError) as exc:
            rollback_errors.append(f"{previous_state_path.name}: {exc}")
        if rollback_errors:
            raise ControlPlaneError(
                "Apply failed and rollback was incomplete: " + "; ".join(rollback_errors)
            ) from failure
        raise
    if not plan:
        return ApplyResult((), tuple(unchanged))
    return ApplyResult(tuple(changed), tuple(unchanged))


def status_project(path: str | Path) -> list[str]:
    root, state = _ensure_repo_state(path)
    _validate_profile_shape(state)
    rows = [f"Project: {root}", f"Mode: {state.mode}", f"Stack modules: {', '.join(state.stacks) or 'none'}", f"Clients: {', '.join(state.clients) or 'none'}"]
    for relative, digest in sorted(state.owned_outputs.items()):
        target = _safe_repo_path(root, relative, allow_leaf_reparse=True)
        if not os.path.lexists(target):
            status = "missing"
        elif _is_reparse(target):
            status = "unexpected link"
        elif not target.is_file():
            status = "unexpected path"
        elif _file_digest(target.read_bytes()) == digest:
            status = "owned"
        else:
            status = "modified"
        rows.append(f"{status:14} {relative}")
    for relative, source in sorted(state.owned_links.items()):
        target = _safe_repo_path(root, relative, allow_leaf_reparse=True)
        if not os.path.lexists(target):
            status = "missing"
        elif _junction_target(target) == _expected_junction_target(Path(source)):
            status = "junction ok"
        else:
            status = "changed link"
        rows.append(f"{status:14} {relative}")
    if not state.owned_outputs and not state.owned_links:
        rows.append("No generated files or skill junctions are owned yet.")
    return rows


def _shared_worktree_exclude_ownership(root: Path, exclude: Path) -> tuple[set[str], set[str]]:
    state_directory = project_state_directory()
    if not os.path.lexists(state_directory):
        return set(), set()
    _assert_no_reparse_components(state_directory)
    current_state_path = _state_path(root)
    current_path_key = os.path.normcase(os.path.abspath(current_state_path))
    exclude_key = os.path.normcase(os.path.abspath(exclude))
    owned_entries: set[str] = set()
    required_entries: set[str] = set()
    for state_path in sorted(state_directory.glob("*.json")):
        if os.path.normcase(os.path.abspath(state_path)) == current_path_key:
            continue
        _assert_no_reparse_components(state_path)
        try:
            data = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ControlPlaneError(
                f"Cannot verify shared worktree exclusions because project state is unreadable: {state_path.name}"
            ) from exc
        if (
            not isinstance(data, dict)
            or data.get("version") != STATE_VERSION
            or not isinstance(data.get("repo_root"), str)
        ):
            raise ControlPlaneError(
                f"Cannot verify shared worktree exclusions because project state is invalid: {state_path.name}"
            )
        other_path = Path(data["repo_root"])
        if not other_path.is_absolute() or os.path.normcase(os.path.abspath(_state_path(other_path))) != os.path.normcase(
            os.path.abspath(state_path)
        ):
            raise ControlPlaneError(
                f"Cannot verify shared worktree exclusions because project state path is invalid: {state_path.name}"
            )
        if not os.path.lexists(other_path):
            continue
        other_root = repository_root(other_path)
        other_state = _load_state(other_root, create=False)
        other_exclude = _exclude_path(other_root)
        if os.path.normcase(os.path.abspath(other_exclude)) != exclude_key:
            continue
        owned_entries.update(other_state.owned_excludes)
        required_entries.update(_exclude_line(relative) for relative in other_state.owned_outputs)
        required_entries.update(_exclude_line(relative) for relative in other_state.owned_links)
    return owned_entries, required_entries


def clean_project(path: str | Path) -> tuple[str, ...]:
    root, state = _ensure_repo_state(path)
    files_to_remove: list[Path] = []
    links_to_remove: list[tuple[Path, Path]] = []
    for relative, digest in state.owned_outputs.items():
        target = _safe_repo_path(root, relative)
        if not os.path.lexists(target):
            continue
        if _tracked(root, relative):
            raise ControlPlaneError(f"Refusing to remove a tracked path: {relative}")
        if _is_reparse(target) or not target.is_file() or _file_digest(target.read_bytes()) != digest:
            raise ControlPlaneError(f"Refusing to remove changed engine-owned file: {relative}")
        files_to_remove.append(target)
    for relative, source in state.owned_links.items():
        target = _safe_repo_path(root, relative, allow_leaf_reparse=True)
        if not os.path.lexists(target):
            continue
        if _tracked(root, relative):
            raise ControlPlaneError(f"Refusing to remove a tracked path: {relative}")
        if _junction_target(target) != _expected_junction_target(Path(source)):
            raise ControlPlaneError(f"Refusing to remove changed skill junction: {relative}")
        links_to_remove.append((target, Path(source)))
    exclude = _exclude_path(root)
    original_exclude = exclude.read_bytes() if exclude.exists() else b""
    other_owned, other_required = _shared_worktree_exclude_ownership(root, exclude)
    current_owned = set(state.owned_excludes)
    globally_owned = current_owned | other_owned
    removable_entries = sorted(globally_owned - other_required)
    preserved_current = sorted(current_owned & other_required)
    new_exclude = _exclude_content(original_exclude, removable_entries, remove=True)
    previous_state_path = _state_path(root)
    previous_state = previous_state_path.read_bytes() if previous_state_path.exists() else None
    removed_files: list[tuple[Path, bytes]] = []
    removed_links: list[tuple[Path, Path]] = []
    changed: list[str] = []
    try:
        for target in files_to_remove:
            content = target.read_bytes()
            target.unlink()
            removed_files.append((target, content))
            changed.append(target.relative_to(root).as_posix())
        for target, link_target in links_to_remove:
            target.rmdir()
            removed_links.append((target, link_target))
            changed.append(target.relative_to(root).as_posix())
        if new_exclude != original_exclude:
            _atomic_write(exclude, new_exclude)
            changed.append("Git info/exclude")
        state.owned_outputs.clear()
        state.owned_links.clear()
        state.owned_excludes = preserved_current
        _save_state(state)
    except BaseException as failure:
        rollback_errors: list[str] = []
        for target, content in removed_files:
            try:
                _atomic_write(target, content)
            except (OSError, ControlPlaneError) as exc:
                rollback_errors.append(f"{target.name}: {exc}")
        for target, link_target in removed_links:
            try:
                _assert_skill_tree(link_target)
                _create_junction(target, link_target)
            except ControlPlaneError as exc:
                rollback_errors.append(f"{target.name}: {exc}")
        if original_exclude != new_exclude:
            try:
                _atomic_write(exclude, original_exclude)
            except (OSError, ControlPlaneError) as exc:
                rollback_errors.append(f"{exclude.name}: {exc}")
        try:
            if previous_state is None:
                previous_state_path.unlink(missing_ok=True)
            else:
                _atomic_write(previous_state_path, previous_state)
        except (OSError, ControlPlaneError) as exc:
            rollback_errors.append(f"{previous_state_path.name}: {exc}")
        if rollback_errors:
            raise ControlPlaneError(
                "Cleanup failed and rollback was incomplete: " + "; ".join(rollback_errors)
            ) from failure
        raise
    return tuple(changed)


def import_skill(name: str, source_directory: str | Path) -> Path:
    try:
        validate_identifier(name)
    except CatalogError as exc:
        raise ControlPlaneError(str(exc)) from exc
    source = Path(source_directory).expanduser().absolute()
    if not os.path.lexists(source):
        raise ControlPlaneError("The skill source must be a regular directory.")
    _assert_no_reparse_components(source)
    if not source.is_dir():
        raise ControlPlaneError("The skill source must be a regular directory.")
    _assert_skill_tree(source)
    destination_root = skill_store()
    _assert_no_reparse_components(destination_root)
    destination_root.mkdir(parents=True, exist_ok=True)
    _assert_no_reparse_components(destination_root)
    destination = destination_root / name
    if os.path.lexists(destination):
        raise ControlPlaneError(f"A skill named {name} already exists in the neutral store.")
    if source == destination or source.is_relative_to(destination_root):
        raise ControlPlaneError("Import from outside the neutral skill store.")
    with tempfile.TemporaryDirectory(prefix=".skill-import-", dir=destination_root) as staging:
        staged = Path(staging) / name
        shutil.copytree(source, staged, symlinks=False)
        _assert_skill_tree(staged)
        os.replace(staged, destination)
    return destination
