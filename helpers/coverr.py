#!/usr/bin/env python3
"""Coverr stock-video helper.

Usage:
  coverr.py search <query> [--page N] [--per-page N]
  coverr.py download <video_id> <dest_path>

Auth: the API key is read from the COVERR_API_KEY environment variable
and sent in the
x-api-key header. Never put the raw key in this file, in arguments, or in logs.
"""
import json
import sys
import urllib.parse
import urllib.request

import os

API = "https://api.coverr.co"
HOSTS = ["api.coverr.co", "mcp.coverr.co"]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


def api_request(path, method="GET"):
    request = urllib.request.Request(API + path, method=method)
    # Cloudflare in front of api.coverr.co blocks the default Python
    # user-agent with error 1010; a browser UA passes.
    request.add_header(
        "User-Agent",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    )
    request.add_header("Accept", "application/json")
    api_key = os.environ.get("COVERR_API_KEY")
    if not api_key:
        raise RuntimeError("COVERR_API_KEY environment variable is not set")
    request.add_header("x-api-key", api_key)
    with urllib.request.build_opener(NoRedirect()).open(request, timeout=60) as response:
        return json.loads(response.read().decode())


def search(query, page=0, page_size=20, filter_=None, sort=None):
    params = {"query": query, "urls": "true", "page": page, "page_size": page_size}
    if filter_:
        params["filter"] = filter_
    if sort:
        params["sort"] = sort
    params = urllib.parse.urlencode(params)
    data = api_request(f"/videos?{params}")
    hits = data.get("hits") or data.get("videos") or []
    out = []
    for hit in hits:
        out.append(
            {
                "id": hit.get("id"),
                "title": hit.get("title") or hit.get("name"),
                "duration": hit.get("duration"),
                "max_width": hit.get("max_width"),
                "max_height": hit.get("max_height"),
                "is_premium": hit.get("is_premium"),
                "is_ai_generated": hit.get("is_ai_generated"),
                "downloadable": bool((hit.get("urls") or {}).get("mp4_download")),
            }
        )
    print(json.dumps({"count": len(out), "hits": out}, indent=2))


def download(video_id, dest):
    data = api_request(f"/videos/{urllib.parse.quote(str(video_id))}?urls=true")
    urls = data.get("urls") or {}
    # urls.mp4 is only the 1080p rendition. The full-quality file (often
    # 3840x2160 UHD) is in default_variant.renditions as type "original"
    # (is_plus, token-signed URL). Always take the largest rendition.
    renditions = ((data.get("default_variant") or {}).get("renditions")) or []
    best = None
    for r in renditions:
        if r.get("url") and (best is None or (r.get("width") or 0) > (best.get("width") or 0)):
            best = r
    mp4 = (best or {}).get("url") or urls.get("mp4") or urls.get("mp4_download") or data.get("mp4")
    if not mp4:
        print(json.dumps({"ok": False, "error": "no mp4 url in response", "keys": list(data.keys())}))
        return 1
    # The mp4 URL is a signed link; fetch it without the API credential.
    # Cloudflare in front of the file host blocks the default Python
    # user-agent with 403, so send the same browser UA as api_request.
    # The connection also drops mid-file, so download in ranged chunks
    # and resume until the advertised total size is reached.
    import os

    def fetch_range(start):
        file_request = urllib.request.Request(mp4)
        file_request.add_header(
            "User-Agent",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
        )
        if start:
            file_request.add_header("Range", f"bytes={start}-")
        return urllib.request.urlopen(file_request, timeout=300)

    total = None
    written = 0
    attempts = 0
    with open(dest, "wb") as f:
        while total is None or written < total:
            attempts += 1
            if attempts > 40:
                print(json.dumps({"ok": False, "error": "download kept dropping",
                                  "written": written, "total": total}))
                return 1
            try:
                with fetch_range(written) as response:
                    content_range = response.headers.get("Content-Range", "")
                    if "/" in content_range:
                        total = int(content_range.rsplit("/", 1)[1])
                    elif total is None:
                        length = response.headers.get("Content-Length")
                        total = int(length) if length else None
                    if written and response.status == 200:
                        # Server ignored the Range header; start over.
                        f.seek(0)
                        f.truncate()
                        written = 0
                    while True:
                        chunk = response.read(1 << 20)
                        if not chunk:
                            break
                        f.write(chunk)
                        written += len(chunk)
            except Exception:
                if total is not None and written >= total:
                    break
                continue
    if total is not None and os.path.getsize(dest) != total:
        print(json.dumps({"ok": False, "error": "size mismatch",
                          "written": written, "total": total}))
        return 1
    # Coverr requires a download-stats ping after each real download.
    try:
        api_request(f"/videos/{urllib.parse.quote(str(video_id))}/stats/downloads", method="PATCH")
        pinged = True
    except Exception as exc:  # report, do not hide
        pinged = f"failed: {exc}"
    print(json.dumps({"ok": True, "dest": dest, "download_ping": pinged,
                      "rendition": (best or {}).get("type"),
                      "width": (best or {}).get("width"),
                      "height": (best or {}).get("height"),
                      "bytes": os.path.getsize(dest)}))
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "search":
        page = 0
        page_size = 20
        filter_ = None
        sort = None
        args = sys.argv[2:]
        query_parts = []
        i = 0
        while i < len(args):
            if args[i] == "--page":
                page = int(args[i + 1]); i += 2
            elif args[i] == "--page-size":
                page_size = int(args[i + 1]); i += 2
            elif args[i] == "--filter":
                filter_ = args[i + 1]; i += 2
            elif args[i] == "--sort":
                sort = args[i + 1]; i += 2
            else:
                query_parts.append(args[i]); i += 1
        search(" ".join(query_parts), page, page_size, filter_, sort)
    elif len(sys.argv) == 4 and sys.argv[1] == "download":
        sys.exit(download(sys.argv[2], sys.argv[3]))
    else:
        print(__doc__)
        sys.exit(2)
