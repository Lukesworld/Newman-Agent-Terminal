# Newman Agent Terminal (NAT)

A bounded, single-agent prototype. Python standard library only. It calls Cloudflare Workers AI and executes tool actions in a dedicated workspace. The model supplies a short action summary, not hidden reasoning. It prints each command and output as they happen and writes JSONL audit files. Local file writes are automatic; local shell commands require explicit approval. On Linux with Docker, shell commands are automatic inside a restricted, no-network container. Do not run this on a sensitive directory. This is not a hardened security boundary: on-device approved commands run with your Termux user's permissions. Generated code can be dangerous. Never put secrets in the workspace or execute unreviewed artifacts. Docker adds isolation, not an absolute guarantee. Audit logs can contain sensitive workspace contents. Use a private repository; the agent does not automatically commit, push, deploy or access Android APIs.

## Termux

```bash
pkg install python tmux git gh unzip
python nat.py --configure
python -u nat.py --workspace ~/nat-workspace --steps 12 'Create a small Python CLI with unit tests. Run the tests and repair failures.'
```

Configuration prompts for a Worker endpoint, or leave the URL blank for direct Cloudflare Workers AI (account ID and scoped Workers AI token). No OpenAI API key needed. The config file is mode 0600. API token should have Workers AI inference access only. Alternatively set NAT_URL and NAT_TOKEN in the environment (use HTTPS). NAT_MODEL may select another compatible model on the direct endpoint.

For supervision via tmux, start `tmux new -s nat` then run the command above. Detach with Ctrl+B then D; reattach with `tmux attach -t nat`. Android may still kill Termux when backgrounded; use a foreground session and consider `termux-wake-lock`. Audit files are under `~/.local/state/nat/`. Interrupt with Ctrl+C. Workspace changes remain on disk. A new run inspects existing files but does not automatically resume model context.

## Optional Worker URL

Create a new Worker using the Cloudflare dashboard. Replace its script with `worker.js` and add three encrypted secrets: `CF_ACCOUNT_ID`, `CF_AI_TOKEN` (scoped inference token), `AGENT_TOKEN` (unique random secret, e.g. `openssl rand -hex 32`). Deploy only after checking billing and access. Set the client endpoint to `https://<your-worker-host>/v1/chat/completions` and use the AGENT_TOKEN in the client. A custom domain may be added later; no existing domain needs to be changed. Set account-level billing limits/alerts and rate limiting before sharing the endpoint. This proxy routes inference; it does not execute shell commands or provide a browser terminal. Never expose a shell without authentication.

## GitHub Actions

Create a new private repository and push these files, including `.github/workflows/agent.yml`. Set Actions secrets `NAT_URL` and `NAT_TOKEN` (direct scoped AI token or Worker bearer token), then run `gh workflow run agent.yml -f objective='Create a Python CLI and tests'` and `gh run watch`. The web run view shows step stdout as GitHub makes it available; `gh run watch` shows step status, not a raw PTY. `gh run download RUN_ID -n nat-workspace-and-audit` downloads generated files and logs. Workflow starts with a fresh empty workspace. For existing projects, copy only the intended files into the workspace in the preparation step (exclude credentials and .git). Output is not committed or deployed. Docker image is Python 3.12 slim with no network in commands; prebuild a trusted image for other languages/dependencies. Actions minutes and Workers AI quota are account dependent. Do not run unlimited loops.
