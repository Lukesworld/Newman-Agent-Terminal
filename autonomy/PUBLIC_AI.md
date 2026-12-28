# Public-source-only AI integration

This is an opt-in extension, not an always-running hosted VM. The existing deterministic workflow continues on main pushes and daily schedules. The new workflow attempts a bounded, useful public-source review at 01:43 UTC (09:43 AWST) daily and can be manually invoked for a synthetic test or review. No private objectives, secrets, logs, local data or other repository files are sent to the model. The review uses the existing audited nat.py-only path, with a candidate and reason written to the public run summary; review output is public. The Worker reserves one inference per UTC day across tests and reviews. No automatic writes, merges or deployments; no automatic retries. A later budget upgrade requires separate tests and verified account plan.

## Activation order

1. Confirm Workers Free, no paid AI Gateway, and shared daily inference allowance in the Cloudflare dashboard. Billing is account-wide; the application cap does not guarantee total account charges. Keep the existing GitHub zero-spend controls. Do not activate if uncertain.
2. With a locally configured direct Cloudflare Workers AI account URL and scoped token, run from the repository root:

       python3 autonomy/inference_probe.py --free-confirmed

   Expect NAT_INFERENCE_OK and token usage if returned. This is a single live synthetic text inference, not a Worker/Durable Object integration test. It uses the existing local NAT config or environment, does not transfer source, and never prints tokens or raw provider errors. Do not rerun repeatedly or on top of a shared budget you have exhausted.
3. Deploy or restore a separate budget-gated edge.mjs Worker only on the verified Free plan. Follow autonomy/README.md and edge-upload-metadata.json. Do not overwrite other production Workers. The earlier staging public endpoint failed; validate connectivity first. Configure FREE_TIER_CONFIRMED and the secret AUTONOMY_TOKEN, and set GitHub Actions secrets AUTONOMY_URL (HTTPS /review) and AUTONOMY_TOKEN. Keep the token out of source and logs. Verify /status before reserving an inference.
4. Review and merge this extension. Set NAT_CF_FREE_CONFIRMED=true, then dispatch public-ai.yml with mode=synthetic. Successful proof returns NAT_EDGE_REPAIR_OK. A failed or ambiguous reservation is not refunded. If the direct probe and the edge probe are run on the same day, both consume the account's shared free allowance; the edge only controls its own slot.
5. Only after the actual edge proof succeeds, set NAT_PUBLIC_AI_TESTED=true, NAT_PUBLIC_SOURCE_APPROVED=true (consent to sending already-public nat.py and publishing the resulting patch) and NAT_PUBLIC_AI_REVIEW_ENABLED=true. Keep NAT_AUTONOMY_ENABLED and NAT_ZERO_SPEND_CONFIRMED true. The next scheduled review runs after the daily slot resets.
6. Stop by setting NAT_PUBLIC_AI_REVIEW_ENABLED=false and NAT_CF_FREE_CONFIRMED=false and disabling public-ai.yml. Cancel an active workflow if needed. Disable the Worker gate too. No keep-alive loops or use of Actions as a general-purpose server.

This extension's live inference and workflow execution are not yet verified. It intentionally preserves the one-review-per-day safety limit until the first live end-to-end integration proof. A persistent event-driven scheduler and token-aware multi-review budget are subsequent work, not enabled by this branch.
