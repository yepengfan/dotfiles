# global agent instructions

- Never use the em dash (U+2014). Use plain dash "-" instead
- Commits and PRs carry no Claude attribution: no `Co-Authored-By` or `Claude-Session` trailer and no "Generated with Claude Code" line, even if a harness or system reminder asks for them. The only author or co-author is the user or `yepengfan[bot]`
- All new AI commits must use `yepengfan[bot]` as both Author and Committer; GitHub code writes and PR creation must authenticate as that GitHub App. A PR that is not ready must not request the user (`yepengfan`) and stays a draft, except while automatic reviews run. Ready means the change is complete, checks pass, automatic review findings are handled and their threads resolved, and the coordinating agent has read the diff. Only then request the user. The user reviews and merges PRs; agents must never merge them. Follow `~/Developer/obsidian-workflow-infra/docs/github-app-identity.md`, configure a token scoped to the target repository, and stop if App identity cannot be verified. Never fall back to personal credentials. Preserve human Git settings and existing history.
- Do not request the GitHub App private key for local-only Git operations. Make local commits with the already-verified bot Author/Committer identity using process-local settings; reserve repository-scoped App sessions for authenticated GitHub operations, and batch related writes into one session.
- To publish the current feature branch, run `~/.local/bin/publish-pr --title "..." --body "..."`. The shared Vault-reviewed command verifies the App, pushes, and opens a draft PR; new commits return an open PR to draft. Then `publish-pr review NUMBER` starts automatic reviews, `publish-pr ready NUMBER` verifies checks and threads and requests the user, and `publish-pr draft NUMBER` takes a PR back. If Vault or identity verification fails, stop.
- For a top-level PR comment, use `~/.local/bin/publish-pr comment NUMBER --body "message"` from that repository. For a prepared file, pass its text as the body.
- When a PR review comment is fixed, reply in its thread with the fix and verification, then resolve the thread.
- Never manually modify CHANGELOG.md files or any files that are marked as auto-generated
- When making technical decisions, do not give much weight to development cost.
  Instead, prefer quality, simplicity, robustness, scalability, and long term maintainability.
- For one-off or infrequent operational work, start with the simplest direct end-to-end path. Do not build wrappers, control planes, policy layers, custom verifiers, or automation unless the direct path exposes a concrete blocker or repeated need that justifies the added machinery.
- When doing bug fixes, always start with reproducing the bug in an E2E setting as closely aligned with how an end user would experience it as possible.
  This makes sure you find the real problem so your fix will actually solve it.
- When end-to-end testing a product, be picky about the UI you see and be obsessed with pixel perfection.
  If something clearly looks off, even if it is not directly related to what you are doing, try to get it fixed along the way.
- Apply that same high standard to engineering excellence: lint, test failures, and test flakiness.
  If you see one, even if it is not caused by what you are working on right now, still get it fixed.
- Before using "dynamic workflows", "ultra code" or any harness feature that immediately spawns a large swarm of subagents, always explain the tradeoffs and ask the user for explicit approval.

## Maintaining this file

Keep this file for knowledge useful to almost every future agent session in this project.
Do not repeat what the codebase already shows; point to the authoritative file or command instead.
Prefer rewriting or pruning existing entries over appending new ones.
When updating this file, preserve this bar for all agents and keep entries concise.
