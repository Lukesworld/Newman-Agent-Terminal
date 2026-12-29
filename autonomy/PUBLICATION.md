# Controlled publication: independent verifier + scoped operator

The shared controller-lab Action stays read-only. It is a verifier, not a publisher.
A candidate may change only the regular file `nat.py` in `refs/heads/autonomous-development`.
Never copy or merge the engineering branch into the application branch. The histories
are separate. Neither `main`, GitHub Actions, trusted tests, provider budgets, nor
credentials may be modified through a candidate. This is not arbitrary AI auto-merging.

## Reusable acceptance boundary

`publication_gate.py` selects a trusted registered repair recipe for the exact observed
baseline. Recipes define a bounded transformation and a positive baseline-defect
assertion plus independent repaired-behavior tests. Both Docker runs must exit zero;
a failed container, an unavailable runtime, or timeout is not a regression proof.
Only trusted lab policy selects recipes. A new recipe must be reviewed in the lab;
AI text cannot grant itself authorization or supply its own acceptance tests. When
no recipe applies, stop rather than invent work or retry inference. Candidate code
is never given GitHub or inference credentials and runs only through the pinned,
networkless non-root Docker harness. The lab records public metadata and hashes only.

## Operator publication procedure (one candidate, no autonomous token)

1. Check the owner has explicitly authorized the specific bounded publication and
   has not stopped work. Unknown/withdrawn authorization means stop. The Action
   itself has no right to publish. Keep the existing quota and stop controls unchanged.
2. Read the live `main`, `autonomous-development`, and lab heads. Require `main` equals
   the protected expected SHA and development equals the receipt base. Verify actual
   GitHub run metadata: repository, workflow path, lab ref and immutable lab commit,
   successful first attempt, all required job steps completed successfully.
3. List the run's artifact, bind it to that run/commit, verify SHA-256 of the ZIP and
   exact allowed files; check `handoff.json` and digest of `publication.json`. Strictly
   validate the receipt, run ID and lab commit, and independently reconstruct the
   candidate from the actual development base file using the reviewed recipe. Hashes
   must match receipt. An artifact or fixture is evidence, never authority.
   The read-only operator CLI verifies downloaded archive bytes against separately
   obtained GitHub metadata and prints the exact candidate digest and byte count:
   ```sh
   python3 -B autonomy/verify_publication_artifact.py \
     --artifact HANDOFF.zip --archive-sha256 VERIFIED_ZIP_SHA256 \
     --lab-commit VERIFIED_LAB_SHA --run-id VERIFIED_RUN_ID \
     --development-sha FRESH_DEV_SHA --main-sha FRESH_MAIN_SHA \
     --base-file FRESH_DEV_NAT.py
   ```
   It deliberately refuses a `no-candidate` receipt; that outcome permits no write.
4. Prepare a one-parent Git commit whose parent is exactly the observed development
   head, with a tree differing only in regular `nat.py`. Inspect the commit and
   candidate bytes before advancing any ref. Use the owner-authorized connector
   or Git protocol, with the hard-coded development target, expected previous head,
   and **non-force** fast-forward. No branch creation, main write, merge, or force.
   A race that advances development makes this sibling update non-fast-forward;
   reject, reread, and require fresh verification. Do not automatically retry.
5. Re-read all three heads, confirm main unchanged and exact development commit,
   compare its parent/tree, and log the run ID, receipt/artifact ID and source hashes.
   Do not claim remote branch protection beyond observed behavior.

The GitHub Actions GITHUB_TOKEN is repository-scoped, not a demonstrated
branch-scoped publisher. A fully automatic publisher needs a separately protected
trust root, server-enforced ref restrictions and emergency stop, and an atomic
lease, independently tested for stale state and privilege isolation. Do not grant
contents:write to the lab, reuse exposed credentials, or activate the existing
selfbuild loop until those gates are established. Operator-mediated promotion is
the safe interim architecture and avoids repeating expensive model reviews.

## Remote readiness audit (ChatGPT engineering cycle)

The read-only lab now binds the publication receipt to fresh remote branch heads, its own run and receipt hash, observes GitHub branch protection flags and repository rulesets, and publishes a separate readiness artifact. The original handoff ZIP format is unchanged. Passing this audit means the observation ran successfully, **not** authorization to publish. It deliberately returns blocked until a separately protected publisher identity, effective server ref restrictions (including bypass actors), and an enforced emergency stop have been independently attested. The lab retains contents:read; no candidate receives the read-only audit token. No admin mutation, live inference or new service is performed.

Owner prerequisites: create/verify active GitHub rulesets protecting main and the trusted controller branch against direct unauthorized updates, force pushes and deletion; restrict the dedicated development branch to the specifically approved publisher/owner, without allowing that publisher to bypass the rules protecting main or controller code. Verify effective rules and bypass actors for each ref, not merely the protected flag. Establish a trusted, separately protected publication identity and stop control, then test permitted development-only non-force writes and forbidden writes in a disposable test repository before activating any live publisher. Do not grant the lab repository-wide write access. Until then, owner-directed verified promotion remains the interim mechanism.
