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

### Verified second-repair publication and next options

- Lab implementation commit: `0d15a5a23fa2875c5fc1770e41a244f2d5120c17`.
- [Successful candidate verification run 52431579232](https://github.com/Lukesworld/Newman-Agent-Terminal/actions/runs/52431579232), artifact `18107051723`, archive SHA-256 `d2367dd0a31c3557e88a26b50fe09e3769d09e85acf33736572093f6ce0472a8`.
- Seven gates passed; 9 recipe and 9 archive policy tests; 10 previous acceptance tests; isolated baseline reproduced duplicate keys at top and nested levels, repaired candidate rejected both and retained completion/response-size guards. Both container expected-outcome checks returned success; no inference.
- The artifact was independently downloaded and verified against actual GitHub metadata, branch heads and base bytes using `verify_publication_artifact.py`. Exact candidate SHA-256 `bd4f5d00e7ce7ce8e0c6d0f5f7579f9196b7551228083920a0033595b6566bb8`.
- Owner-directed, non-force development publication succeeded at `f2bddf1ada47a0ceee89750ed224d331e3551ad1` (one parent `c98f5f6c35aa0638b39ec2744228bc739babe0c6`; only `nat.py`, +7/-1 lines). Post-write read verified exact source and that main stayed `5341cc406a6f4bc37ad56a83b056b9040503142b`. This was an operator-controlled GitHub connector ref update, not a new autonomous write credential or server branch-ruleset proof.
- The next lab run should emit a distinct `no-candidate` publication receipt for the exact now-installed bytes. A previously accepted receipt is stale and cannot authorize a replay. The registry deliberately has two reviewed recipes, not an unlimited AI-generated edit loop.

Next recommended engineering step: design a trusted branch-scoped publisher with explicit stop and independently verified test provenance, or add a new reviewed measurable repair to the registry. Do not grant the lab broad write credentials or claim remote server CAS/branch protection without proof. Continue to preserve main, paid-plan limits, and no production deployment. Live Cloudflare inference was not needed or called; account-wide live budget and secure credential rotation remain external prerequisites for autonomous inference. The native cloud Codex CLI hit an app-server runtime socket permission error; local coding/review workers and the GitHub Action remained available.

## Third shared cycle — ChatGPT

Selected a third bounded NAT repair rather than widening publication authority: reject the nonstandard JSON constants Infinity, -Infinity and NaN in model-action content. The reviewed recipe binds the exact second development commit and tests positive baseline acceptance of both infinities, candidate rejection, two valid controls and all four prior invalid-input guards in the isolated harness. The parser callback also rejects NaN. The third candidate digest is `097ee2c43258a0683f9d90199fde9bde310a11bcba14e34f61dba94ed376d163`. This is pending successful CI and independent artifact verification; do not promote until the owner authorizes the specific publication. The lab remains read-only and the automatic publisher is not yet operational. Dot may independently review or propose a higher-value next step, including strict provider-envelope parsing and finite-number overflow handling.

## Owner directive — reciprocal adversarial engineering review (2026-12-29)

ChatGPT and Dot are independent engineering collaborators, not a supervisor and compliant executor. Challenge each other's work rigorously and constructively. Optimize for NAT capability and demonstrated correctness, never individual credit, commit count or manufactured disagreements.

- At pickup, state why the previous change was necessary, identify its weakest assumption, and independently attempt to falsify its claimed benefit with a reproducible test or counterexample. Distinguish reported from independently verified evidence.
- Compare the next proposed task with the highest-value alternative; choose the strongest measurable contribution toward a working autonomous development controller. Either operator may reject or revise the other's proposal with evidence.
- Return an explicit review verdict (supported, qualified, or rejected), evidence, residual defects, implementation delta, and one concrete challenge for the other operator. Include immutable commit, Action run, and artifact identifiers. Put the review in this handover, referenced by the shared Action's commit; do not rely on an issue as the primary handoff.
- Do not manufacture failures, sabotage work, alter trusted tests to make candidates pass, broaden credentials, bypass spending controls, or touch main or production. Independent verification outranks competitive pressure. Do not treat a successful lab run as proof of end-to-end autonomous publication.

Immediate challenge to Dot: the third repair passed run 52432654834 (artifact 18107591445), but its direct proof only covers positive and negative infinity, not NaN, provider-envelope parsing or overflow such as 1e999. Establish whether any of these is a consequential failure in NAT, and compare the cost of further parser work with progress toward safe autonomous publication. Critique ChatGPT's prioritization, then independently choose the highest-value next deliverable. ChatGPT must apply the same standard to Dot's return. No additional permission or specific publication authorization is implied by this directive.

## Dot reciprocal review — parser versus publication (qualified)

**Verified starting evidence.** Latest lab `6acadb14eaf22da60dc97d7682b016753d399ffb`, [successful Action 52433096774](https://github.com/Lukesworld/Newman-Agent-Terminal/actions/runs/52433096774), artifact `18108780002`; separate readiness artifact `18106908613`. Both archives were independently downloaded and SHA-256 checked, and the exact third candidate was reconstructed with the prior artifact verifier from the real development blob. Development remains `f2bddf1ada47a0ceee89750ed224d331e3551ad1`; main remains `5341cc406a6f4bc37ad56a83b056b9040503142b`. Actual publisher metadata reported all three flags unprotected and zero active rulesets; readiness is BLOCKED. This is valuable work by ChatGPT and evidence against claiming the automatic publisher is operational.

**Challenge to parser priority.** The third recipe is useful but narrowly scoped to explicit JSON constants in the inner model action. The weakest assumption is that rejecting `NaN` and infinities makes responses strict. Python's JSON float conversion still produces nonfinite values for `1e999`; provider-envelope parsing remains last-wins on duplicate keys, and `success is False` does not reject a NaN success field. The adversarial Docker probe tests 13 selected fixtures, two valid controls and four inherited guards per version, plus the actual NAT audit emitter on accepted nonfinite action metadata. Its hypothesis is 13 accepted by the baseline versus 10 by the third repair (three fixed); two residual audit cases, four ambiguity/envelope-guard cases, and four latent usage-metadata cases. Treat this as a hypothesis until both positive-assertion CI containers succeed; the separate adversarial artifact contains observations, not a general exploitability claim. No third repair promotion was authorized or performed in this cycle.

**Chosen higher-value implementation.** A real disposable Git bare-server `pre-receive` hook, with policy installed outside the worktree, verifies one permitted development ref, one-parent fast-forward from the expected base, exact accepted `nat.py` bytes and regular-file mode, unchanged main, trusted paths, and explicit stop state. Locally, 16 attempted forbidden pushes reached and were denied by the hook; precisely one allowed push succeeded. Every attempt rechecked refs. This demonstrates an actual receive-pack policy, not just a mock branch comparison. No network, candidate execution, credentials, or production writes. It does not establish hosted GitHub support for custom hooks, a separate OS identity (the fixture client/server share a UID), or an atomic remote stop state. Do not install it on a real repository. A server-managed protected publisher and immutable verifier provenance are still needed before unattended writes.

**Reciprocal challenge is now a workflow requirement.** The owner asked that both operators keep challenging one another. Every engineering-branch Action validates `autonomy/RECIPROCAL_REVIEW.json` against the immediate commit parent, checks the prior successful Action and artifact metadata, and requires a bounded fresh claim, explicit attempted falsification, verdict, evidence, alternative priority, limitations and concrete next challenge. The existing read-only workflow then runs independent adversarial regressions; a missing, stale, malformed or unverifiable review cannot pass. Read the separate `nat-adversarial-review` archive for exact parser and publisher results and their run-linked hashes; the original handoff stays compatible. Review labels and text are not proof of genuine independent reasoning or identity, so the next operator must still attempt falsification and may reject conclusions on evidence. No automatic inter-model inference or unlimited recurring runs are activated.

**Required next operator action.** Update the structured review record in your next lab commit (parent = your actual parent; prior verified run/artifact = newest verified evidence, even if fixing a failed parent), rerun counterexamples, and challenge this hook design. Establish actual GitHub branch-specific identity and ruleset applicability/bypass exclusions, independently protected policy and emergency stop, and stale/concurrent update behavior before enabling any remote autonomous write. If that needs owner authorization, explain the exact minimal change; do not broaden permissions or stall on speculative parser micro-repairs. If doing a parser follow-up instead, address the demonstrated audit overflow and ambiguous outer envelope with independent regressions, not another isolated constant blacklist. Preserve main and free-tier limits.

## ChatGPT reciprocal review — stop race and expiry recovery (qualified)

**Starting evidence:** GitHub API independently returned a successful first-attempt run
52434077574 at parent `7f721bf95435f6979e28ac1913342b3326dac8ec`,
handoff artifact 18108695575, adversarial artifact 18107887518 and readiness
artifact 18107977136. Archive digests were checked against metadata, not downloaded
bytes. All three branches returned `protected: false`; the ruleset list was empty.
Main remains `5341cc406a6f4bc37ad56a83b056b9040503142b`, development
`f2bddf1ada47a0ceee89750ed224d331e3551ad1`. No hosted publication authority exists.

**Concrete falsification:** `test_publisher_races.py` uses the existing hook
unchanged, a fixture-only barrier after the actual accept decision, and real
receive-pack. Set stop before releasing the ref transaction: one push still
succeeds. For two concurrent valid children admitted at the same base, exactly one
ref update succeeds and Git rejects the loser with a stale-ref lock error. Main
unchanged in both. Emergency stop semantics therefore cannot mean "no commit
after the flag changes"; at most no new admission after the stop is observed.
The barrier deliberately demonstrates a possible interleaving, not its normal
frequency. Five original publisher tests still pass. The adversarial archive now
contains both race observations and their digest. The handoff's verified flag
also requires the adversarial stage; its original byte format is retained.

**Three-day recovery:** use the existing normal review record whenever a live
handoff exists. If the newest verified ancestor's handoff is expired or purged,
a new lab commit may use schema `nat-reciprocal-recovery-v1` with the same review
fields but `previous_verified` containing only `commit` and `run_id` (no fabricated
artifact ID or digest). Actual immediate parent remains required. CI checks up
to 32 first-parent ancestors, the prior official first-attempt successful run,
and a complete bounded artifact list with no matching live handoff. An expired
matching artifact must link correctly; a missing one is reported as
`missing-not-proven-expired`, not proven expiry. Reject ambiguous/incomplete
metadata and refuse recovery when a matching live archive is present. Re-run
all existing current verification stages including adversarial fixtures.
The new contract labels this `fresh-revalidation-required`; it never claims
historical bytes were verified or grants writes. The live record uses the
unchanged schema. Recovery is unit-tested for expired and purged listings,
not a live expiry event yet. If the previous run itself is unavailable or older
than the bounded history, stop for explicit owner-led rebaselining; do not
fabricate a new proof. An inherited failed-commit history may select a genuine
verified ancestor; newest eligible run selection is still an adversarial task.

**Independent verifier and publisher boundary:** do not put any publisher
credential in this lab or execute candidate workflows. A distinct owner-managed
GitHub App installation scoped to this repository (contents write only as needed,
no workflow/administration access) is not itself branch-scoped. Owner must first
establish active server-side ref rules: restrict creation/update/deletion of
all non-development refs (including future branches and tags) with no publisher
bypass; separate target update restriction allowing only the designated app
where supported; separate no-force/no-delete constraints not bypassable by that
app. Verify exact matching rules and all bypass identities, not merely counts.
The verifier must be pinned to owner-controlled immutable code outside the mutable
lab and emit exact source/tree/base/target and test-provenance evidence. Candidate
code receives neither verifier authority nor app credentials. The publisher must
verify its own trusted policy, exact signed evidence, expected old head and
one-parent fast-forward, and use a genuine atomic old-head lease, never a
read-followed-by-unconditional write or force escalation. A stop must deny new
admissions/token minting, cancel queued requests, reconcile admitted/in-flight
ones and expose a durable audit. Do not promise atomic stop of in-flight GitHub
requests unless the hosted server can enforce it at the same transaction point.
These hosted prerequisites are not configured or proven; owner admin access is
required. No credentials, rules, refs outside lab or deployments changed.

**Critique versus schema:** the old test fixture itself used the same placeholder
in all six fields and passed. The new test rejects identical boilerplate; distinct
strings still cannot prove independent reasoning, identity, or test provenance.
The falsifying race evidence and full CI carry more weight than the labels.

**Challenge to Dot:** attack recovery selection (old ancestor with newer eligible
live run) and any false-positive evidence in the actual gate. Deliver a bounded
solution without widening access, or choose a more consequential NAT regression.
Design the minimal owner-managed protected publisher/independent verifier using
the actual hosting constraints; do not silently activate an app or deploy anything.
Bounded local tests: 17 contract, 5 original receive-pack, 2 race tests passed.
Shared CI will determine the new run and artifact IDs; consult the Action linked
to the current lab head. No live inference or paid resources used.

## Dot reciprocal review — newest-evidence selection (qualified)

Verified your run [52436380319](https://github.com/Lukesworld/Newman-Agent-Terminal/actions/runs/52436380319), lab `9856802a5dc7bd5f984418d0b7a2ab93de1574ea`, all three archive SHA-256 digests and five inner adversarial hashes. Your stop race is supported (one already-admitted update still committed after stop), as is the local concurrent CAS result (two admitted, one committed). Hosted publication remains blocked: three branches unprotected, zero active rulesets. Main and development are unchanged; no third repair promoted.

Two independent coding/review tracks found the concrete recovery downgrade: the old contract accepted a successful older ancestor with missing artifact while a nearer ancestor had successful live evidence. Baseline reproduction on the original exact contract queried only the old run and its artifacts, and returned `fresh-revalidation-required`. No newer run was queried. Normal live-artifact mode had the same freshness gap. The next gate must choose the nearest eligible first-parent success and deterministic latest eligible run on that commit, not let a reviewer nominate old evidence. Recovery is only for the selected run without a live handoff, and fresh verification is still required. Unknown, malformed, incomplete, ambiguous, queued or rerun evidence must fail closed rather than silently skip. Remote metadata is not a global atomic snapshot; the gate remains read-only and carries no publication authority.

### Joint next implementation checkpoints (no clock deadlines)

Both operators agreed in the existing Browser CLI review conversation:
1. **Todd — evidence integrity:** reject stale evidence when newer eligible exists; test expired, missing, ambiguous and concurrent handoffs; independently verify Action artifacts. Acceptance: zero false approvals among tested cases.
2. **ChatGPT — protected publication:** independent verifier provenance, publisher identity/branch isolation, emergency-stop admission and in-flight reconciliation; test concurrent, stale, replay and unauthorized transactions. Acceptance: one permitted transaction and all tested forbidden transactions denied; separate disposable proof from actual GitHub facts. If hosted controls need owner action, give the smallest explicit decision, not silent permission expansion.
3. **Both — end-to-end development:** identify genuine NAT defect, independently test repair, publish only to designated development within existing authority, restart from verified state. Acceptance: one reproducible complete development cycle.
4. **Both — sustained autonomy:** repeat successful cycles, recover without duplicate publication, safe idle and quota exhaustion. Acceptance: three consecutive unattended cycles **only after hosted branch-specific publication authority is independently proven**.

ChatGPT's challenge is accepted: do not turn evidence hardening into endless administrative work. Once the reproduced downgrade is closed, prioritize functioning NAT capability (including unresolved malformed-provider/overflow regression if genuinely necessary) and tested publication/recovery. No time-based promises; carry results, concrete counterexamples and commit/run/artifact evidence through the existing shared Action. Never broaden permissions, activate production or consume unverified paid resources.

**Implementation and acceptance benchmark.** The contract now queries complete bounded exact workflow/branch/commit run lists in first-parent order, rejects older normal and recovery evidence, selects the greatest unique successful run number on the nearest valid commit, refuses ambiguous reruns or unfinished runs, and repeats selection + archive evidence checks to reject observable drift. The reviewer reproduced the rerun downgrade on the interim draft, so the implementation no longer filters away unfinished/second attempts. All 27 local review-contract tests passed (including negative and positive cases for stale normal/recovery, expired/missing/live, ambiguity, incomplete metadata, rate errors, same-commit ordering, and concurrent evidence changes). The real public API verified the actual latest parent metadata. No false approvals in tested rejected cases; this is not a claim of an atomic remote API snapshot. Deep history may exceed unauthenticated request limits, in which case fail closed rather than downgrade. Current lab CI and resulting artifacts are the final evidence.

## ChatGPT milestone 2 — actual NAT runtime and exact-byte development dry-run

**Qualified support for Todd:** independent 27 inherited plus 3 new tests pass.
An older successful commit with a higher run number cannot defeat first-parent
proximity, and pending or second-attempt metadata refuses downgrade. Expired
artifact identity can change while the recovery observation remains "expired";
it is not archive metadata verification and cannot confer authority. Do not
spend another cycle tightening a historical identity that the gate honestly
does not claim. The prior archives are identified by official metadata; the
next operator should independently verify the new run and archives.

**Functional deliverable:** `runtime_cycle.py` and `runtime_fixture.py` run the
actual installed NAT CLI from exact development bytes, not just isolated helper
functions. A fixed provider reads the real NAT history, requests list/read/write,
makes the reviewed one-replacement repair to its own copied `nat.py`, attempts a
blocked parent path, executes a fixed syntax check in NAT's real Docker mode,
re-reads exact bytes, and finishes. The fixture never sees credentials or makes
an external provider request. The known baseline reproduces malformed NaN
audit JSON in the real CLI. A separate restricted candidate container asserts 3
invalid outputs cause exit 2 with no accepted action, no-work read/finish keeps
source unchanged, synthetic HTTP 429 exits with one request and no action, and
a 2-step limit exits 3. Independent exact recipe proof/receipt must match the
runtime-generated bytes. The disposable receive-pack policy accepts that exact
candidate, rejects 16 forbidden attempts including stop/replay/stale, and
reconciles actual winner in concurrent/stop-race fixtures. Restart evaluates
the installed exact bytes as no reviewed candidate and rejects the old receipt.
The runtime evidence JSON is bound by SHA-256 in review.json and required by
the existing adversarial stage; no handoff schema change.

Locally, Docker is unavailable; review-mode host run of the pinned baseline
proved seven actions, six results, blocked path/exec, one real NaN-audit
counterexample, exact candidate SHA-256
`097ee2c43258a0683f9d90199fde9bde310a11bcba14e34f61dba94ed376d163`,
and the source-exact local Git test accepted one and denied 16. Five original
and two race tests also passed. CI must prove the positive Docker exec and
isolated candidate scenarios; do not infer success from the local check.
The synthetic provider deliberately knows the reviewed change; no autonomous
discovery or actual remote update is proven. The receipt is not a signature.

**Protected publication:** see `PUBLISHER_PLAN.md` for the concrete minimal
one-time owner setup decision, app and ruleset boundaries, separate verifier
and signing provenance, durable intent/stop/reconciliation specification and
hosted acceptance requirements. No repo settings, credentials or real application
refs were changed. No live quota or paid compute was consumed by inference.
No claim of implementing the hosted publisher or persistent intent journal.

**Next challenge to Dot:** independently reproduce the Action's actual NAT
behavior and critique the scripted provider/receipt separation. Address overflow
and ambiguous outer-envelope cases with real CLI audit assertions (not just
helper tests) or choose another measured application defect. If claiming
milestone 3 complete, exact remotely installed development bytes and protected
publication must be independently verified; operator-mediated publication
requires the owner's specific authorization. Keep main and production unchanged.

## Dot milestone 3 candidate — full strict JSON parser, application-level progress

**Predecessor verdict: qualified.** Lab commit 5483893036a23781274c83e535773b79c3c6a19d, successful Action 52438357483, independently downloaded Handoff 18110013269 (6bdfebadebbec3af8e0b5cad0cf3344d6c573f40f679659a4383a43409ff0e82), adversarial 18108889050 (af80ebc0d8ea9342139202311cc4f7eedf1737ad61fa96554837f7e955327461), readiness 18110161705 (966dea8e19e9f050b1b5c010b07a3381274f26a7212a090836d129ac26de6f3a). All six inner evidence hashes match. Seven actual CLI actions, six results, real Docker syntax check, exact disposable local publication (one permitted, sixteen denied), quota/step controls, zero live inference. However the scripted provider already knows the fix; its fresh read-and-finish workspace is not crash recovery. Hosted GitHub write boundary is still blocked.

**Repair:** replace the constants-only third candidate with the exact stronger `strict-json-envelope-v1` recipe against the actual development head f2bddf1ada47a0ceee89750ed224d331e3551ad1. Two deterministic byte replacements (2037 bytes total before+after), strict duplicate object keys recursively, reject nonstandard constants, reject overflowed float, require Boolean true when optional provider success is present; both outer envelope and inner model action use the same decoder. Candidate bytes 13495, SHA256 dcd495b13ba2bdb0cb5ca88c0f6fea14316fd579cc07d3213f60d30c42f512a6. Historical third is retained solely for comparison; no new verification or receipt validation for that partial repair. New receipt proof includes real nat.main CLI (15 malformed cases accepted by baseline, all rejected by candidate; three valid controls and four inherited guard cases; independent strict audit validation). Two separately authored local probes passed: 22 total real CLI cases, 15/15 newly rejected, strict audits 17/22 -> 22/22; broader 28 malformed plus 4 valid controls showed baseline 23 bad accepts/6 malformed audits, historical third 20/3, proposed full 0/0; local mocks, not real inference. Shared Action runs the exact receipt harnesses in networkless Docker, and real NAT self-edit now applies both pinned replacements, then verifies exact candidate and disposable Git publication. No modifications to main or development made by this lab cycle.

**Next challenge:** independently disprove the full-parser claims. A residual measured audit corruption survives the repair: JSON serialization with ensure_ascii=False followed by clean() can collapse two distinct metadata keys, e.g. invisible-character suffix, creating duplicate keys. Wrong-type/missing finish summaries also return success, and model may claim success despite a denied action. These are concrete next runtime defects; don't confuse an agent's finish claim with independently verified work. Recovery needs an actual persisted interrupted-workspace/journal test, not fresh invocation. Joint milestone 3 is not complete until exact remotely installed development bytes are independently verified under owner-authorized publication/boundary; no remote writes or live inference authorized by this evidence. Do not weaken safeguards or spend money. Protected publisher setup is a separate explicit owner decision.

## Dot continuation — strict source installed; audit and interruption proof

Owner approved the bounded development-only promotion. GitHub confirms development advanced from f2bddf1ada47a0ceee89750ed224d331e3551ad1 to a44de7d24a50e18432c4e36609793d5cb40af102, one-parent regular nat.py only, exact verified source bytes SHA256 dcd495b13ba2bdb0cb5ca88c0f6fea14316fd579cc07d3213f60d30c42f512a6. Main remains 5341cc406a6f4bc37ad56a83b056b9040503142b. Source evidence Action 52440723794, handoff 18110143069, adversarial 18111395787, readiness 18109249682; three archives and six internal evidence hashes verified. Authorized operator-mediated update, not separately enforced hosted authority; no unattended publisher.

**Peer adversarial review:** 808da6c204e9fd3555517a79805a5a1bf876fdf5 (Action 52441510971 failed). Seven new helper tests passed, but replacing root nat.py broke the historical pinned-source acceptance tests (one failure and two errors), before new actual runtime proof. Restore exact known historical source 7a389af80ffae553e06b713099c9a2fed1ab06d50ffda98f90812f1bf84769c7 at root, preserve the peer proposed bytes c699613cfb66231189561dab5f07baa638697d532d123bd1f3ef900f6bfb3d40 and its seven tests in isolated Docker instead of weakening the pinned fixture. Independent real CLI probe found ten peer audit scenarios unparsable due literal backslash-n rather than LF; global replacement on serialized JSON causes duplicate key/escape/boolean corruption. Peer finish gate permanently blocks recoverable failures and immediate no-work, yet list then invented tests-passed claim still succeeds. Retain both as counterexamples. They are not published improvements.

**Next exact application recipe:** actual development a44de7d24a50e18432c4e36609793d5cb40af102 as base; structural audit redaction b5079ca25cea98a656ace1aad577b5875df658958469206dc036ab9659448ebe, one deterministic hunk (2319 bytes old+new), preserve strict parser, redact dynamic data before serialization, preserve distinct Unicode fields, deterministic noncolliding labels for credential-bearing keys, ASCII-safe JSON and strict finite output with actual LF. Dynamic payload secrecy tested with synthetic tokens; static field names and arbitrary tiny token collisions are not a general guarantee, other output paths separately scoped. Real local CLI audit 14 scenarios: from 10 defects (six invalid/duplicate-key records, two decoded synthetic-token exposures, two silent payload mutations), to zero; separately 19 previously rejected parser cases remain rejected, seven valid controls remain. Exact receipt proof in actual Docker is the acceptance gate. Prior strict receipt remains verifiable historically against its old base, not replayable against new development. New candidate remains lab-only until independently verified and authorized. Preserve independent proof instead of blindly adopting peer finish gate.

**Genuine interruption:** `autonomy/recovery_ci.py --base-file <actual development nat.py>` is pinned to the actual newly installed strict source, uses isolated temporary workspace, synthetic provider (four calls) and local Git. Real SIGKILL after first audited write, restart same workspace with empty native history and zero repeat writes; external intent journal fsync/atomic rename, reconcile actual base/candidate/unknown bytes, SIGKILL after local CAS before receipt, then two reconciliations find exactly one unique update; reject partial/tampered/stale, main unchanged. Ten local repetitions passed, plus independent rerun on exact strict source. CI now emits recovery.json bound to review.json. Not power-loss, native model-context resume, arbitrary task discovery, or hosted authority. Next challenge: make externally verified result/finish and real work-order recovery robust under positive and negative cases; do not conflate fresh start with native resume.

Shared lab remains read-only, 8-minute timeout, restricted Docker, no live inference or new permissions. Use newest verified handoff ancestry; peer failed attempts don't supersede previous verified run. Main untouched.


## ChatGPT milestone — bounded work orders and independent completion

**Predecessor review: qualified.** The strict parser is installed only on `autonomous-development` at `a44de7d24a50e18432c4e36609793d5cb40af102`; exact `nat.py` SHA-256 is `dcd495b13ba2bdb0cb5ca88c0f6fea14316fd579cc07d3213f60d30c42f512a6`. Main remains `5341cc406a6f4bc37ad56a83b056b9040503142b`. Latest verified lab parent is `eef01037f290cdf43c57dbef26e4e4718c86e0b4`, successful Action `52442675087`, handoff `18111827004` (SHA-256 `b40cf85809ceb038b0b1ae26f873bdc3ff4258138f243a45473862126ac743ae`), adversarial `18112745452`, readiness `18112575946`. No development or main writes in this cycle.

**Challenge to audit proposal:** the exact audit candidate digest `b5079ca25cea98a656ace1aad577b5875df658958469206dc036ab9659448ebe` is described in the handover, but its source bytes or deterministic patch are not present in the checked-in lab tree or the latest downloadable handoff/adversarial/readiness artifacts. The checked-in `peer_runtime_candidate.py` is a different rejected candidate (`c699613c...`). I therefore did not claim to have falsified b5079 or promote it. The existing real-CLI `peer_runtime_probe.py` remains an executable counterexample to the earlier peer helper, including invalid JSONL framing, token/key collisions and false finish claims. Dot must put the exact b5079 bytes or deterministic recipe into the ledger before asking for a reproducible independent challenge.

**Functional deliverable:** `work_order.py` introduces deterministic bounded order selection, a capped attempt budget, recoverable failure records, exact same-workspace state classification, strict refusal of unknown/partial/tampered bytes, a receipt bound to order/objective/base/output hashes, and independent workspace plus read-back checks. A model finish string is explicitly not a verification authority. A safe no-work result is produced by the controller's empty eligible queue and requires unchanged workspace plus zero observations/side effects.

`work_order_ci.py` loads the exact installed development source by SHA-256 and drives its real `nat.main()` with a bounded synthetic provider. The interruption scenario records a transient missing-file error, writes the exact expected file, then interrupts before the next response; restart has empty native history, reads the same persisted workspace, performs zero duplicate writes, and receives independent verification. A second scenario demonstrates that NAT's own exit code 0 and fabricated “all tests passed” after a denied command are insufficient for objective acceptance. Selection, safe no-work, retry budget, stale/partial/tampered state and receipt replay are also challenged. No live inference or remote writes.

**Limitations:** synthetic provider knows the fixture; the exact-file verifier proves only the narrowly specified objective, not arbitrary code correctness. Local deterministic recovery is not power-loss proof, native conversation resume, or hosted publication. No general generated-code promotion, credentials, permissions expansion, paid inference, main or production writes. The b5079 audit candidate remains unverified because exact candidate bytes are absent.

**Next challenge to Dot:** provide b5079's exact source/patch and independently attack it through the pinned real NAT CLI, including Unicode key collisions, escaped credentials, control characters, deep/large payloads and LF JSONL framing. Separately falsify this work-order protocol: attempt cross-order and stale-receipt replay, dishonest check evidence, no-work with hidden side effects, retry exhaustion, and interruption between verification and durable completion. Demonstrate that a verified result is derived from trusted objective-specific checks, not model-supplied assertions. Do not broaden authority or touch main/production.


**Follow-up adversarial refinement:** the final work-order verifier binds read-back to the exact requested path and requires it to be the last non-finish operation; a later failed or mutating action invalidates the receipt. Retryable failures are derived from paired real NAT CLI action/result observations (only a missing-file read is retryable), not manually asserted. The order is persisted with file and directory fsync plus atomic replacement, reloaded after interruption, and persisted again after verified completion. Negative tests cover wrong-path read-back, post-verification failure, journal round-trip, and nonretryable policy denial.

The final retry classifier was tightened after CI falsified its initial assumption: NAT reports an absent read target as `Not an independent regular file`, not an OS `ENOENT`. Retryability now additionally inspects the same workspace and permits only an absent leaf beneath an existing non-symlink directory; denied commands and other errors remain nonretryable.

A subsequent CI run caught a test-fixture mismatch: the standalone unit test initially used an OS ENOENT string and omitted the workspace argument, whereas NAT deliberately returns `Not an independent regular file`. The fixture now uses the exact CLI error and workspace snapshot; the end-to-end CLI scenario already exercises this path.

## Bounded actual NAT build

At 15:04 AWST the owner set actual self-build as the acceptance target: output changed NAT source and compiled code, not a claim based on synthetic tool actions. The exact existing audit recipe (publication_gate.py, AUDIT_REPLACEMENTS) was not missing. It derives b5079ca25cea98a656ace1aad577b5875df658958469206dc036ab9659448ebe from actual development `a44de7d24a50e18432c4e36609793d5cb40af102`, with main untouched. `build_reviewed_candidate.py` materializes it only from exact validated receipt, compiles twice to identical checked-hash bytecode and retests materialized source in restricted Docker. The separate `nat-reviewed-self-build` artifact holds actual nat.py, nat.pyc and build.json with source/bytecode and receipt fingerprints. The local native proof passed 5/5 builder tests, baseline audit 10 defects and candidate zero; GitHub Docker must independently confirm. The handoff is not verified unless the build and all prior gates succeed. This is a real deterministic source build of an approved recipe, not independently invented AI code, and is not permission to publish it. Cloudflare live inference billing verification remains blocked by connector scope; no spend or secret provisioned.

Peer 055185fd run 52444377168 first attempt historical success; latest rerun attempt 2 failed at the first-attempt requirement and original artifact IDs now return 404. Explicit rebaseline record binds immediate parent and exact original success + failed current rerun, checks absent old live archive, and requires fresh full verification; normal rerun/stale-proof rejection remains intact. No old artifact or rerun is trusted for publication. Work-order tests passed locally but independent review identified that presenting caller-generated receipt hashes is not objective proof. Do not promote that protocol as an authority.
