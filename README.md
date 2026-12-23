# DA Agents Control Plane

A local Windows CLI and first Textual interface for applying selected agent guidance to local Git repositories. The engine is standard-library-only; the UI uses the verified, hash-locked Textual dependency set.

## Safety model

- Project state (the selected mode and per-project overrides) lives under `%LOCALAPPDATA%\DA.Agents.ControlPlane` (or `DA_CONTROLPLANE_HOME` when explicitly set), never in a repository or in the catalog. State written by earlier versions is discarded.
- The catalog is the `catalog` folder. Its sections are the folders directly under it (for example `skills`, `agents`, `instructions`); their entries are the direct children, whose contents are never scanned. Modes are `catalog/modes/<id>.toml` files that list entries by name. The UI reads the folder at every start and on `r`, so adding or removing a folder changes the UI without code changes.
- Name rules in a mode: `name/` must match a folder, `name.ext` must match a file, and `name` matches either.
- Selected skills, agents and instructions become links for every enabled provider: Standard uses `.agents/<section>/<name>` and Claude uses `.claude/<section>/<name>` (instructions go under `.claude/rules/`). Both providers can be enabled simultaneously. Existing projects default to Standard. Folder links are NTFS junctions and file links are hard links. There is no copy fallback. Hard links require the catalog and the repository to be on the same drive, so editing a linked file edits the catalog file.
- The `mcp` and `plugins` sections use provider-native paths and configuration files. Generated files are owned by the engine and checked by content hash before updates or cleanup. Existing unmanaged, tracked or externally modified configuration files cause a conflict. `apply` and `clean` preserve the same ownership and Git exclude behavior for these files as for catalog links.
- Apply and cleanup remove deselected engine-owned links, then remove empty provider section directories and provider roots. Removing a junction never touches its target, and removing a hard link keeps the catalog file.
- Tracked paths, unmanaged files, and links at target paths cause a conflict rather than an overwrite.
- Engine-owned link and generated configuration paths get anchored entries in Git's `info/exclude`. Normal `.gitignore` and other exclude entries are left alone. In linked worktrees Git may resolve `info/exclude` to shared repository metadata, so its exclusions can apply across worktrees.
- `apply` previews the exact plan and requires confirmation (or `--yes`). `clean` is separate and explicit. Applying twice is a no-op. No project scripts or AI/external workflows are run.
- A mode is a package of catalog entries. When it declares `guidance`, the Standard provider includes that guidance and references to its selected instruction files in the native Codex `developer_instructions` setting. Claude receives the selected instruction files under `.claude/rules/`.
- Editing a package has two scopes: rewrite the mode file in the catalog (affects every project), or save only for the current project (stored in state; the catalog is not changed).
- Network operations are initiated explicitly by `repo clone` (or its TUI button) and `update-skills`. Credential-bearing URL user information, query strings, and fragments are refused for cloning because Git may save a remote URL in repository metadata. Use Git Credential Manager or a credential-free SSH URL. The URL is not stored in control-plane state, and clone errors do not print it. `repo create` creates a new folder and runs `git init` in it.

## Run

Use Python 3.14 or newer. From this repository:

```powershell
python -m controlplane catalog
python -m controlplane update-skills --list
python -m controlplane update-skills domain-modeling
python -m controlplane update-skills
python -m controlplane repo adopt C:\work\my-repo
python -m controlplane profile configure C:\work\my-repo --mode hardening --include agents:reviewer
python -m controlplane profile configure C:\work\my-repo --mode hardening --providers standard claude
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

The catalog contents are editable selection content. `update-skills` requires Node.js and npm, fetches the external skills registered in `catalog/skill-sources.toml` through `npx skills@latest`, and replaces their catalog directories after successful downloads. Existing junctions pick up the new contents. Omit a skill from the manifest to manage it manually. Review the catalog changes with Git, since refreshing a registered skill replaces its contents with the upstream version. The `--list` option lists registered sources without fetching anything.

## Native MCP servers and plugins

- Add one JSON file per server under `catalog/mcp/`, using the file name as its server name. HTTP definitions use `type: "streamable-http"` and `url` (optional `headers`). Local definitions use `type: "stdio"`, `command`, optional `args`, and optional `env`. Prefer OAuth or client-supported authentication for credentials. Selected servers are composed into `.codex/config.toml` and `.mcp.json` for the enabled providers.
- Add plugin packages under `catalog/plugins/`. The package must contain a `plugin.json` with the matching name for Standard support and `.claude-plugin/plugin.json` for Claude support. Standard links the package under `.agents/plugins/`, creates a project marketplace and enables the plugin in `.codex/config.toml`. Claude links the native package under `.claude/skills/`. A provider without a matching manifest skips the plugin.
- Client trust, authentication and any client-side plugin loading or installation prompt are handled by Codex or Claude. Reopen or start a new session after applying a changed plugin selection. If a target native configuration file already exists outside engine ownership, `apply` reports a conflict. It can update files created by the engine and removes them on deselection or `clean`.

The `mvp` mode selects Context7 via its hosted OAuth MCP endpoint and directs Codex to its linked instruction files. Chrome DevTools is available as an optional plugin in the catalog.

In the TUI, click **Riavvia** in the footer or press `Ctrl+R` to restart the application process in the current terminal window, retaining the window position and size.

## Checks

Run the standard-library tests with:

```powershell
python -m unittest discover -s tests -v
```
