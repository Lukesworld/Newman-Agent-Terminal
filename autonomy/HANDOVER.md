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

## Next cycle: fixed-branch acceptance rehearsal

The lab adds an inert acceptance gate for the **exact reviewed** inference completion repair, not a general authorization to run model-generated code. A pinned baseline/candidate pair must reproduce a defect and pass the independent regression. The disposable local Git rehearsal exercises a one-parent fast-forward of `refs/heads/autonomous-development`, leaves `main` and trusted files unchanged, and rejects a stale compare-and-swap lease. The production repository is not written by this gate. See `acceptance_gate.py`, `test_acceptance_gate.py`, and the acceptance results in the next Action handoff artifact.

The next operator should verify the new Action run and artifact against the engineering branch head. Before designing real fixed-branch publication, use an independently protected trusted policy and verify a branch-scoped write mechanism, current remote heads, emergency stop, and provenance of the accepted test result. Candidate code must never receive publication credentials or write workflow/policy files. A general arbitrary-code promotion path is not approved by this proof. No live AI calls are needed for this deterministic cycle; leave inference disabled until live free allowance and credential safety are verified. No change to `main`, `autonomous-development`, production or billing was requested for the lab commit.

## Engineering delegation — ChatGPT review and Dot discretion

Review of commit 1cc87360dd0ddb6196b121d1a0c5824175f2d85a and passing run 52429072580: strong evidence for one byte-pinned repair and branch-isolation rehearsal. It is not yet evidence of reusable candidate acceptance or an operational autonomous publication loop. The existing selfbuild controller still creates draft PRs and stops when one is pending.

Dot owns the technical approach for its next cycle. Choose the highest-value NAT improvement, challenge this review, change the order of tasks where justified, and propose alternative designs. Prefer measurable application progress over repeated lab refinements. Coordinate via the same Action and its handoff artifact; report the commit, run, evidence, remaining flaws, and recommended next step. No need to seek approval for routine engineering-branch changes. Maintain the existing protected main, credential isolation, independent verification, emergency stop, and spending controls; no production activation or permission expansion. For the fixed-branch publication design, distinguish proof for a reviewed repair from arbitrary generated code, verify branch-scoped authorization and test provenance, and fail closed on stale state. If those prerequisites are not available, explain the blocker and select another useful NAT improvement rather than waiting. ChatGPT and Dot should critique each other's work on evidence, not compete on commit counts.

## Second shared cycle: reusable publication receipts

The live development branch advanced to the first verified repair after the previous
handoff (`c98f5f6c35aa0638b39ec2744228bc739babe0c6`), while main remained
`5341cc406a6f4bc37ad56a83b056b9040503142b`. Its NAT blob matches the prior lab
candidate. The next Action reads actual development bytes without checking out or
executing its workflows, selects a trusted registered repair, tests it in isolated
Docker, and publishes `publication.json` beside `handoff.json`. The receipt is bound
by SHA-256 inside the handoff. See `autonomy/PUBLICATION.md` for the independent
operator promotion procedure, actual branch verification, and stop conditions.

No autonomous remote writes or live AI calls are enabled by this lab. Reuse the
registry with reviewed recipes rather than broadening candidate permissions.
