# Newman engineering handover

## Verified starting point
- Repository: https://github.com/Lukesworld/Newman-Agent-Terminal
- Controller engineering branch: `nat-controller-lab-v2`
- Dedicated application development branch: `autonomous-development`
- Protected controller baseline: `main`, commit `5341cc406a6f4bc37ad56a83b056b9040503142b`.
- Tested engineering commit: `3a1624cae0f1cb831082cbbff58fb213d8d62ce5`.
- Engineering workflow: `.github/workflows/controller-lab.yml`; branch pushes trigger verification.
- Passing build: https://github.com/Lukesworld/Newman-Agent-Terminal/actions/runs/52426552723
- The engineering lab compiles code, runs unit/policy tests and isolated Docker smoke tests, and reports architectural findings. It does not currently make inference calls or write branches.
- The tested engineering commit adds fail-closed inference response validation and regression cases. It has not been promoted to main or autonomous-development.

## Assignment for the next engineering operator
Use the existing lab workflow as a remote compute and verification environment to complete the bounded self-development controller. Inspect current branch heads and workflow logs before editing; do not assume this handover is the latest state.

The existing `autonomy/selfbuild.py` plans and reserves one daily inference attempt, but currently stops at an open draft PR and publishes another draft PR. Replace that publication dependency with an optional, independently enforced fixed-branch acceptance path. Routine tested application improvements should not require human PR approval. Keep the trusted controller, acceptance tests, credentials, quota enforcement, emergency stop and workflow execution policy separate from candidate code.

Use GitHub compute for deterministic discovery, tests and benchmarks. Use Cloudflare Workers AI only through the existing bounded inference transport and reservation controls, after verifying available free allowance. No new paid plans, quota circumvention, unbounded loops, credential replication or public exposure. Preserve the current cap until account-wide budget enforcement is verified. Never place credentials in public code, logs, artifacts or handover messages.

For each candidate, require a concrete independently reproducible defect or measurable benefit, an isolated test, and an auditable acceptance result. Reject redundant or failing changes. Experimental workflow definitions may be drafted as inert data and reviewed/tested by a fixed trusted harness; do not let generated code alter execution permissions, secret access, spending controls or invoke arbitrary privileged workflows. Keep main and production protected.

Use the lab branch for controller implementation and CI. Use the dedicated development branch only for bounded, tested application changes. Verify branch isolation and fail-closed behavior before activating a new workflow. Do not claim the controller is operational until a genuine end-to-end run proves it. Report the actual commits, run links, tests, usage and any access or billing blockers. Do not bypass GitHub approval or provider safeguards.

## Outstanding work
- The new automatic fixed-branch acceptance controller is not implemented or verified.
- The lab has not used live Cloudflare inference.
- The application development branch was identical to main when inspected.
- Direct workflow dispatch is unavailable in the current chat's GitHub connector; pushes to the engineering branch have triggered the lab successfully.
- The existing scoped Cloudflare credential was previously displayed in chat; use existing securely configured credentials only after confirming validity, and rotate the exposed credential via a secure process.
