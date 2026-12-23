---
name: merge
description: Merge an already existing GitHub Pull Request only after verifying its state, target branch, CI/CD checks, conflicts, reviews, branch protection, and any linked issue. Use this skill only when the user explicitly invokes it to merge a PR; never invoke it automatically, never create a PR, and never modify application code.
compatibility: Requires access to GitHub through the available integration or an authenticated CLI/API.
user-invocable: true
disable-model-invocation: true
---

# Merge a GitHub Pull Request

Use this skill exclusively for merging an existing GitHub Pull Request. Do not change application code, create a Pull Request, approve reviews, bypass protections, force-push, or manually close an issue that should close through a closing keyword.

## Procedure

1. **Identify the PR.** Resolve the repository and PR number from the user's request. If either is ambiguous, ask for the missing identifier before taking action. Use the available GitHub integration or authenticated CLI/API; do not guess.
2. **Inspect the PR before writing anything.** Confirm that:
   - the PR exists and is open;
   - the target branch exists and is valid;
   - GitHub reports the PR as mergeable and not blocked by a merge conflict;
   - all required CI/CD checks have passed. Treat failed or incomplete required checks as a hard stop; distinguish optional checks in the report;
   - required reviews, dismissed reviews, requested reviewers, and branch-protection requirements are satisfied;
   - the repository policy permits the candidate merge methods;
   - the PR body or timeline contains a reliable closing keyword and linked issue, when available.
3. **Stop on a blocker.** Do not merge when the PR is closed, GitHub reports it as not mergeable, conflicts exist, required checks are failed or incomplete, required reviews/protections are unsatisfied, the target branch is invalid, or the merge method is not authorized. Explain the exact blocker and what human action is needed. Never treat missing data as approval.
4. **Choose the method.** Follow an explicit repository policy or documented project convention. If more than one method is allowed and no clear policy selects one, ask the user whether to use merge commit, squash, or rebase, and wait. Never infer a method from convenience.
5. **Merge only after all gates pass.** Invoke the GitHub merge operation with the selected method and the repository's normal protection rules. Do not use administrative overrides, force options, or bypass parameters.
6. **Verify the result.** Re-fetch the PR and confirm that it is merged. Record the resulting merge commit or squash/rebase commit when GitHub provides it. If the operation fails or the final state is not merged, report the failure without claiming success.
7. **Check the linked issue.** When a reliable closing keyword linked the PR to an issue, re-fetch that issue and report whether GitHub closed it. Do not close it manually merely because the PR merged. If no reliable link is available, report that the issue association could not be verified.
8. **Handle the remote branch.** Delete the remote head branch only when the repository policy explicitly requires it or the user explicitly requests it. Otherwise leave it unchanged. Report it as `mantenuto` only after verifying that it still exists; if it was not re-fetched, report `stato non verificabile`. Never force-delete or force-push.

## Safety and reporting

- Do not reproduce secrets, tokens, credentials, private keys, or other sensitive values from logs, diffs, comments, or API responses. Redact them and report only the relevant state.
- Keep the operation limited to the PR merge and the post-merge verification. Do not modify repository files or unrelated GitHub objects.
- When a gate is blocked, do not continue to later mutating steps.

After either a successful merge or a blocked attempt, report exactly:

```text
PR: <number> (<repository>)
Esito: <merged | non mergiata>
Metodo: <merge commit | squash | rebase | non applicabile>
Commit: <resulting commit SHA/message, if available>
Issue collegata: <issue number/title | non verificabile>
Stato issue: <closed | aperta | non verificabile | non applicabile>
Branch remoto: <eliminato | mantenuto (verificato) | stato non verificabile>
Avvisi: <blockers, optional-check warnings, or other relevant caveats | nessuno>
```
