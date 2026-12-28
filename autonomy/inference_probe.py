#!/usr/bin/env python3
"""One opt-in synthetic inference probe. Never sends repository source or secrets to the model."""
import argparse
import ast
import json
import os
import re
import sys
from pathlib import Path
import urllib.request
import urllib.error
from urllib.parse import urlsplit
from run import NoRedirect, request_review, replacement

EXPECTED = "NAT_INFERENCE_OK"
DIRECT_PATH = re.compile(r"/client/v4/accounts/[0-9a-fA-F]{32}/ai/v1/chat/completions")
MODEL = "@cf/openai/gpt-oss-20b"

def direct():
    config = Path.home() / ".config/nat/config.json"
    settings = json.loads(config.read_text()) if config.is_file() else {}
    url = os.getenv("NAT_URL") or settings.get("url", "")
    token = os.getenv("NAT_TOKEN") or settings.get("token", "")
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.netloc != "api.cloudflare.com" or
            not DIRECT_PATH.fullmatch(parsed.path) or parsed.query or parsed.fragment):
        raise ValueError("Direct Cloudflare HTTPS account endpoint required; use nat.py --configure")
    if not isinstance(token, str) or not token or not token.isascii() or any(c.isspace() for c in token):
        raise ValueError("Missing or invalid scoped Cloudflare AI token")
    body = json.dumps({"model": MODEL, "messages": [
        {"role": "user", "content": "Return exactly the following text and nothing else: NAT_INFERENCE_OK"}],
        "max_tokens": 1024, "reasoning_effort": "low", "temperature": 0, "stream": False}).encode()
    request = urllib.request.Request(url, data=body, method="POST",
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=90) as response:
        raw = response.read(64001)
        if len(raw) > 64000:
            raise ValueError("Oversized response")
    result = json.loads(raw)
    if not isinstance(result, dict) or result.get("success") is False:
        raise ValueError("Provider did not return success")
    result = result.get("result", result)
    choices = result.get("choices", [])
    if len(choices) != 1 or choices[0].get("finish_reason") != "stop":
        raise ValueError("Inference incomplete")
    msg = choices[0].get("message", {})
    if msg.get("role") != "assistant" or msg.get("refusal") or msg.get("tool_calls") or msg.get("function_call"):
        raise ValueError("Unexpected output")
    if not isinstance(msg.get("content"), str) or msg["content"].strip() != EXPECTED:
        raise ValueError("Unexpected text; response suppressed")
    usage = result.get("usage", {})
    counts = {k: usage[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")
              if type(usage.get(k)) is int and usage[k] >= 0}
    return {"status": "ok", "text": EXPECTED, "model": MODEL, "usage": counts}

def edge():
    source = "def add(a, b):\n    return a - b\n"
    expected = "def add(a, b):\n    return a + b\n"
    proposal = request_review(source, False)
    candidate = replacement(source, proposal)
    if candidate is None or ast.dump(ast.parse(candidate)) != ast.dump(ast.parse(expected)):
        raise ValueError("Synthetic repair was not correct")
    # Never publish provider output or run model-generated code here.
    return {"status": "ok", "text": "NAT_EDGE_REPAIR_OK", "synthetic_repair_verified": True}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--free-confirmed", action="store_true", help="Confirm Workers Free and no paid inference gateway")
    parser.add_argument("--edge", action="store_true", help="Use configured budget-gated /review endpoint rather than direct API")
    args = parser.parse_args()
    if not args.free_confirmed:
        parser.error("Confirm the Cloudflare account plan, shared daily usage, and zero paid usage before running")
    try:
        print(json.dumps(edge() if args.edge else direct(), indent=2))
        return 0
    except urllib.error.HTTPError as exc:
        print("Probe stopped: HTTP", exc.code, "(no retry; response omitted)", file=sys.stderr)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, SyntaxError) as exc:
        print("Probe stopped:", type(exc).__name__, "(no retry; response omitted)", file=sys.stderr)
    return 1

if __name__ == "__main__":
    raise SystemExit(main())
