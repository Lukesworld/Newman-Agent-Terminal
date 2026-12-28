# Autonomous self-development and public AI integration

NAT now has a self-directed, bounded engineering cycle. The workflow runs at 01:43 and 13:43 UTC (09:43 and 21:43 Perth), and on explicit manual dispatch. It does not run a perpetual VM or consume compute just to remain busy.

* A deterministic source fingerprint and AST check create a repository issue without AI. The first concrete target is inference completion validation. The current editable scope is public nat.py only; the control plane, tests, secrets and permissions are not editable by the model.
* A pending draft PR, closed task, previous per-source attempt or existing UTC daily reservation stops inference. A repository-backed reservation is persisted before the provider is contacted. The shared concurrency group serializes this workflow. Failed reservations are not refunded; inspect failures rather than retrying automatically.
* The direct Cloudflare Workers AI account endpoint receives only public nat.py, the fixed task description and baseline status. GPT-OSS-20B uses low reasoning and a 2,048 completion-token cap. No fallback, paid gateway, arbitrary commands or AI-driven dependencies. Estimated neuron consumption is printed from reported token usage if available. This is a per-workflow call cap, not a global account quota guarantee.
* Proposed code runs only in the pinned offline Docker sandbox. A passing smoke check is not proof of safety. A trusted publication step creates a new branch and draft PR, never writes to main, approves a PR or merges it. The owner reviews and merges; the next new source fingerprint can generate another task.
* Copilot repository instructions and issue handoffs are prepared. Automatic Copilot delegation is disabled until the owner verifies an eligible plan, included AI credits and zero paid overage. Do not assume Copilot Free supports cloud agents.
* The older staged Worker is optional and remains disabled. The direct path avoids its previously inaccessible HTTP endpoint; the old public AI review schedule is removed and its manual workflow is disabled when self-build is enabled.

## Connect once

First inspect and approve PR #2 and merge it into main after the secret-free verification passes. Confirm Workers Free and remaining account-wide allowance, and no paid overage on GitHub/Copilot. Cloudflare's free 10,000-neuron allowance is shared across the account and resets at UTC midnight.

In Termux, use the existing local NAT configuration (direct Workers AI account endpoint, scoped AI token) and authenticated gh CLI. From the integration worktree:

    git fetch origin main
    git switch --detach origin/main
    python3 autonomy/connect.py --confirm-free --enable-pr-creation --activate --run-now

The command checks GitHub identity, repository visibility/admin access and PR creation settings. The GitHub Actions setting permits both PR creation and approval; NAT does not perform approvals. It makes a single local synthetic inference and securely transfers the existing AI token via stdin to a GitHub Actions secret, verifies secret metadata, sets the activation gates, and explicitly dispatches the first real remote cycle. A local probe and a remote cycle consume separate portions of the account's shared allowance. Do not repeatedly run this setup command; if a step fails, inspect the actual blocker first.

    gh run list -R Lukesworld/Newman-Agent-Terminal --workflow selfbuild.yml -L 5
    gh run watch -R Lukesworld/Newman-Agent-Terminal
    gh issue list -R Lukesworld/Newman-Agent-Terminal
    gh pr list -R Lukesworld/Newman-Agent-Terminal

## Stop or rotate

    gh variable set NAT_SELFBUILD_ENABLED -b false -R Lukesworld/Newman-Agent-Terminal
    gh workflow disable selfbuild.yml -R Lukesworld/Newman-Agent-Terminal

Cancel an in-flight run separately if needed. The dedicated Cloudflare token issued December 28 expires January 29, 2027 UTC. Rotate the token securely before expiry. It was displayed in the owner conversation; prefer a newly generated replacement and revoke the old token after verifying the replacement. Never put a credential in public source, issue text or workflow logs.

## Limitations and verification

Secret-free CI verifies the planner, reservation logic, mocked inference transport and existing policy tests. Live end-to-end execution requires the owner to merge, configure the secret and dispatch. A failed task is deliberately not retried; a partially created branch may require manual cleanup. The system reviews one bounded source revision at a time; it is not an unrestricted self-rewriting or multi-agent platform. The scheduler may be delayed or disabled by GitHub policy or repository inactivity; do not use keep-alive workflows to evade provider limits.
