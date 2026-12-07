#!/usr/bin/env python3
"""Brain CLI — DeepSeek V4.1 Flash via CommandCode (only model).

  brain.py topics         --research <file> [--count N] [--out <file>]
  brain.py script         --topic <file> --research <file> [--out <file>]
  brain.py spec           --script <file> [--out <file>]
  brain.py research       --topic "<topic>" --out <research.md>
  brain.py trending       [--count N] --out <topics.json>
  brain.py footage-review --spec <file> --candidates <file>
                          [--image <contact-sheet.jpg>] [--out <file>]
  brain.py shorts         --script <script-v2.md|research> [--count N]
                          --out <shorts-spec.json>

research/trending search the web themselves via Parallel's FREE
keyless MCP (no credential sent; rate-limited). The model has no
native web search. If the free tier is exhausted (429), fall back to
a parent-supplied research file for topics/script. See README.
Token usage is logged to automation/brain-usage.log.
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pipeline import brain, websearch
from pipeline.util import PipelineError


def _read(path):
    with open(path) as f:
        return f.read()


def _emit(text, out_path):
    if out_path:
        with open(out_path, "w") as f:
            f.write(text)
        print(f"wrote {out_path} ({len(text)} chars)")
    else:
        print(text)


def _report_usage(entries):
    total = sum(e.get("total_tokens") or 0 for e in entries)
    print(f"[brain] {len(entries)} call(s), {total} tokens "
          f"(logged to brain-usage.log)", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("topics")
    p.add_argument("--research", required=True)
    p.add_argument("--count", type=int, default=8)
    p.add_argument("--out")

    p = sub.add_parser("script")
    p.add_argument("--topic", required=True)
    p.add_argument("--research", required=True)
    p.add_argument("--out")

    p = sub.add_parser("spec")
    p.add_argument("--script", required=True)
    p.add_argument("--out")

    p = sub.add_parser("research")
    p.add_argument("--topic", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--fetch-top", type=int, default=3)

    p = sub.add_parser("trending")
    p.add_argument("--count", type=int, default=8)
    p.add_argument("--out", required=True)

    p = sub.add_parser("shorts")
    p.add_argument("--script", required=True)
    p.add_argument("--count", type=int, default=2)
    p.add_argument("--out", required=True)

    p = sub.add_parser("footage-review")
    p.add_argument("--spec", required=True)
    p.add_argument("--candidates", required=True)
    p.add_argument("--image")
    p.add_argument("--out")

    args = parser.parse_args()
    try:
        if args.command == "topics":
            result, entries = brain.topics(_read(args.research), args.count)
            _emit(json.dumps(result, indent=2), args.out)
        elif args.command == "script":
            result, entries = brain.script(_read(args.topic),
                                           _read(args.research))
            _emit(result, args.out)
        elif args.command == "spec":
            result, errors, entries = brain.spec(_read(args.script))
            _emit(json.dumps(result, indent=2), args.out)
            if errors:
                print("[brain] spec still invalid after repair:",
                      file=sys.stderr)
                for e in errors:
                    print(f"  - {e}", file=sys.stderr)
                _report_usage(entries)
                return 1
            print("[brain] spec validation: PASS", file=sys.stderr)
        elif args.command == "research":
            result, raw, entries, stats = brain.research(
                args.topic, fetch_top=args.fetch_top)
            _emit(result, args.out)
            raw_path = os.path.splitext(args.out)[0] + "-raw.json"
            with open(raw_path, "w") as f:
                json.dump(raw, f, indent=1)
            print(f"wrote {raw_path} (raw Parallel evidence)",
                  file=sys.stderr)
            print(f"[brain] Parallel calls: {stats['parallel_calls']} "
                  f"({stats['parallel_cached']} from cache)",
                  file=sys.stderr)
        elif args.command == "trending":
            result, raw, entries, stats = brain.trending(args.count)
            _emit(json.dumps(result, indent=2), args.out)
            raw_path = os.path.splitext(args.out)[0] + "-raw.json"
            with open(raw_path, "w") as f:
                json.dump(raw, f, indent=1)
            print(f"wrote {raw_path} (raw Parallel evidence)",
                  file=sys.stderr)
            print(f"[brain] Parallel calls: {stats['parallel_calls']} "
                  f"({stats['parallel_cached']} from cache)",
                  file=sys.stderr)
        elif args.command == "shorts":
            result, errors, entries = brain.shorts(
                _read(args.script), count=args.count)
            _emit(json.dumps(result, indent=2), args.out)
            if errors:
                print("[brain] shorts still invalid after repair:",
                      file=sys.stderr)
                for e in errors:
                    print(f"  - {e}", file=sys.stderr)
                _report_usage(entries)
                return 1
            print("[brain] shorts validation: PASS", file=sys.stderr)
        elif args.command == "footage-review":
            result, entries = brain.footage_review(
                json.loads(_read(args.spec)),
                json.loads(_read(args.candidates)),
                image_path=args.image)
            _emit(json.dumps(result, indent=2), args.out)
    except websearch.RateLimited as exc:
        print(f"[brain] RATE LIMITED: {exc}", file=sys.stderr)
        print("[brain] Fallback: parent supplies a research file "
              "(Muse browser.search) and runs topics/script as before.",
              file=sys.stderr)
        return 2
    except PipelineError as exc:
        print(f"[brain] FAILED: {exc}", file=sys.stderr)
        return 1
    _report_usage(entries)
    return 0


if __name__ == "__main__":
    sys.exit(main())
