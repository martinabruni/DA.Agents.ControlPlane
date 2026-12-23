# Orchestration

## 1. Applicability and consent

Apply this procedure when using `/implement` or `/implement-spec`, or when the request involves many changes or research tasks. Assess the work required, not just the presence of keywords. A narrowly scoped change or a direct read does not require orchestration.

Use `ask_user` to ask whether the user wants to parallelize agent work, offering "Parallelize with child sessions" and "Continue only in this conversation". Briefly explain that the first option creates isolated worktrees and incurs additional usage.

If the user chooses to continue only in this conversation, end the procedure here: perform the work in the current session without applying the remaining steps or delegating to other agents. Continue with the remaining steps only after receiving consent to parallelize.

## 2. Worktree base

Read the current branch and Git status without changing them. Use `ask_user` to ask which branch to base the worktrees on, offering the current branch and `dev` (a single option if they are the same); allow another branch through a freeform answer.

Verify that the chosen reference exists and record the base branch and commit. Report any uncommitted changes: a worktree created from a branch does not inherit them. If the task requires them, ask how to include them before proceeding; preserve the user's checkout.

Choosing the base authorizes creating child-session worktrees, not switching the current session's branch. Pass the explicitly chosen reference as `base_branch` to `create_session`, with `workspace_type: "worktree"`.

## 3. Todos and dependencies

Create todos in the session database through `sql`, using the existing `todos` and `todo_deps` tables. Each todo must have a stable ID, a bounded objective, the files or area it owns, the expected result, and verifiable completion criteria.

Separate the work into independent and dependent tasks. Record every actual prerequisite in `todo_deps` after inserting both todos. List order does not constitute a dependency. Avoid cycles and concurrent tasks with overlapping changes; when tasks share files or contracts, define a dependency or explicitly separate ownership.

Before starting agents, present the breakdown, dependencies, and tasks that can start together. For each task, record the selected configuration, child session ID, branch, worktree path, and resulting commits in an additional database table. This inventory also defines the scope of later cleanup.

## 4. Per-task configuration

For each task, before creating its child session, use `ask_user` to ask for the model, reasoning effort, and context window, one question at a time. Propose these values as defaults to confirm, not as already authorized choices:

| Setting          | Default               | Value for `create_session.kickoff`       |
| ---------------- | --------------------- | --------------------------------------- |
| Model            | Claude Haiku 5.5      | `model`: Claude Haiku 5.5 ID from host   |
| Reasoning effort | High                  | `reasoning_effort: "high"`               |
| Context window   | Long (1M tokens)      | `context_tier: "long_context"`           |

Resolve the exact model ID from the session host's available models. Record the answers for each task. If the chosen combination is unavailable, report the limitation and ask for a supported combination rather than silently substituting values.

## 5. Starting and unblocking child sessions

For each ready task, meaning all its prerequisites are complete, create a distinct child session through `create_session`, coordinated with this conversation, in the relevant repository and with an isolated worktree from the agreed base. Pass the confirmed configuration in `kickoff` and enable completion notifications with `notify_on_idle`.

Provide a self-contained prompt: the user's request relevant to the task, objective, file ownership, available prerequisites, completion criteria, and result to report. Child sessions perform their assigned task without opening further sessions or repeating this procedure. Use child sessions, not subagents sharing the same workspace.

Start ready independent tasks together. Set `in_progress` when a task starts. On completion notification, read the session's result and check the criteria before setting `done`: an idle session does not prove completion.

When a dependent task becomes unblocked, create a new child session for it as well, using the confirmed configuration. Make all prerequisite results available in its worktree before it starts working: use commits from the child-session branches, integrating them into the dependent worktree in dependency order when necessary. Preserve the chosen base and record integrated commits; avoid duplicate integrations. For research, pass the relevant result without requiring an unnecessary commit.

Intermediate commits and merges require explicit authorization. Before the required operation, ask for it, identifying the source branches, destination, and purpose; consent to parallelize alone does not authorize them. If conflicts arise, preserve both intentions and ask the user whenever resolution requires a behavioral decision.

If a task fails or requires input, record the blocker and keep its dependents blocked; let independent tasks continue. Read the question from the child session and relay it through the session input tools when a user decision is needed. Repeat starting tasks, collecting results, and unblocking dependents until no tasks remain. Report blockers rather than treating blocked tasks as complete.

## 6. Destination and final merge

Once all tasks are complete and their results verified, use `ask_user` to ask where to integrate the work: the main session's current branch, a new branch, or another branch through a freeform answer. Read the current branch again, since it may have changed during the work; ask for the name if creating a new branch.

Present the sources and destination and obtain explicit authorization for the merge and any commits still required. Integrate all results in dependency order, accounting for prerequisite commits already present in dependent branches. Preserve pre-existing checkout changes and pause integration if they interfere.

Verify the integrated result using the verification skills required by `AGENTS.md` and the checks for the affected domains. The merge is complete only when all results are present at the destination and the required checks have completed; report checks that are blocked or cannot be run.

## 7. Cleanup consent

Only after the merge is complete, use `ask_user` to ask whether the user wants to clean up the worktrees, explaining that all child sessions used will be archived and their worktrees and branches created for this orchestration will be removed.

If the user declines, preserve the sessions, worktrees, and branches. If they agree, proceed to the next step.

## 8. Archiving and removal

Use the task inventory to identify all and only the child sessions and branches/worktrees created by this orchestration, including those used for attempts or blocked tasks. Before removing them, verify that they have no ongoing work, uncommitted changes, or unpreserved results. Also preserve at the agreed destination any research artifacts that would otherwise be lost.

Archive each child session through `archive_session`, respecting its preconditions. Archiving already removes the local worktree where applicable: verify the outcome before attempting additional removal. If a session cannot be archived, report the reason and preserve its resources.

Remove any remaining worktrees with `git worktree remove` at the exact inventoried path, only if clean. Delete branches created for child sessions with `git branch -d`, after verifying that their commits are integrated and they are not in use by other worktrees. If Git refuses, report the blocker and ask for guidance before forcing deletion.

Preserve the base branch, destination branch, main session's checkout, and every resource not in the inventory. Finish by verifying that all child sessions are archived and all their branches/worktrees are removed; report separately any resources that could not be cleaned up.
