# DA Agents Control Plane

A local Windows CLI and first Textual interface for applying selected agent guidance to local Git repositories. The engine is standard-library-only; the UI uses the verified, hash-locked Textual dependency set.

## Safety model

- Project state (the selected mode and per-project overrides) lives under `%LOCALAPPDATA%\DA.Agents.ControlPlane` (or `DA_CONTROLPLANE_HOME` when explicitly set), never in a repository or in the catalog. State written by earlier versions is discarded.
- The catalog is the `catalog` folder. Its sections are the folders directly under it (for example `skills`, `agents`, `instructions`); their entries are the direct children, whose contents are never scanned. Modes are `catalog/modes/<id>.toml` files that list entries by name. The UI reads the folder at every start and on `r`, so adding or removing a folder changes the UI without code changes.
- Name rules in a mode: `name/` must match a folder, `name.ext` must match a file, and `name` matches either.
- Each selected entry becomes a link at `.agents/<section>/<name>` in the repository: an NTFS junction for a folder, a hard link for a file. There is no copy fallback. Hard links require the catalog and the repository to be on the same drive, so editing a linked file edits the catalog file.
- Cleanup removes only links the engine created. Removing a junction never touches its target, and removing a hard link keeps the catalog file.
- Tracked paths, unmanaged files, and links at target paths cause a conflict rather than an overwrite.
- Only engine-owned link paths get anchored entries in Git's `info/exclude`. Normal `.gitignore` and other exclude entries are left alone. In linked worktrees Git may resolve `info/exclude` to shared repository metadata, so its exclusions can apply across worktrees.
- `apply` previews the exact plan and requires confirmation (or `--yes`). `clean` is separate and explicit. Applying twice is a no-op. No project scripts or AI/external workflows are run.
- A mode is a package of catalog entries; its guidance text is not written into repositories.
- Editing a package has two scopes: rewrite the mode file in the catalog (affects every project), or save only for the current project (stored in state; the catalog is not changed).
- At runtime, a clone is the only network operation and is performed only by the explicit `repo clone` command or TUI button. Credential-bearing URL user information, query strings, and fragments are refused because Git may save a remote URL in repository metadata; use Git Credential Manager or a credential-free SSH URL. The URL is not stored in control-plane state, and clone errors do not print it. `repo create` creates a new folder and runs `git init` in it.

## Run

Use Python 3.14 or newer. From this repository:

```powershell
python -m controlplane catalog
python -m controlplane repo adopt C:\work\my-repo
python -m controlplane profile configure C:\work\my-repo --mode hardening --include agents:reviewer
python -m controlplane preview C:\work\my-repo
python -m controlplane apply C:\work\my-repo
python -m controlplane status C:\work\my-repo
python -m controlplane clean C:\work\my-repo
python -m controlplane tui
```

`--yes` skips the interactive confirmation only for the explicit `apply` or `clean` command. `repo clone URL DESTINATION` clones and adopts a repository; credentials in the URL are not saved. `profile configure` sets the mode and stores project overrides for it: `--include` and `--exclude` take `section:name` values.

To run the Textual UI, install only the exact approved wheels in `requirements.lock` into a disposable virtual environment:

```powershell
python -m venv "$env:LOCALAPPDATA\DA.Agents.ControlPlane\venv"
& "$env:LOCALAPPDATA\DA.Agents.ControlPlane\venv\Scripts\python.exe" -m pip --isolated install --index-url https://pypi.org/simple --require-hashes --only-binary=:all: -r requirements.lock
& "$env:LOCALAPPDATA\DA.Agents.ControlPlane\venv\Scripts\python.exe" -m controlplane tui
```

The folder picker opens in `PICKER_START_DIR`, read from the environment or from a `.env` file at the repository root (copy `.env.example`). The file is git-ignored.

The catalog contents are editable selection content, not executable configuration. The app does not fetch catalog content, run it, or change any client configuration outside the repositories you explicitly apply to.

## Checks

Run the standard-library tests with:

```powershell
python -m unittest discover -s tests -v
```
