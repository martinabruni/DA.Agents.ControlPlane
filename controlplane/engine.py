from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, field
import ctypes
from functools import partial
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

from .catalog import (
    PROVIDER_FOLDERS,
    Catalog,
    CatalogError,
    Entry,
    Key,
    Mode,
    default_keys,
    effective_keys,
    scan_catalog,
    target_path,
)
from .native_config import CODEX_CONFIG, NATIVE_PATHS, native_files, plugin_target
from .paths import project_state_directory


STATE_VERSION = 2
REPARSE_ATTRIBUTE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


class ControlPlaneError(RuntimeError):
    pass


@dataclass
class ProjectState:
    repo_root: str
    mode: str = "mvp"
    overrides: dict[str, dict[str, bool]] = field(default_factory=dict)
    owned_links: dict[str, str] = field(default_factory=dict)
    owned_files: dict[str, str] = field(default_factory=dict)
    owned_excludes: list[str] = field(default_factory=list)
    providers: list[str] = field(default_factory=lambda: ["standard"])

    def to_dict(self) -> dict[str, Any]:
        return {"version": STATE_VERSION, **asdict(self)}


@dataclass(frozen=True)
class PlannedChange:
    action: str
    path: str
    detail: str

    def display(self) -> str:
        return f"{self.action:10} {self.path}  {self.detail}".rstrip()


@dataclass(frozen=True)
class ApplyResult:
    changed: tuple[str, ...]
    unchanged: tuple[str, ...]


@dataclass(frozen=True)
class _FileChange:
    path: Path
    original: bytes | None
    updated: bytes | None


@dataclass
class _Plan:
    changes: list[PlannedChange]
    creates: list[tuple[str, Path, Path]]
    removals: list[tuple[str, Path, Path]]
    file_changes: list[_FileChange]
    empty_directories: list[Path]
    unchanged: list[str]
    owned_links: dict[str, str]
    owned_files: dict[str, str]
    owned_excludes: list[str]
    exclude_path: Path
    exclude_existed: bool
    exclude_base: bytes
    exclude_updated: bytes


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


def _restore_file(path: Path, content: bytes | None) -> None:
    if content is None:
        path.unlink(missing_ok=True)
    else:
        _atomic_write(path, content)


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
    state = _read_state(path, root) if path.exists() else None
    if state is None:
        state = ProjectState(repo_root=str(root))
        if create:
            _save_state(state)
    return state


def _read_state(path: Path, root: Path) -> ProjectState | None:
    """Return the stored state, or None for an older format, which is discarded."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ControlPlaneError(f"Project state is unreadable: {path.name}") from exc
    if not isinstance(data, dict) or data.get("version") != STATE_VERSION:
        return None
    state = ProjectState(
        repo_root=data.get("repo_root"),
        mode=data.get("mode"),
        overrides=data.get("overrides"),
        owned_links=data.get("owned_links"),
        owned_files=data.get("owned_files", {}),
        owned_excludes=data.get("owned_excludes"),
        providers=data.get("providers", ["standard"]),
    )
    _validate_state(state)
    if os.path.normcase(state.repo_root) != os.path.normcase(str(root)):
        raise ControlPlaneError("Project state path does not match the selected repository.")
    return state


def _ensure_repo_state(path: str | Path) -> tuple[Path, ProjectState]:
    root = repository_root(path)
    return root, _load_state(root, create=False)


def _link_name(relative: str) -> str | None:
    """Return the entry name of a supported provider link path, or None."""
    if "\\" in relative:
        return None
    pure = PurePosixPath(relative)
    parts = pure.parts
    if pure.as_posix() != relative or len(parts) != 3 or parts[0] not in PROVIDER_FOLDERS.values():
        return None
    if any(part in ("", ".", "..") for part in parts[1:]):
        return None
    return parts[2]


def _validate_state(state: ProjectState) -> None:
    if (
        not isinstance(state.repo_root, str)
        or not isinstance(state.mode, str)
        or not isinstance(state.overrides, dict)
        or not isinstance(state.owned_links, dict)
        or not isinstance(state.owned_files, dict)
        or not isinstance(state.owned_excludes, list)
    ):
        raise ControlPlaneError("Project state is incomplete or invalid.")
    _validate_providers(state.providers)
    for mode_id, entries in state.overrides.items():
        if (
            not isinstance(mode_id, str)
            or not isinstance(entries, dict)
            or any(not isinstance(included, bool) for included in entries.values())
        ):
            raise ControlPlaneError("Project state overrides are invalid.")
        _parse_overrides(entries)
    for relative, source in state.owned_links.items():
        if relative in NATIVE_PATHS or _link_name(relative) is None or not isinstance(source, str) or not Path(source).is_absolute():
            raise ControlPlaneError("Project state contains an unsupported owned link.")
    for relative, digest in state.owned_files.items():
        if (
            relative not in NATIVE_PATHS
            or not isinstance(digest, str)
            or len(digest) != 64
            or any(character not in "0123456789abcdef" for character in digest)
        ):
            raise ControlPlaneError("Project state contains an unsupported owned configuration file.")
    for line in state.owned_excludes:
        if not isinstance(line, str) or not line.startswith("/") or (
            line[1:] not in NATIVE_PATHS and _link_name(line[1:]) is None
        ):
            raise ControlPlaneError("Project state contains an unsupported Git exclude entry.")


def _override_key(text: str) -> Key:
    section, separator, name = text.partition(":") if isinstance(text, str) else ("", "", "")
    if not separator or not section or not name:
        raise ControlPlaneError("Project state contains an invalid override key.")
    return section, name


def _override_text(key: Key) -> str:
    return f"{key[0]}:{key[1]}"


def _parse_overrides(raw: dict[str, bool]) -> dict[Key, bool]:
    return {_override_key(text): included for text, included in raw.items()}


def _resolve_catalog(catalog: Catalog | None) -> Catalog:
    if catalog is not None:
        return catalog
    try:
        return scan_catalog()
    except CatalogError as exc:
        raise ControlPlaneError(f"Catalog error: {exc}") from exc


def _find_mode(catalog: Catalog, mode_id: str) -> Mode:
    for mode in catalog.modes:
        if mode.id == mode_id:
            return mode
    raise ControlPlaneError(f"Unknown mode: {mode_id}")


def adopt_project(path: str | Path) -> ProjectState:
    root = repository_root(path)
    return _load_state(root, create=True)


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


def _is_plain_folder_name(name: str) -> bool:
    return (
        name not in ("", ".", "..")
        and name == name.strip()
        and not any(separator in name for separator in ("/", "\\", ":", "\x00"))
    )


def create_project(parent: str | Path, name: str) -> ProjectState:
    """Create `parent/name` as a new Git repository, then adopt it. An existing path is refused."""
    if not isinstance(name, str) or not _is_plain_folder_name(name):
        raise ControlPlaneError("The repository name must be a single folder name.")
    parent_path = Path(parent).expanduser().absolute()
    _assert_no_reparse_components(parent_path)
    target = parent_path / name
    if os.path.lexists(target):
        raise ControlPlaneError("The repository folder already exists.")
    parent_path.mkdir(parents=True, exist_ok=True)
    _assert_no_reparse_components(parent_path)
    target.mkdir()
    try:
        _git(["init", "--quiet", "--initial-branch=main"], target)
    except ControlPlaneError:
        shutil.rmtree(target, ignore_errors=True)
        raise
    return adopt_project(target)


def set_mode(path: str | Path, mode_id: str, *, catalog: Catalog | None = None) -> ProjectState:
    """Select the mode for a repository. `catalog` defaults to the catalog folder; tests pass a temporary one."""
    root, state = _ensure_repo_state(path)
    _find_mode(_resolve_catalog(catalog), mode_id)
    state.mode = mode_id
    _save_state(state)
    return state


def _validate_providers(providers: list[str]) -> None:
    if (
        not isinstance(providers, list)
        or not providers
        or any(not isinstance(provider, str) or provider not in PROVIDER_FOLDERS for provider in providers)
        or len(set(providers)) != len(providers)
    ):
        raise ControlPlaneError("Select one or more distinct supported providers.")


def set_providers(path: str | Path, providers: list[str]) -> ProjectState:
    _validate_providers(providers)
    _, state = _ensure_repo_state(path)
    state.providers = [provider for provider in PROVIDER_FOLDERS if provider in providers]
    _save_state(state)
    return state


def get_project_overrides(path: str | Path, mode_id: str) -> dict[Key, bool]:
    _, state = _ensure_repo_state(path)
    return _parse_overrides(state.overrides.get(mode_id, {}))


def save_project_overrides(
    path: str | Path,
    mode_id: str,
    overrides: dict[Key, bool],
    *,
    catalog: Catalog | None = None,
) -> ProjectState:
    """Store this repository's selection changes for one mode.

    Values equal to the mode's default are not stored, and an empty dict removes the mode's overrides.
    `catalog` defaults to the catalog folder; tests pass a temporary one.
    """
    root, state = _ensure_repo_state(path)
    resolved = _resolve_catalog(catalog)
    mode = _find_mode(resolved, mode_id)
    defaults = default_keys(resolved, mode)
    known = {(section, entry.name) for section, entries in resolved.sections.items() for entry in entries}
    stored: dict[str, bool] = {}
    for key, included in overrides.items():
        if key not in known:
            raise ControlPlaneError(f"Unknown catalog entry: {key!r}")
        if not isinstance(included, bool):
            raise ControlPlaneError("Override values must be true or false.")
        if included != (key in defaults):
            stored[_override_text(key)] = included
    if stored:
        state.overrides[mode.id] = stored
    else:
        state.overrides.pop(mode.id, None)
    _save_state(state)
    return state


def _selected_entries(state: ProjectState, catalog: Catalog) -> tuple[Entry, ...]:
    mode = _find_mode(catalog, state.mode)
    selected = effective_keys(catalog, mode, _parse_overrides(state.overrides.get(state.mode, {})))
    return tuple(entry for section, entries in catalog.sections.items() for entry in entries if (section, entry.name) in selected)


def _desired_links(entries: tuple[Entry, ...], providers: list[str]) -> dict[str, Path]:
    links: dict[str, Path] = {}
    for entry in entries:
        if entry.section == "mcp":
            continue
        for provider in providers:
            relative = plugin_target(entry, provider) if entry.section == "plugins" else target_path(entry, provider).rstrip("/")
            if relative is None:
                continue
            if relative in NATIVE_PATHS or (relative in links and links[relative] != entry.path):
                raise ControlPlaneError(f"Multiple catalog entries map to {relative}.")
            links[relative] = entry.path
    return links


def desired_links(state: ProjectState, catalog: Catalog) -> dict[str, Path]:
    """Map selected entries to the links their enabled providers support."""
    return _desired_links(_selected_entries(state, catalog), state.providers)


def _safe_repo_path(root: Path, relative: str, *, allow_leaf_reparse: bool = False) -> Path:
    pure = PurePosixPath(relative)
    if pure.is_absolute() or not pure.parts or any(part in ("", ".", "..") for part in pure.parts):
        raise ControlPlaneError("Unsafe link path.")
    target = root.joinpath(*pure.parts)
    _assert_no_reparse_components(target.parent if allow_leaf_reparse else target)
    return target


def _tracked(root: Path, relative: str) -> bool:
    """True when the path or anything below it is in the index or in HEAD."""
    if os.name == "nt":
        wanted = os.path.normcase(relative.replace("/", os.sep)).casefold()

        def within(path: str) -> bool:
            candidate = os.path.normcase(path.replace("/", os.sep)).casefold()
            return candidate == wanted or candidate.startswith(wanted + os.sep)

        indexed = _git(["ls-files", "-z"], root)
        if any(within(path) for path in indexed.stdout.split("\0")):
            return True
        committed = _git(["ls-tree", "-r", "--name-only", "-z", "HEAD"], root, check=False)
        if committed.returncode not in (0, 128):
            raise ControlPlaneError(f"Git could not verify whether {relative} is committed.")
        return committed.returncode == 0 and any(within(path) for path in committed.stdout.split("\0"))
    result = _git(["ls-files", "--error-unmatch", "--", relative], root, check=False)
    if result.returncode == 0:
        return True
    if result.returncode != 1:
        raise ControlPlaneError(f"Git could not verify whether {relative} is tracked.")
    committed = _git(["ls-tree", "-r", "--name-only", "HEAD", "--", relative], root, check=False)
    if committed.returncode not in (0, 128):
        raise ControlPlaneError(f"Git could not verify whether {relative} is committed.")
    return committed.returncode == 0 and bool(committed.stdout.strip())


def _assert_plain_tree(source: Path) -> None:
    for current, directories, files in os.walk(source, followlinks=False):
        current_path = Path(current)
        for name in directories + files:
            if _is_reparse(current_path / name):
                raise ControlPlaneError(f"Catalog entry contains a link or reparse point: {source.name}")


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
            encoded = entry.encode("utf-8")
            for index, value in enumerate(bare):
                if value == encoded:
                    del lines[index]
                    del bare[index]
                    break
        return b"".join(lines)
    newline = b"\r\n" if b"\r\n" in original else b"\n"
    missing = [entry.encode("utf-8") for entry in entries if entry.encode("utf-8") not in bare]
    if not missing:
        return original
    result = original
    if result and not result.endswith((b"\n", b"\r")):
        result += newline
    for entry in missing:
        result += entry + newline
    return result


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
        raise ControlPlaneError("NTFS junctions are supported only on Windows.")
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


def _create_hard_link(target: Path, source: Path) -> None:
    _assert_no_reparse_components(target.parent)
    target.parent.mkdir(parents=True, exist_ok=True)
    _assert_no_reparse_components(target.parent)
    try:
        os.link(source, target)
    except OSError as exc:
        raise ControlPlaneError(
            f"Could not create a hard link for {target.name}. The catalog and the repository must be on the "
            f"same drive: {exc}"
        ) from exc


def _create_link(target: Path, source: Path) -> None:
    if source.is_dir():
        _create_junction(target, source)
    else:
        _create_hard_link(target, source)


def _remove_link(target: Path) -> None:
    """Remove only the repository name: a junction is unlinked, a hard link is unlinked, the source stays."""
    if _is_reparse(target):
        target.rmdir()
    else:
        target.unlink()


def _owned_link_intact(target: Path, source: Path) -> bool:
    if _is_reparse(target):
        return _junction_target(target) == _expected_junction_target(source)
    return target.is_file() and source.is_file() and os.path.samefile(target, source)


def _link_detail(source: Path) -> str:
    kind = "junction" if source.is_dir() else "hard link"
    return f"{kind} to {source}"


def _conflict(relative: str, detail: str) -> PlannedChange:
    return PlannedChange("conflict", relative, detail)


def _file_digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _plan_native_files(
    root: Path, owned: dict[str, str], desired: dict[str, bytes], changes: list[PlannedChange]
) -> tuple[list[_FileChange], dict[str, str]]:
    edits: list[_FileChange] = []
    ownership: dict[str, str] = {}
    for relative in sorted(owned.keys() | desired.keys()):
        target = _safe_repo_path(root, relative)
        expected = owned.get(relative)
        updated = desired.get(relative)
        original = None
        if _tracked(root, relative):
            changes.append(_conflict(relative, "tracked by Git; the control plane will not change it"))
            continue
        if target.exists():
            if expected is None:
                changes.append(_conflict(relative, "configuration already exists and is not engine-owned"))
                continue
            if not target.is_file():
                changes.append(_conflict(relative, "engine-owned configuration was changed outside the control plane"))
                continue
            original = target.read_bytes()
            if _file_digest(original) != expected:
                changes.append(_conflict(relative, "engine-owned configuration was changed outside the control plane"))
                continue
        elif expected is not None and updated is not None:
            changes.append(_conflict(relative, "engine-owned configuration is missing; refusing to recreate it"))
            continue

        if updated is not None:
            digest = _file_digest(updated)
            ownership[relative] = digest
            action = "unchanged" if original == updated else "update" if original is not None else "create"
            changes.append(PlannedChange(action, relative, f"native configuration (sha256 {digest[:12]})"))
        elif original is not None:
            changes.append(PlannedChange("remove", relative, "no longer selected; engine-owned configuration"))
        else:
            changes.append(PlannedChange("drop", relative, "no longer selected; nothing on disk"))
        if original != updated:
            edits.append(_FileChange(target, original, updated))
    return edits, ownership


def _apply_native_files(root: Path, edits: list[_FileChange], undo: list[Callable[[], None]], changed: list[str]) -> None:
    for edit in edits:
        _assert_no_reparse_components(edit.path)
        current = edit.path.read_bytes() if edit.path.is_file() else None
        if current != edit.original or (edit.path.exists() and not edit.path.is_file()):
            raise ControlPlaneError(f"Native configuration changed since preview: {edit.path.name}")
        _restore_file(edit.path, edit.updated)
        undo.append(partial(_restore_file, edit.path, edit.original))
        changed.append(edit.path.relative_to(root).as_posix())


def _empty_provider_directories(
    root: Path, removals: set[Path], creates: set[Path]
) -> list[Path]:
    """Predict empty provider sections and roots after link changes, without following links."""
    empty: list[Path] = []
    disappearing = set(removals)
    for folder in PROVIDER_FOLDERS.values():
        provider = root / folder
        if _is_reparse(provider) or not provider.is_dir():
            continue
        sections = [child for child in provider.iterdir() if not _is_reparse(child) and child.is_dir()]
        for directory in [*sorted(sections), provider]:
            if any(directory in target.parents for target in creates):
                continue
            if any(child not in disappearing for child in directory.iterdir()):
                continue
            if _tracked(root, directory.relative_to(root).as_posix()):
                continue
            empty.append(directory)
            disappearing.add(directory)
    codex = root / ".codex"
    if root / CODEX_CONFIG in removals and codex.is_dir() and not _is_reparse(codex):
        if all(child in disappearing for child in codex.iterdir()) and not any(codex in target.parents for target in creates):
            if not _tracked(root, ".codex"):
                empty.append(codex)
    return empty


def _prune_directories(root: Path, directories: list[Path], undo: list[Callable[[], None]], changed: list[str]) -> None:
    for directory in directories:
        _assert_no_reparse_components(directory)
        directory.rmdir()
        undo.append(partial(directory.mkdir))
        changed.append(directory.relative_to(root).as_posix())


def _build_plan(root: Path, state: ProjectState, catalog: Catalog) -> _Plan:
    entries = _selected_entries(state, catalog)
    desired = _desired_links(entries, state.providers)
    changes: list[PlannedChange] = []
    creates: list[tuple[str, Path, Path]] = []
    removals: list[tuple[str, Path, Path]] = []
    unchanged: list[str] = []
    owned_links: dict[str, str] = {}
    released: list[str] = []

    for relative, source in sorted(desired.items()):
        target = _safe_repo_path(root, relative, allow_leaf_reparse=True)
        owned_source = state.owned_links.get(relative)
        if _tracked(root, relative):
            changes.append(_conflict(relative, "tracked by Git; the control plane will not change it"))
        elif os.path.lexists(target):
            if owned_source is None:
                changes.append(_conflict(relative, "already exists and is not engine-owned"))
            elif _path_comparison_key(owned_source) != _path_comparison_key(source):
                changes.append(_conflict(relative, "engine-owned link points to a different catalog entry"))
            elif not _owned_link_intact(target, Path(owned_source)):
                changes.append(_conflict(relative, "was changed outside the control plane"))
            else:
                changes.append(PlannedChange("unchanged", relative, _link_detail(source)))
                unchanged.append(relative)
                owned_links[relative] = str(source.absolute())
        elif owned_source is not None:
            changes.append(_conflict(relative, "engine-owned link is missing; refusing to recreate it"))
        else:
            if source.is_dir():
                _assert_plain_tree(source)
            creates.append((relative, target, source))
            changes.append(PlannedChange("create", relative, _link_detail(source)))
            owned_links[relative] = str(source.absolute())

    for relative, owned_source in sorted(state.owned_links.items()):
        if relative in desired:
            continue
        target = _safe_repo_path(root, relative, allow_leaf_reparse=True)
        if not os.path.lexists(target):
            changes.append(PlannedChange("drop", relative, "no longer selected; nothing on disk"))
            released.append(relative)
        elif _tracked(root, relative):
            changes.append(_conflict(relative, "tracked by Git; refusing to remove it"))
        elif not _owned_link_intact(target, Path(owned_source)):
            changes.append(_conflict(relative, "was changed outside the control plane; refusing to remove it"))
        else:
            removals.append((relative, target, Path(owned_source)))
            changes.append(PlannedChange("remove", relative, "no longer selected"))
            released.append(relative)

    file_changes, owned_files = _plan_native_files(
        root, state.owned_files,
        native_files(entries, state.providers, desired, _find_mode(catalog, state.mode).guidance),
        changes,
    )
    unchanged.extend(change.path for change in changes if change.action == "unchanged" and change.path in owned_files)
    released.extend(relative for relative in state.owned_files if relative not in owned_files)
    empty_directories = _empty_provider_directories(
        root,
        {target for _, target, _ in removals} | {edit.path for edit in file_changes if edit.updated is None},
        {target for _, target, _ in creates} | {edit.path for edit in file_changes if edit.updated is not None},
    )
    for directory in empty_directories:
        changes.append(PlannedChange("remove", directory.relative_to(root).as_posix(), "empty directory"))

    exclude = _exclude_path(root)
    existed = exclude.exists()
    base = exclude.read_bytes() if existed else b""
    other_owned, other_required = _shared_worktree_exclude_ownership(root, exclude)
    required = {_exclude_line(relative) for relative in owned_links.keys() | owned_files.keys()}
    released_lines = {_exclude_line(relative) for relative in released}
    removable = sorted(((set(state.owned_excludes) | other_owned) & released_lines) - other_required - required)
    present = {line.rstrip(b"\r\n") for line in base.splitlines()}
    updated = _exclude_content(_exclude_content(base, sorted(required)), removable, remove=True)
    added = sorted(entry for entry in required if entry.encode("utf-8") not in present)
    if updated != base:
        removed_now = [entry for entry in removable if entry.encode("utf-8") in present]
        detail = " ".join([f"+{entry}" for entry in added] + [f"-{entry}" for entry in removed_now])
        changes.append(PlannedChange("create" if added else "remove", "Git info/exclude", detail))
    owned_excludes = sorted((set(state.owned_excludes) | set(added)) - set(removable))

    return _Plan(
        changes=changes,
        creates=creates,
        removals=removals,
        file_changes=file_changes,
        empty_directories=empty_directories,
        unchanged=unchanged,
        owned_links=owned_links,
        owned_files=owned_files,
        owned_excludes=owned_excludes,
        exclude_path=exclude,
        exclude_existed=existed,
        exclude_base=base,
        exclude_updated=updated,
    )


def plan_project(path: str | Path, *, catalog: Catalog | None = None) -> list[PlannedChange]:
    """Preview the changes. `catalog` defaults to the catalog folder; tests pass a temporary one."""
    root, state = _ensure_repo_state(path)
    return _build_plan(root, state, _resolve_catalog(catalog)).changes


def _rollback(steps: list[Callable[[], None]], failure: BaseException, message: str) -> None:
    errors: list[str] = []
    for step in reversed(steps):
        try:
            step()
        except (OSError, ControlPlaneError) as exc:
            errors.append(str(exc))
    if errors:
        raise ControlPlaneError(f"{message}: " + "; ".join(errors)) from failure


def apply_project(
    path: str | Path,
    *,
    expected_plan: tuple[str, ...] | None = None,
    catalog: Catalog | None = None,
) -> ApplyResult:
    """Apply the plan. `catalog` defaults to the catalog folder; tests pass a temporary one."""
    root, state = _ensure_repo_state(path)
    plan = _build_plan(root, state, _resolve_catalog(catalog))
    if expected_plan is not None and tuple(change.display() for change in plan.changes) != expected_plan:
        raise ControlPlaneError("The plan changed since preview; review it again before applying.")
    conflicts = [change for change in plan.changes if change.action == "conflict"]
    if conflicts:
        raise ControlPlaneError("; ".join(f"{change.path}: {change.detail}" for change in conflicts))

    state.owned_links = plan.owned_links
    state.owned_files = plan.owned_files
    state.owned_excludes = plan.owned_excludes
    previous_state_path = _state_path(root)
    previous_state = previous_state_path.read_bytes() if previous_state_path.exists() else None
    undo: list[Callable[[], None]] = []
    changed: list[str] = []
    try:
        for relative, target, source in plan.removals:
            _remove_link(target)
            undo.append(partial(_create_link, target, source))
            changed.append(relative)
        for relative, target, source in plan.creates:
            _create_link(target, source)
            undo.append(partial(_remove_link, target))
            changed.append(relative)
        _apply_native_files(root, plan.file_changes, undo, changed)
        _prune_directories(root, plan.empty_directories, undo, changed)
        if plan.exclude_updated != plan.exclude_base:
            _atomic_write(plan.exclude_path, plan.exclude_updated)
            undo.append(partial(_restore_file, plan.exclude_path, plan.exclude_base if plan.exclude_existed else None))
            changed.append("Git info/exclude")
        undo.append(partial(_restore_file, previous_state_path, previous_state))
        _save_state(state)
    except BaseException as failure:
        _rollback(undo, failure, "Apply failed and rollback was incomplete")
        raise
    return ApplyResult(tuple(changed), tuple(plan.unchanged))


def status_project(path: str | Path) -> list[str]:
    root, state = _ensure_repo_state(path)
    override_count = sum(len(entries) for entries in state.overrides.values())
    rows = [f"Project: {root}", f"Mode: {state.mode}", f"Providers: {', '.join(state.providers)}", f"Project overrides: {override_count}"]
    for relative, source in sorted(state.owned_links.items()):
        target = _safe_repo_path(root, relative, allow_leaf_reparse=True)
        if not os.path.lexists(target):
            status = "missing"
        elif _owned_link_intact(target, Path(source)):
            status = "ok"
        else:
            status = "changed"
        rows.append(f"{status:10} {relative}")
    for relative, digest in sorted(state.owned_files.items()):
        target = _safe_repo_path(root, relative)
        if not target.exists():
            status = "missing"
        elif target.is_file() and _file_digest(target.read_bytes()) == digest:
            status = "ok"
        else:
            status = "changed"
        rows.append(f"{status:10} {relative}")
    if not state.owned_links and not state.owned_files:
        rows.append("No engine-owned links or configuration files yet.")
    return rows


def _shared_worktree_exclude_ownership(root: Path, exclude: Path) -> tuple[set[str], set[str]]:
    state_directory = project_state_directory()
    if not os.path.lexists(state_directory):
        return set(), set()
    _assert_no_reparse_components(state_directory)
    current_path_key = os.path.normcase(os.path.abspath(_state_path(root)))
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
        if not isinstance(data, dict) or data.get("version") != STATE_VERSION:
            continue
        if not isinstance(data.get("repo_root"), str):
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
        required_entries.update(_exclude_line(relative) for relative in other_state.owned_links.keys() | other_state.owned_files.keys())
    return owned_entries, required_entries


def clean_project(path: str | Path) -> tuple[str, ...]:
    root, state = _ensure_repo_state(path)
    removals: list[tuple[str, Path, Path]] = []
    for relative, source in sorted(state.owned_links.items()):
        target = _safe_repo_path(root, relative, allow_leaf_reparse=True)
        if not os.path.lexists(target):
            continue
        if _tracked(root, relative):
            raise ControlPlaneError(f"Refusing to remove a tracked path: {relative}")
        if not _owned_link_intact(target, Path(source)):
            raise ControlPlaneError(f"Refusing to remove changed engine-owned link: {relative}")
        removals.append((relative, target, Path(source)))

    changes: list[PlannedChange] = []
    file_changes, _ = _plan_native_files(root, state.owned_files, {}, changes)
    conflicts = [change for change in changes if change.action == "conflict"]
    if conflicts:
        raise ControlPlaneError("; ".join(f"{change.path}: {change.detail}" for change in conflicts))
    empty_directories = _empty_provider_directories(
        root, {target for _, target, _ in removals} | {edit.path for edit in file_changes}, set()
    )
    exclude = _exclude_path(root)
    existed = exclude.exists()
    original = exclude.read_bytes() if existed else b""
    other_owned, other_required = _shared_worktree_exclude_ownership(root, exclude)
    current_owned = set(state.owned_excludes)
    removable = sorted((current_owned | other_owned) - other_required)
    preserved = sorted(current_owned & other_required)
    updated = _exclude_content(original, removable, remove=True)

    previous_state_path = _state_path(root)
    previous_state = previous_state_path.read_bytes() if previous_state_path.exists() else None
    undo: list[Callable[[], None]] = []
    changed: list[str] = []
    try:
        for relative, target, source in removals:
            _remove_link(target)
            undo.append(partial(_create_link, target, source))
            changed.append(relative)
        _apply_native_files(root, file_changes, undo, changed)
        _prune_directories(root, empty_directories, undo, changed)
        if updated != original:
            _atomic_write(exclude, updated)
            undo.append(partial(_restore_file, exclude, original if existed else None))
            changed.append("Git info/exclude")
        state.owned_links = {}
        state.owned_files = {}
        state.owned_excludes = preserved
        undo.append(partial(_restore_file, previous_state_path, previous_state))
        _save_state(state)
    except BaseException as failure:
        _rollback(undo, failure, "Cleanup failed and rollback was incomplete")
        raise
    return tuple(changed)
