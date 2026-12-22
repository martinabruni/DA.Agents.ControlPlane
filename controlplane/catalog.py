from dataclasses import dataclass
import os
from pathlib import Path
import re
import stat
import tomllib

from .paths import skill_store


CATALOG_DIRECTORY = Path(__file__).resolve().parent.parent / "catalog"
ITEM_KINDS = ("modes", "stacks", "instructions", "agents")
CLIENTS = ("copilot", "claude", "cursor")
_IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9-]{0,62}\Z")


class CatalogError(ValueError):
    pass


def _is_link_or_reparse(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
    )


@dataclass(frozen=True)
class CatalogItem:
    kind: str
    id: str
    name: str
    description: str
    content: str
    targets: tuple[str, ...] = ()


def validate_identifier(value: str) -> str:
    if not isinstance(value, str) or not _IDENTIFIER.fullmatch(value):
        raise CatalogError("Identifiers must use lowercase letters, digits, and hyphens.")
    return value


def load_catalog(directory: Path = CATALOG_DIRECTORY) -> dict[str, dict[str, CatalogItem]]:
    result: dict[str, dict[str, CatalogItem]] = {kind: {} for kind in ITEM_KINDS}
    for kind in ITEM_KINDS:
        folder = directory / kind
        if not os.path.lexists(folder):
            continue
        if _is_link_or_reparse(folder):
            raise CatalogError(f"Catalog directory is a link: {folder.name}")
        for manifest_path in sorted(folder.glob("*.toml")):
            if _is_link_or_reparse(manifest_path):
                raise CatalogError(f"Catalog manifest is a link: {manifest_path.name}")
            try:
                with manifest_path.open("rb") as stream:
                    data = tomllib.load(stream)
            except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
                raise CatalogError(f"Cannot read catalog manifest {manifest_path.name}: {exc}") from exc
            item_id = validate_identifier(data.get("id"))
            if item_id != manifest_path.stem:
                raise CatalogError(f"Manifest id must match its filename: {manifest_path.name}")
            if item_id in result[kind]:
                raise CatalogError(f"Duplicate catalog item: {kind}:{item_id}")
            if data.get("kind") != kind[:-1]:
                raise CatalogError(f"Wrong kind in catalog manifest: {manifest_path.name}")
            name = data.get("name")
            description = data.get("description", "")
            content = data.get("content")
            targets = data.get("targets", [])
            if not isinstance(name, str) or not name.strip():
                raise CatalogError(f"Missing name in catalog manifest: {manifest_path.name}")
            if not isinstance(description, str) or not isinstance(content, str) or not content.strip():
                raise CatalogError(f"Missing text in catalog manifest: {manifest_path.name}")
            if not isinstance(targets, list) or any(client not in CLIENTS for client in targets):
                raise CatalogError(f"Invalid target clients in catalog manifest: {manifest_path.name}")
            result[kind][item_id] = CatalogItem(
                kind=kind,
                id=item_id,
                name=name.strip(),
                description=description.strip(),
                content=content.strip(),
                targets=tuple(targets),
            )
    return result


def list_skills(store: Path | None = None) -> list[str]:
    root = store or skill_store()
    if not os.path.lexists(root):
        return []
    if _is_link_or_reparse(root):
        raise CatalogError("The neutral skill store must not be a link.")
    skills: list[str] = []
    for entry in sorted(root.iterdir()):
        if _is_link_or_reparse(entry) or not entry.is_dir():
            continue
        try:
            validate_identifier(entry.name)
        except CatalogError:
            continue
        skill_file = entry / "SKILL.md"
        if not _is_link_or_reparse(skill_file) and skill_file.is_file():
            skills.append(entry.name)
    return skills
