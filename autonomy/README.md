# NAT autonomous engineering — free-tier-first

This adds a daily, autonomous repository maintenance cycle to the existing NAT repository. It does not replace nat.py or the manual agent workflow.

## Operating policy

- Default OFF: both NAT_AUTONOMY_ENABLED and NAT_ZERO_SPEND_CONFIRMED must be true before any runner starts.
- One scheduled standard ubuntu-latest job daily, 10-minute timeout, no reruns (attempt 1 only), no job matrix, no artifact upload or caches, read-only repository token.
- Maximum scheduled allowance for this workflow alone: 310 runner-minutes in a 31-day month, excluding manual runs/other workflows. Actual account-wide usage can differ.
- Baseline and proposed nat.py are tested in a separate restricted Docker container: network disabled, read-only mount, no credentials or Docker socket, 256 MB, 1 CPU, 64 processes, 90-second test timeout.
- Optional AI: one review request per UTC day, one exact unique text replacement, 20 KB source, 1,024 output tokens. It cannot run arbitrary model-supplied commands. Proposals appear in the private Actions run summary; no automatic commits, merges, releases or deployments. Smoke tests are a limited regression gate, not proof that code is safe.
- Any AI/network/quota error ends the review cycle; no provider fallback, retry loop or plan upgrade. The next scheduled run remains independent.
- No Browser.lol session spoofing, persistent runner services or unrelated compute.

## Activate after reviewing this branch

1. Verify GitHub account billing and create an Actions budget that stops paid usage at $0 (not merely alerts). Check actual included balance, current-cycle metered usage and all overlapping budgets. Do not enable if a true hard stop is unavailable or cannot be verified. See https://docs.github.com/en/billing/concepts/budgets-and-alerts . Keep Cloudflare Workers on the Free plan; never enable metered inference, credits or Paid Workers for this service. Account-wide usage is shared; these local caps are not provider billing guarantees.
2. Review and merge the PR. The daily workflow is scheduled on the default branch. Set repository Actions variables NAT_ZERO_SPEND_CONFIRMED=true and NAT_AUTONOMY_ENABLED=true only after step 1.
3. Deterministic checks need no AI credentials. For a local policy check, run python3 autonomy/run.py --self-test. For local sandbox checks, on Linux with Docker run docker pull python:3.12-slim then python3 autonomy/run.py.
4. Optional AI edge: create a new Worker, separate from the current worker.js, using edge.mjs as the module. Configure a Workers AI binding AI, SQLite-backed Durable Object class DailyBudget with namespace binding BUDGET (new SQLite class migration), variable FREE_TIER_CONFIRMED=true, and encrypted secret AUTONOMY_TOKEN (unique random secret, never commit). Use the current Cloudflare cf CLI project configuration or API deployment guidance: https://developers.cloudflare.com/cf/projects/ . Check Workers Free and model availability before deploying; model errors stop the cycle. The Worker does not call GitHub, need a GitHub PAT, or keep a compute process alive.
5. Set GitHub Actions secrets AUTONOMY_URL to that trusted Worker's HTTPS /review URL and AUTONOMY_TOKEN to the same secret. Set NAT_AUTONOMY_AI_ENABLED=true only if you consent to sending the committed nat.py source to Workers AI. Do not store credentials in source. GET /status with the same Bearer secret reports whether today's inference slot is reserved.
6. Read results in the Actions run summary. Review any candidate before applying it. For an optional manual test after activation, use the workflow_dispatch button; each manual invocation can consume up to 10 additional minutes, so avoid repeated runs. Stop by setting NAT_AUTONOMY_ENABLED=false, disabling the workflow and cancelling any active run. Disable optional edge inference by setting FREE_TIER_CONFIRMED=false.

This is a bounded self-review and candidate-validation system, not an unrestricted self-modifying operating system. It is designed for a real software project, with human approval for code adoption. The existing manual agent workflow is independent and may consume additional account quota.
