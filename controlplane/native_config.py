"""Translate selected MCP servers and plugins into provider-native configuration."""

from __future__ import annotations

import json
from pathlib import Path
import re

from .catalog import CatalogError, Entry, _is_link_or_reparse


CODEX_CONFIG = ".codex/config.toml"
CLAUDE_MCP = ".mcp.json"
CODEX_MARKETPLACE = ".agents/plugins/marketplace.json"
NATIVE_PATHS = frozenset((CODEX_CONFIG, CLAUDE_MCP, CODEX_MARKETPLACE))
MARKETPLACE_NAME = "da-control-plane"


def _read_object(path: Path) -> dict:
    if _is_link_or_reparse(path) or _is_link_or_reparse(path.parent):
        raise CatalogError(f"Catalog configuration cannot be a link: {path.name}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CatalogError(f"Cannot read catalog configuration: {path.name}") from exc
    if not isinstance(value, dict):
        raise CatalogError(f"Expected a JSON object in {path.name}")
    return value


def _name(value: str) -> str:
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", value):
        raise CatalogError(f"Invalid MCP or plugin name: {value}")
    return value


def plugin_target(entry: Entry, provider: str) -> str | None:
    if not entry.is_dir:
        raise CatalogError(f"A plugin must be a directory: {entry.name}")
    if provider == "standard":
        manifest = entry.path / "plugin.json"
        target = f".agents/plugins/{entry.name}"
    else:
        manifest = entry.path / ".claude-plugin" / "plugin.json"
        target = f".claude/skills/{entry.name}"
    if not manifest.is_file():
        return None
    if _read_object(manifest).get("name") != _name(entry.name):
        raise CatalogError(f"Plugin manifest name differs from catalog entry: {entry.name}")
    return target


def _string_map(value: object) -> bool:
    return isinstance(value, dict) and all(isinstance(k, str) and isinstance(v, str) for k, v in value.items())


def _read_server(entry: Entry) -> tuple[str, dict, dict]:
    if entry.is_dir or entry.path.suffix != ".json":
        raise CatalogError(f"An MCP definition must be a JSON file: {entry.name}")
    name = _name(entry.path.stem)
    source = _read_object(entry.path)
    transport = source.get("type")
    if transport == "stdio":
        if (
            set(source) - {"type", "command", "args", "env"}
            or not isinstance(source.get("command"), str)
            or not source["command"]
            or not isinstance(source.get("args", []), list)
            or not all(isinstance(arg, str) for arg in source.get("args", []))
            or not _string_map(source.get("env", {}))
        ):
            raise CatalogError(f"Invalid stdio MCP definition: {entry.name}")
        standard = {key: value for key, value in source.items() if key != "type"}
        return name, standard, source
    if transport == "streamable-http":
        if (
            set(source) - {"type", "url", "headers"}
            or not isinstance(source.get("url"), str)
            or not source["url"].startswith(("https://", "http://"))
            or not _string_map(source.get("headers", {}))
        ):
            raise CatalogError(f"Invalid HTTP MCP definition: {entry.name}")
        standard = {"url": source["url"]}
        claude = {"type": "http", "url": source["url"]}
        if "headers" in source:
            standard["http_headers"] = source["headers"]
            claude["headers"] = source["headers"]
        return name, standard, claude
    raise CatalogError(f"Unsupported MCP transport in {entry.name}: {transport!r}")


def _toml_value(value: str | list | dict) -> str:
    if isinstance(value, dict):
        items = [f"{json.dumps(key, ensure_ascii=False)} = {json.dumps(item, ensure_ascii=False)}" for key, item in value.items()]
        return "{ " + ", ".join(items) + " }"
    return json.dumps(value, ensure_ascii=False)


def _json_bytes(value: dict) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def native_files(
    entries: tuple[Entry, ...], providers: list[str], links: dict[str, Path], guidance: str = ""
) -> dict[str, bytes]:
    standard_servers = {}
    claude_servers = {}
    for entry in entries:
        if entry.section == "mcp":
            name, standard, claude = _read_server(entry)
            standard_servers[name] = standard
            claude_servers[name] = claude

    files = {}
    if "standard" in providers:
        plugins = {path.name: relative for relative, path in links.items() if relative.startswith(".agents/plugins/")}
        if plugins:
            files[CODEX_MARKETPLACE] = _json_bytes({
                "name": MARKETPLACE_NAME,
                "interface": {"displayName": "DA Control Plane"},
                "plugins": [
                    {
                        "name": name,
                        "source": {"source": "local", "path": f"./{relative}"},
                        "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                        "category": "Productivity",
                    }
                    for name, relative in sorted(plugins.items())
                ],
            })
        tables = []
        if guidance:
            instruction_paths = sorted(relative for relative in links if relative.startswith(".agents/instructions/"))
            if instruction_paths:
                guidance += "\nRead and apply these repository instruction files:\n" + "\n".join(
                    f"- {relative}" for relative in instruction_paths
                )
            tables.append(f"developer_instructions = {_toml_value(guidance)}")
        for name, server in sorted(standard_servers.items()):
            lines = [f"[mcp_servers.{json.dumps(name)}]"]
            lines.extend(f"{key} = {_toml_value(value)}" for key, value in server.items())
            tables.append("\n".join(lines))
        for name in sorted(plugins):
            tables.append(f'[plugins."{name}@{MARKETPLACE_NAME}"]\nenabled = true')
        if tables:
            files[CODEX_CONFIG] = ("\n\n".join(tables) + "\n").encode("utf-8")
    if "claude" in providers and claude_servers:
        files[CLAUDE_MCP] = _json_bytes({"mcpServers": claude_servers})
    return files
