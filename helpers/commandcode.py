#!/usr/bin/env python3
"""CommandCode AI helper — ONE model only, per owner rule (2026-12-06):
DeepSeek V4.1 Flash (deepseek/deepseek-v4.1-flash, 1M context).

Usage:
  commandcode.py chat <prompt_file> [--system <system_file>] [--max-tokens N]
  commandcode.py models-check   # verify the one model exists in catalog

Auth: API key read from the COMMANDCODE_API_KEY environment variable,
sent as Bearer. Never put the raw key here or in arguments.
API: POST https://api.commandcode.ai/provider/v1/chat/completions
(OpenAI-compatible). Provider API needs a plan above Go.
"""
import json
import sys
import urllib.request

import os

API = "https://api.commandcode.ai"
HOSTS = ["api.commandcode.ai"]
MODEL = "deepseek/deepseek-v4.1-flash"  # owner rule: this model ONLY


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


def api_request(path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(
        API + path, data=data, method="POST" if data else "GET"
    )
    request.add_header(
        "User-Agent",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    )
    request.add_header("Content-Type", "application/json")
    api_key = os.environ.get("COMMANDCODE_API_KEY")
    if not api_key:
        raise RuntimeError("COMMANDCODE_API_KEY environment variable is not set")
    request.add_header("Authorization", f"Bearer {api_key}")
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=600) as response:
        return json.loads(response.read().decode())


def chat(prompt_file, system_file=None, max_tokens=8000):
    with open(prompt_file) as f:
        prompt = f.read()
    messages = []
    if system_file:
        with open(system_file) as f:
            messages.append({"role": "system", "content": f.read()})
    messages.append({"role": "user", "content": prompt})
    result = api_request(
        "/provider/v1/chat/completions",
        {"model": MODEL, "messages": messages, "max_tokens": max_tokens},
    )
    choice = (result.get("choices") or [{}])[0]
    print(json.dumps({
        "model": result.get("model"),
        "finish_reason": choice.get("finish_reason"),
        "usage": result.get("usage"),
        "content": (choice.get("message") or {}).get("content"),
    }, indent=2))
    return 0


def models_check():
    result = api_request("/provider/v1/models")
    ids = [m.get("id") for m in result.get("data", [])]
    print(json.dumps({
        "catalog_count": len(ids),
        "owner_model": MODEL,
        "owner_model_present": MODEL in ids,
    }, indent=2))
    return 0


if __name__ == "__main__":
    args = sys.argv[1:]
    try:
        if args and args[0] == "models-check":
            sys.exit(models_check())
        if args and args[0] == "chat" and len(args) >= 2:
            system_file = None
            max_tokens = 8000
            rest = args[2:]
            while rest:
                if rest[0] == "--system":
                    system_file = rest[1]; rest = rest[2:]
                elif rest[0] == "--max-tokens":
                    max_tokens = int(rest[1]); rest = rest[2:]
                else:
                    raise SystemExit(f"unknown arg {rest[0]}")
            sys.exit(chat(args[1], system_file, max_tokens))
        raise SystemExit(__doc__)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace")[:500]
        print(json.dumps({"ok": False, "http_status": exc.code, "body": body}))
        sys.exit(1)
