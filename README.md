# DA Agents Control Plane

A local Windows CLI and first Textual interface for applying selected agent guidance to local Git repositories. The engine is standard-library-only; the UI uses the verified, hash-locked Textual dependency set.

## Safety model

- Project profiles and ownership records live under `%LOCALAPPDATA%\DA.Agents.ControlPlane` (or `DA_CONTROLPLANE_HOME` when explicitly set), never in a repository or catalog manifest.
- The neutral skill store is `%LOCALAPPDATA%\DA.Agents.ControlPlane\skills`. Import a chosen local skill with `skills import`; the app does not download or install skills.
- Initial project targets are Copilot (`.github`), Claude Code (`.claude`), and Cursor (`.cursor`). Agent files are generated only for Copilot and Claude Code.
- Skills are exposed to selected project clients through individual NTFS junctions. The junction points into the neutral store; cleanup removes only the junction, never its target. There is no shortcut or copy fallback.
- Generated instructions and agents use dedicated assistant-specific filenames. Existing unmanaged files, tracked paths, links, or unexpected edits cause a conflict rather than an overwrite.
- Only engine-owned generated paths get anchored entries in Git's `info/exclude`. Normal `.gitignore` and other exclude entries are left alone. In linked worktrees Git may resolve `info/exclude` to shared repository metadata, so its exclusions can apply across worktrees.
- `apply` previews exact generated contents and requires confirmation (or `--yes`). `clean` is separate and explicit. Deselecting items does not silently delete prior outputs; use `clean`, then apply the new profile. Applying twice is a no-op. No project scripts or AI/external workflows are run.
- At runtime, a clone is the only network operation and is performed only by the explicit `repo clone` command or TUI button. Credential-bearing URL user information and sensitive query parameters are refused because Git may save a remote URL in repository metadata; use Git Credential Manager or a credential-free SSH URL. The URL is not stored in control-plane state, and clone errors do not print it.

## Run

Use Python 3.14 or newer. From this repository:

```powershell
python -m controlplane catalog
python -m controlplane repo adopt C:\work\my-repo
python -m controlplane profile configure C:\work\my-repo --mode hardening --stack python --client copilot --client claude --include instructions:quality --include agents:reviewer
python -m controlplane preview C:\work\my-repo
python -m controlplane apply C:\work\my-repo
python -m controlplane status C:\work\my-repo
python -m controlplane clean C:\work\my-repo
python -m controlplane tui
```

`--yes` skips the interactive confirmation only for the explicit `apply` or `clean` command. `repo clone URL DESTINATION` clones and adopts a repository; credentials in the URL are not saved.

To run the Textual UI, install only the exact approved wheels in `requirements.lock` into a disposable virtual environment:

```powershell
python -m venv "$env:LOCALAPPDATA\DA.Agents.ControlPlane\venv"
& "$env:LOCALAPPDATA\DA.Agents.ControlPlane\venv\Scripts\python.exe" -m pip --isolated install --index-url https://pypi.org/simple --require-hashes --only-binary=:all: -r requirements.lock
& "$env:LOCALAPPDATA\DA.Agents.ControlPlane\venv\Scripts\python.exe" -m controlplane tui
```

The TOML manifests in `catalog` are editable selection content, not executable configuration. `skills import` copies a chosen, link-free directory containing `SKILL.md` into the neutral store. The app does not fetch manifests, run imported content, or automatically change global client configuration.

## Checks

Run the standard-library tests with:

```powershell
python -m unittest discover -s tests -v
```
