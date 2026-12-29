# Milestone 2: minimal protected publisher and independent verifier (inert proposal)

## Current evidence and boundary
The lab is a read-only engineering workflow on a mutable branch. Its own tests,
success metadata and hashes are not a root of trust. The disposable Git fixture
proves actual receive-pack enforcement, not an independent OS identity or hosted
GitHub policy. Existing GitHub main/development refs and settings must be untouched
until owner approval and independently verified protections exist. No credential
is created, retrieved, or placed in the lab by this proposal.

## Minimum one-time owner decision
Approve establishing a **separate owner-controlled verification/publishing boundary**
and the specific repository's active branch/tag rules, using free capabilities
only. This is setup authorization, not approval of each subsequent ordinary
candidate. Verify that the actual GitHub account supports these exact settings
before enabling anything; otherwise retain operator-mediated publication.
Do not give the lab or candidate code a write token, administrative permission,
or access to signing keys. Owner can retain the current workflow unchanged.

1. Owner-managed separate verifier policy (e.g. a private or public separate
   owner-controlled repository with protected policy ref and pinned full commit).
   Fixed verifier code checks the real repo/ref, old SHA, source/tree/mode and
   exact one-parent candidate, runs fixed tests in an isolated networkless
   no-credential runner, and signs the receipt using a key inaccessible to
   candidate/lab. The publisher trusts an explicit pinned verifier public key and
   verifier policy digest, not a mutable lab status, arbitrary artifact, or
   candidate-supplied check. Verify test provenance independently and rerun
   acceptance if necessary. Do not enable a signer automatically on lab pushes.
2. Dedicated owner-managed GitHub App restricted to this installation/repo,
   contents write strictly necessary, no workflow or admin privileges, no
   Actions/secret/production privileges. GitHub App token scope alone is
   repository-level, not branch-level; use active rulesets:
   - all branches except exact target: restrict creation/update/deletion;
     only explicitly approved owner/normal maintainers can bypass, never the
     publisher. Include future refs, not just current three names.
   - all tags: restrict creation/update/deletion, no publisher bypass.
   - exact `autonomous-development` updates: allow the dedicated app for update
     rule only; no app bypass for a separate force-push/deletion restriction.
     Verify ruleset patterns and bypass actors with owner-visible details. Do not
     rely on a rule count or `protected:true`; do not add exceptions for lab.
   - Existing owner operations must be accounted for explicitly: preserve
     protection of main, lab policy and unrelated branches without granting
     the publisher authority there. Validate rule applicability before enabling.
   - GitHub repository rulesets on public repos are available on GitHub Free;
     the availability of the exact configurations must be checked on this repo.
3. Only the protected publisher can mint short-lived installation tokens,
   after verifying the signed receipt, current configuration and stop state.
   No arbitrary candidate scripts or model-generated workflows run in its context.
   Verify target head old SHA exactly; require one parent and changed `nat.py`
   mode 100644 only; test the actual expected-old-value atomic Git ref update
   using a non-force fast-forward with an explicit old-value lease. Do not
   substitute an unconditional API patch, retry stale evidence, or escalate
   force behavior. Test remote enforcement on an approved disposable mirror
   or disposable refs, not attempted writes to main or existing trusted refs.

## Stop, crash/restart, reconciliation
Maintain a durable owner-controlled gate independent of candidate code, with
monotonic stop epoch and a one-transaction admission lock. Before token minting
or admission, verify stop is explicitly open, receipt digest/signature, epoch,
allowlisted policy, target/tree/base, expiry, and unused transaction ID.
Persist an intent *before* attempting the remote ref update: receipt ID, old/new
commit IDs, policy/stop epoch and timestamp. No new admissions if stopped,
unknown state, exhausted quota, existing unresolved intent, stale or duplicate
receipt. Stop closes admission and cancels queued work; the already-admitted
operation may still complete. Revoke outstanding tokens where possible, but
do not promise that token revocation cancels a request already authorized.
After restart, with admissions closed, reconcile the recorded intent against
the actual remote head and exact tree: old = not observed committed; new =
committed (record success without retry); other/unknown = conflict/blocked.
Never reattempt a possibly committed transaction automatically. Fresh evidence
and explicit safe policy transitions are required to resume. Keep the durable
journal outside candidate reach and no secrets in receipts. No real signing,
journal persistence or hosted transaction is activated in this milestone.

## Acceptance before unattended use
- Verify server ruleset/app scope and bypass exclusions independently.
- Demonstrate exactly one permitted development-only update in a disposable
  hosted test boundary and denied attempts at unauthorized disposable refs,
  tags, stale base, replay, force, deletion, previous policy, stop admissions.
- Concurrent writes: exactly one winner; reconcile unknown outcome without replay.
- Verify signed policy/evidence independently, reject self-issued or wrong
  commit/tree/base/test digest. No proof/permission by mere schema compliance.
- Rerun tested candidate/regression and restart/no-work after accepted update.
- Verify live free inference quota/credentials separately before any live call.
- Until these are proven, keep remote publication disabled. This document
  proposes no administrative or production change.

References: GitHub docs "Available rules for rulesets", "Managing rulesets for
a repository" and "Authenticating as a GitHub App installation". These document
the primitives, not configuration or authorization on this repository.
