import os
from pathlib import Path


APP_DIRECTORY = "DA.Agents.ControlPlane"


def data_root() -> Path:
    override = os.environ.get("DA_CONTROLPLANE_HOME")
    if override:
        return Path(override).expanduser().absolute()
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        return Path(base) / APP_DIRECTORY if base else Path.home() / "AppData" / "Local" / APP_DIRECTORY
    base = os.environ.get("XDG_DATA_HOME")
    return Path(base) / "da-agents-control-plane" if base else Path.home() / ".local" / "share" / "da-agents-control-plane"


def skill_store() -> Path:
    return data_root() / "skills"


def project_state_directory() -> Path:
    return data_root() / "projects"
