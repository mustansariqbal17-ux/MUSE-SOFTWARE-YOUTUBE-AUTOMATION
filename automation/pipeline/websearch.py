"""Parallel free keyless web search (owner-ordered 2026-12-06).

Minimal MCP streamable-HTTP client for https://mcp.parallel.ai/mcp.
NO credential is ever sent: keyless web_search / web_fetch are free at
lower rate limits (docs.parallel.ai/integrations/mcp/quickstart,
checked 2026-12-06). With a key/OAuth the same tools bill per call, so
this module must never grow an Authorization header.

Polite by design: minimum interval between calls, exponential backoff
on HTTP 429 (max 3 retries), disk cache by query hash under
automation/cache/search/ so repeats never re-hit the free tier.
"""
import hashlib
import json
import os
import time
import requests

from .util import PipelineError

ENDPOINT = "https://mcp.parallel.ai/mcp"
CLIENT_MODEL = "deepseek/deepseek-v4.1-flash"  # analytics field, keyless only
MIN_INTERVAL_S = 8.0          # free tier is rate-limited; stay polite
MAX_RETRIES = 3               # on 429 only
AUTOMATION_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(AUTOMATION_DIR, "cache", "search")

_last_call_at = 0.0
_session_id = None        # Mcp-Session-Id header, if the server issues one
_parallel_session = None  # session_id returned inside tool results
_initialized = False
_next_id = 0


class RateLimited(PipelineError):
    """Free tier exhausted / 429 after retries. Caller falls back to a
    parent-supplied research file."""


def _cache_path(kind, payload):
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode()).hexdigest()[:24]
    return os.path.join(CACHE_DIR, f"{kind}-{digest}.json")


def _parse_body(raw, content_type):
    """MCP streamable HTTP replies are JSON or SSE (data: lines)."""
    text = raw.decode(errors="replace")
    if "text/event-stream" in (content_type or "") or text.lstrip().startswith(("event:", "data:")):
        messages = []
        for line in text.splitlines():
            if line.startswith("data:"):
                chunk = line[5:].strip()
                if chunk and chunk != "[DONE]":
                    try:
                        messages.append(json.loads(chunk))
                    except json.JSONDecodeError:
                        pass
        return messages
    return [json.loads(text)] if text.strip() else []


def _post(payload, expect_reply=True):
    """One JSON-RPC POST with rate spacing + 429 backoff.
    Returns the reply message dict (or None for notifications).
    Transport is requests: this VM egresses via an authenticated HTTP
    proxy that urllib cannot use (verified 2026-12-06)."""
    global _last_call_at, _session_id
    delay = 20.0
    for attempt in range(MAX_RETRIES + 1):
        wait = MIN_INTERVAL_S - (time.time() - _last_call_at)
        if wait > 0:
            time.sleep(wait)
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": "maps-money-collapse-automation/1.0",
        }
        if _session_id:
            headers["Mcp-Session-Id"] = _session_id
        # Deliberately NO Authorization / x-api-key header: keyless = free.
        try:
            response = requests.post(ENDPOINT, json=payload,
                                     headers=headers, timeout=180)
        except requests.RequestException as exc:
            _last_call_at = time.time()
            raise PipelineError(f"Parallel MCP unreachable: {exc}")
        _last_call_at = time.time()
        if response.headers.get("Mcp-Session-Id"):
            _session_id = response.headers["Mcp-Session-Id"]
        if response.status_code == 429:
            if attempt < MAX_RETRIES:
                time.sleep(delay)
                delay *= 2
                continue
            raise RateLimited(
                "Parallel free-tier rate limit (HTTP 429) after "
                f"{MAX_RETRIES} backoff retries: {response.text[:300]}. "
                "Fall back to a parent-supplied research file, or "
                "retry later. Never add an API key (that bills).")
        if response.status_code >= 400:
            raise PipelineError(
                f"Parallel MCP HTTP {response.status_code}: "
                f"{response.text[:400]}")
        if not expect_reply:
            return None
        messages = _parse_body(response.content,
                               response.headers.get("Content-Type", ""))
        for msg in messages:
            if isinstance(msg, dict) and msg.get("id") == payload.get("id"):
                if "error" in msg:
                    raise PipelineError(
                        f"Parallel MCP error: {json.dumps(msg['error'])[:400]}")
                return msg
        if messages and isinstance(messages[-1], dict) and "result" in messages[-1]:
            return messages[-1]
        raise PipelineError(
            "Parallel MCP: no JSON-RPC reply in response: "
            f"{response.content[:300]!r}")
    raise RateLimited("Parallel free-tier rate limit: retries exhausted")


def _rpc(method, params=None):
    global _next_id
    _next_id += 1
    return _post({"jsonrpc": "2.0", "id": _next_id,
                  "method": method, "params": params or {}})


def _ensure_initialized():
    global _initialized
    if _initialized:
        return
    _rpc("initialize", {
        "protocolVersion": "2025-03-26",
        "capabilities": {},
        "clientInfo": {"name": "maps-money-collapse-automation",
                       "version": "1.0"},
    })
    _post({"jsonrpc": "2.0", "method": "notifications/initialized"},
          expect_reply=False)
    _initialized = True


def _call_tool(name, arguments):
    global _parallel_session
    _ensure_initialized()
    args = dict(arguments)
    args.setdefault("client_model", CLIENT_MODEL)
    if _parallel_session:
        args.setdefault("session_id", _parallel_session)
    reply = _rpc("tools/call", {"name": name, "arguments": args})
    result = reply.get("result") or {}
    if result.get("isError"):
        text = _content_text(result)
        if "rate" in text.lower() and "limit" in text.lower():
            raise RateLimited(f"Parallel free-tier rate limit: {text[:300]}")
        raise PipelineError(f"Parallel {name} error: {text[:400]}")
    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        if structured.get("session_id"):
            _parallel_session = structured["session_id"]
        return structured
    text = _content_text(result)
    try:
        parsed = json.loads(text)
    except (json.JSONDecodeError, TypeError):
        return {"text": text}
    if isinstance(parsed, dict) and parsed.get("session_id"):
        _parallel_session = parsed["session_id"]
    return parsed


def _content_text(result):
    parts = []
    for item in result.get("content") or []:
        if isinstance(item, dict) and item.get("type") == "text":
            parts.append(item.get("text") or "")
    return "\n".join(parts)


def _cached(kind, payload, fetch):
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = _cache_path(kind, payload)
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f), True
    result = fetch()
    with open(path, "w") as f:
        json.dump(result, f, indent=1)
    return result, False


def web_search(objective, search_queries):
    """One free keyless search. objective: one goal sentence;
    search_queries: 2-3 short keyword queries (3-6 words each).
    Returns (results, cached) where results is the raw structured
    payload; use normalize_search() for url/title/date/excerpts."""
    payload = {"objective": objective,
               "search_queries": list(search_queries)[:3]}
    return _cached("search", payload,
                   lambda: _call_tool("web_search", payload))


def web_fetch(urls, objective=None, search_queries=None,
              full_content=False):
    """Read up to 20 URLs (excerpts by default; full_content is huge).
    Returns (payload, cached)."""
    payload = {"urls": list(urls)[:20], "full_content": full_content}
    if objective:
        payload["objective"] = objective[:200]
    if search_queries:
        payload["search_queries"] = list(search_queries)[:3]
    return _cached("fetch", payload,
                   lambda: _call_tool("web_fetch", payload))


def normalize_search(payload):
    """Flatten a web_search payload to [{url, title, publish_date,
    excerpts}] whatever nesting the server used."""
    rows = []
    if isinstance(payload, dict):
        for key in ("results", "search_results", "items", "data"):
            if isinstance(payload.get(key), list):
                rows = payload[key]
                break
        if not rows and payload.get("url"):
            rows = [payload]
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        excerpts = row.get("excerpts") or row.get("excerpt") or []
        if isinstance(excerpts, str):
            excerpts = [excerpts]
        out.append({
            "url": row.get("url") or row.get("link") or "",
            "title": row.get("title") or "",
            "publish_date": row.get("publish_date") or row.get("date") or "",
            "excerpts": [str(e) for e in excerpts],
        })
    return out


def normalize_fetch(payload):
    """Flatten a web_fetch payload to [{url, title, publish_date,
    excerpts, full_content}]."""
    rows = []
    if isinstance(payload, dict):
        for key in ("results", "items", "data", "pages"):
            if isinstance(payload.get(key), list):
                rows = payload[key]
                break
        if not rows and payload.get("url"):
            rows = [payload]
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        excerpts = row.get("excerpts") or row.get("excerpt") or []
        if isinstance(excerpts, str):
            excerpts = [excerpts]
        out.append({
            "url": row.get("url") or "",
            "title": row.get("title") or "",
            "publish_date": row.get("publish_date") or row.get("date") or "",
            "excerpts": [str(e) for e in excerpts],
            "full_content": row.get("full_content") or "",
        })
    return out
