"""Native Windows folder picker (Esplora file).

Uses the built-in WinForms FolderBrowserDialog through PowerShell, so no new
Python dependency is needed. Values reach PowerShell through environment
variables, never through the command line.

The dialog starts in PICKER_START_DIR (environment variable, then the .env file
at the repository root, then %USERPROFILE%\\source\\repos) unless the field
already points to an existing folder.
"""

from __future__ import annotations

import base64
import os
import subprocess
import sys
from pathlib import Path

START_DIR_KEY = "PICKER_START_DIR"
REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = REPOSITORY_ROOT / ".env"

SCRIPT = r"""
Add-Type -AssemblyName System.Windows.Forms
$dialog = New-Object System.Windows.Forms.FolderBrowserDialog
$dialog.Description = 'Seleziona la cartella del repository'
$dialog.ShowNewFolderButton = ($env:CP_NEW_FOLDER -eq '1')
if ($env:CP_INITIAL -and (Test-Path -LiteralPath $env:CP_INITIAL -PathType Container)) {
    $dialog.SelectedPath = $env:CP_INITIAL
}
if ($dialog.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) {
    Write-Output $dialog.SelectedPath
}
"""


def read_dotenv(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def start_dir() -> str:
    configured = os.environ.get(START_DIR_KEY) or read_dotenv(ENV_FILE).get(START_DIR_KEY)
    return configured or str(Path.home() / "source" / "repos")


def pick_folder(initial: str, allow_new: bool) -> str | None:
    if sys.platform != "win32":
        return None
    dialog_start = initial if initial and Path(initial).is_dir() else start_dir()
    encoded = base64.b64encode(SCRIPT.encode("utf-16-le")).decode("ascii")
    env = {**os.environ, "CP_INITIAL": dialog_start, "CP_NEW_FOLDER": "1" if allow_new else "0"}
    result = subprocess.run(
        ["powershell", "-NoProfile", "-STA", "-EncodedCommand", encoded],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    chosen = result.stdout.strip()
    return chosen or None
