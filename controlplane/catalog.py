"""Catalog scanning: the catalog folder is the source of truth.

Sections are the folders directly under the catalog root, except `modes`. Entries are the
direct children of a section folder; their contents are never scanned. Modes are
`modes/*.toml` files that list entries by name, grouped by section.

Name rules: `name/` must match a folder, `name.ext` must match a file, and `name` matches
either. Names are unique inside one folder, so one name can never match two entries.
"""

from __future__ import annotations

import json
import os
import re
import stat
import tomllib
from dataclasses import dataclass
from pathlib import Path

CATALOG_DIRECTORY = Path(__file__).resolve().parent.parent / "catalog"
MODES_FOLDER = "modes"
TARGET_FOLDER = ".agents"
PROVIDER_FOLDERS = {"standard": TARGET_FOLDER, "claude": ".claude"}
TARGETS = ("agents",)
TARGETS_KEY = "targets"
_MODE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,62}\Z")
_MODE_SCALARS = ("name", "description", "guidance", TARGETS_KEY)

Key = tuple[str, str]


class CatalogError(ValueError):
    pass


def _is_link_or_reparse(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    reparse = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & reparse)


@dataclass(frozen=True)
class Entry:
    section: str
    name: str
    is_dir: bool
    path: Path


@dataclass(frozen=True)
class Mode:
    id: str
    name: str
    description: str
    guidance: str
    references: dict[str, tuple[str, ...]]
    targets: tuple[str, ...]


@dataclass(frozen=True)
class Catalog:
    root: Path
    sections: dict[str, tuple[Entry, ...]]
    modes: tuple[Mode, ...]


@dataclass(frozen=True)
class Resolution:
    section: str
    written: str
    status: str  # ok | missing | missing_section
    entry: Entry | None


def scan_catalog(root: Path = CATALOG_DIRECTORY) -> Catalog:
    if not root.is_dir():
        raise CatalogError(f"Catalog folder not found: {root}")
    if _is_link_or_reparse(root):
        raise CatalogError("The catalog folder must not be a link.")
    sections: dict[str, tuple[Entry, ...]] = {}
    for folder in sorted(root.iterdir()):
        if folder.name.startswith(".") or folder.name == MODES_FOLDER or _is_link_or_reparse(folder):
            continue
        if folder.is_dir():
            sections[folder.name] = _scan_section(folder)
    return Catalog(root, sections, _load_modes(root / MODES_FOLDER))


def _scan_section(folder: Path) -> tuple[Entry, ...]:
    return tuple(
        Entry(folder.name, child.name, child.is_dir(), child)
        for child in sorted(folder.iterdir())
        if not child.name.startswith(".") and not _is_link_or_reparse(child)
    )


def _load_modes(folder: Path) -> tuple[Mode, ...]:
    if not folder.is_dir():
        return ()
    return tuple(
        load_mode(path)
        for path in sorted(folder.glob("*.toml"))
        if not _is_link_or_reparse(path)
    )


def load_mode(path: Path) -> Mode:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        raise CatalogError(f"Cannot read mode {path.name}: {exc}") from exc
    mode_id = path.stem
    if not _MODE_ID.fullmatch(mode_id):
        raise CatalogError(f"Mode file name must use lowercase letters, digits and hyphens: {path.name}")
    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        raise CatalogError(f"Missing name in mode {path.name}")
    targets = data.get(TARGETS_KEY, list(TARGETS))
    if not isinstance(targets, list) or any(target not in TARGETS for target in targets):
        raise CatalogError(f"Invalid targets in mode {path.name}: allowed values are {', '.join(TARGETS)}")
    references: dict[str, tuple[str, ...]] = {}
    for key, value in data.items():
        if key in _MODE_SCALARS:
            continue
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise CatalogError(f"{key} in mode {path.name} must be a list of names")
        for item in value:
            if not item.rstrip("/") or "/" in item.rstrip("/") or "\\" in item:
                raise CatalogError(f"Invalid entry name {item!r} in mode {path.name}")
        references[key] = tuple(value)
    return Mode(
        id=mode_id,
        name=name.strip(),
        description=_optional_text(data, "description", path),
        guidance=_optional_text(data, "guidance", path),
        references=references,
        targets=tuple(targets),
    )


def _optional_text(data: dict, key: str, path: Path) -> str:
    value = data.get(key, "")
    if not isinstance(value, str):
        raise CatalogError(f"{key} in mode {path.name} must be text")
    return value.strip()


def resolve(catalog: Catalog, section: str, written: str) -> Resolution:
    entries = catalog.sections.get(section)
    if entries is None:
        return Resolution(section, written, "missing_section", None)
    name = written.rstrip("/")
    if written.endswith("/"):
        matches = [entry for entry in entries if entry.is_dir and entry.name == name]
    elif Path(name).suffix:
        matches = [entry for entry in entries if not entry.is_dir and entry.name == name]
    else:
        matches = [entry for entry in entries if entry.name == name]
    if not matches:
        return Resolution(section, written, "missing", None)
    return Resolution(section, written, "ok", matches[0])


def mode_resolutions(catalog: Catalog, mode: Mode) -> tuple[Resolution, ...]:
    return tuple(
        resolve(catalog, section, written)
        for section, written_list in mode.references.items()
        for written in written_list
    )


def default_keys(catalog: Catalog, mode: Mode) -> set[Key]:
    return {(r.entry.section, r.entry.name) for r in mode_resolutions(catalog, mode) if r.entry is not None}


def effective_keys(catalog: Catalog, mode: Mode, overrides: dict[Key, bool]) -> set[Key]:
    keys = default_keys(catalog, mode)
    for key, included in overrides.items():
        if included:
            keys.add(key)
        else:
            keys.discard(key)
    return keys


def set_override(overrides: dict[Key, bool], key: Key, included: bool, default_included: bool) -> None:
    if included == default_included:
        overrides.pop(key, None)
    else:
        overrides[key] = included


def target_path(entry: Entry, provider: str = "standard") -> str:
    suffix = "/" if entry.is_dir else ""
    section = "rules" if provider == "claude" and entry.section == "instructions" else entry.section
    return f"{PROVIDER_FOLDERS[provider]}/{section}/{entry.name}{suffix}"


def package_references(catalog: Catalog, mode: Mode, included: set[Key]) -> dict[str, list[str]]:
    """Rebuild a mode's references from the included entries.

    References that do not resolve yet are kept as written, so saving never drops them silently.
    """
    references: dict[str, list[str]] = {}
    for section, entries in catalog.sections.items():
        for entry in entries:
            if (section, entry.name) in included:
                references.setdefault(section, []).append(entry.name + ("/" if entry.is_dir else ""))
    for resolution in mode_resolutions(catalog, mode):
        if resolution.status != "ok":
            references.setdefault(resolution.section, []).append(resolution.written)
    return references


def _toml_string(value: str) -> str:
    if "\n" in value and '"""' not in value and "\\" not in value:
        return f'"""\n{value.rstrip()}\n"""'
    return json.dumps(value, ensure_ascii=False)


def _toml_key(key: str) -> str:
    bare = key.replace("-", "").replace("_", "")
    return key if bare.isalnum() and bare.isascii() else json.dumps(key, ensure_ascii=False)


def dump_mode(mode: Mode, references: dict[str, list[str]]) -> str:
    lines = [f"name = {_toml_string(mode.name)}", f"description = {_toml_string(mode.description)}"]
    if mode.guidance:
        lines.append(f"guidance = {_toml_string(mode.guidance)}")
    for section, items in references.items():
        if items:
            lines.append(f"{_toml_key(section)} = {json.dumps(items, ensure_ascii=False)}")
    lines.append(f"{TARGETS_KEY} = {json.dumps(list(mode.targets), ensure_ascii=False)}")
    return "\n".join(lines) + "\n"


def save_mode(catalog_root: Path, mode: Mode, references: dict[str, list[str]]) -> None:
    destination = catalog_root / MODES_FOLDER / f"{mode.id}.toml"
    temporary = destination.with_suffix(".toml.tmp")
    temporary.write_text(dump_mode(mode, references), encoding="utf-8")
    os.replace(temporary, destination)
