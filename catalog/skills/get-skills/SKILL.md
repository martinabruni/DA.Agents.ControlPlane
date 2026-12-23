---
name: get-skills
description: Install or update every skill source listed in a shell command file globally for Codex, GitHub Copilot, OpenCode, and Claude Code while preserving symlink-based installations. Use whenever the user provides a file containing `npx skills add ...` commands or asks to bulk-install, bulk-update, or synchronize a shared global skill catalog across coding agents. Keep any additional agents already specified, protect real directories, and report successes, failures, and conflicts.
compatibility: Requires Python 3.10+ and Node.js/npm with `npx skills` available. Supports Codex, GitHub Copilot, OpenCode, and Claude Code on Windows, macOS, and Linux.
---

# Manage global agent skills

Use the bundled script to make bulk installation repeatable and safe. It treats the input as a list of shell commands, but executes only `npx skills add` commands; comments and blank lines are ignored.

## Workflow

1. Inspect the supplied file and confirm it contains `npx skills add ...` commands. Do not execute unrelated shell commands from the file.
2. Run:

   ```powershell
   python skills/get-skills/scripts/install_skills.py path\to\skills.sh
   ```

   Use the repository-relative path when the file is in the current workspace.
3. For each source command, preserve its source, skill selection, and existing agent targets. Add global scope and ensure these targets are present:

   - `codex`
   - `github-copilot`
   - `opencode`
   - `claude-code`

   Add `--yes` unless the command already has a confirmation option. Never add `--copy`: the `skills` CLI uses symlinks by default.
4. After all sources have been processed, update all global skills with:

   ```text
   npx skills update --global --yes
   ```

   This catches already-installed skills that are not repeated in the input file.
5. Verify the global listing for every supported agent and inspect each agent's global skill directory:

   | Agent | CLI identifier | Global directory |
   |---|---|---|
   | Codex | `codex` | `~/.codex/skills` |
   | GitHub Copilot | `github-copilot` | `~/.copilot/skills` |
   | OpenCode | `opencode` | `~/.config/opencode/skills` |
   | Claude Code | `claude-code` | `~/.claude/skills` |

6. Report installed or updated sources, failures, and real-directory conflicts without treating one agent as primary.

## Safety rules

- Never execute a line that is not an `npx skills add` command. Reject command substitutions, pipelines, redirections, `;`, `&&`, `||`, and line continuations instead of trying to interpret them.
- Do not delete or replace existing real directories in any supported agent's global skill directory. Report conflicts and continue with other agents and skills.
- Preserve agents already present in a command. Adding the four supported targets is additive; `--agent '*'` and `--all` already cover them.
- Keep symlink behavior: do not pass `--copy`. If the CLI cannot create a symlink, surface the error instead of silently copying files.
- Use the script's non-zero exit status when any source or the final update fails, even if other sources succeed.

## Input examples

```sh
npx skills add vercel-labs/agent-skills --skill frontend-design
npx skills add owner/private-skills --skill "My Skill"
```

The script accepts `#` comments and blank lines. It prints the exact normalized command before execution and emits a final summary suitable for a CI log.

## Completion criteria

- Every valid source command was processed globally for Codex, GitHub Copilot, OpenCode, and Claude Code.
- Existing global skills were updated.
- No real directory was removed or overwritten.
- Final listings and symlink/conflict checks were reported for every supported agent.
