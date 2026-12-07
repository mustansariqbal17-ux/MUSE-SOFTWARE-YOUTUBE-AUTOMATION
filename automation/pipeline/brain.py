"""Brain layer: CommandCode DeepSeek V4.1 Flash (ONLY model, owner rule
2026-12-06) + CHANNEL_BRIEF.md system context.

Commands: topics, script, spec, footage-review. The model has NO native
web search (verified 2026-12-06: tools type web_search -> HTTP 400;
function tool-calling works but is parent-executed). Fresh facts enter
through research files gathered with web search (Parallel free search).
Vision IS supported (image_url data URI verified 2026-12-06), so
footage-review can read a contact-sheet image. JSON mode works when
max_tokens leaves room for reasoning tokens.

Every call logs token usage to brain-usage.log beside this package.
"""
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.request


from .spec import validate as validate_spec
from .util import PipelineError

API = "https://api.commandcode.ai"
HOSTS = ["api.commandcode.ai"]
MODEL = "deepseek/deepseek-v4.1-flash"  # owner rule: this model ONLY
AUTOMATION_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRIEF_PATH = os.path.join(AUTOMATION_DIR, "CHANNEL_BRIEF.md")
USAGE_LOG = os.path.join(AUTOMATION_DIR, "brain-usage.log")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise RuntimeError("redirect refused, verify the endpoint")


def load_brief():
    with open(BRIEF_PATH) as f:
        return f.read()


def _log_usage(command, usage):
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "command": command,
        "model": MODEL,
        "prompt_tokens": (usage or {}).get("prompt_tokens"),
        "completion_tokens": (usage or {}).get("completion_tokens"),
        "total_tokens": (usage or {}).get("total_tokens"),
    }
    with open(USAGE_LOG, "a") as f:
        f.write(json.dumps(entry) + "\n")
    return entry


def chat(command, user_content, max_tokens=8000, json_mode=False):
    """One model call. user_content: str, or list of content parts
    (text / image_url) for vision. Returns (content, usage_entry)."""
    payload = {
        "model": MODEL,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": load_brief()},
            {"role": "user", "content": user_content},
        ],
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    request = urllib.request.Request(
        API + "/provider/v1/chat/completions",
        data=json.dumps(payload).encode(), method="POST")
    request.add_header(
        "User-Agent",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
    request.add_header("Content-Type", "application/json")
    api_key = os.environ.get("COMMANDCODE_API_KEY")
    if not api_key:
        raise PipelineError("COMMANDCODE_API_KEY environment variable is not set")
    request.add_header("Authorization", f"Bearer {api_key}")
    try:
        with urllib.request.build_opener(_NoRedirect()).open(
                request, timeout=900) as response:
            result = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        body = exc.read().decode(errors="replace")[:500]
        raise PipelineError(
            f"CommandCode HTTP {exc.code}: {body} "
            "(403 upgrade_required = plan has no Provider API access; "
            "do not retry unchanged)")
    usage_entry = _log_usage(command, result.get("usage"))
    choice = (result.get("choices") or [{}])[0]
    content = (choice.get("message") or {}).get("content") or ""
    if choice.get("finish_reason") == "length":
        raise PipelineError(
            "model output truncated (finish_reason=length); raise "
            "max_tokens — reasoning tokens count against the budget")
    return content, usage_entry


def _extract_json(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON object in model output")
    return json.loads(text[start:end + 1])


def chat_json(command, prompt, max_tokens=12000, retries=2):
    """JSON-mode call with parse retry (max 2 retries). Returns
    (parsed, [usage entries])."""
    entries = []
    last_error = None
    current = prompt
    for _ in range(retries + 1):
        content, entry = chat(command, current, max_tokens=max_tokens,
                              json_mode=True)
        entries.append(entry)
        try:
            return _extract_json(content), entries
        except (ValueError, json.JSONDecodeError) as exc:
            last_error = exc
            current = (prompt + "\n\nYour previous reply was not valid "
                       f"JSON ({exc}). Reply with ONLY the JSON object, "
                       "no fences, no commentary.")
    raise PipelineError(f"model JSON unparseable after retries: {last_error}")


# ---------------------------------------------------------------- topics

def topics(research_text, count=8):
    prompt = f"""Rank topic ideas for the channel from the research below.
Use ONLY facts in the research; do not invent numbers or events. Avoid
topics already covered (see brief). Prefer: a surprising concrete
number, a named entity, a contradiction, a map at the centre, fresh
stakes. Flag any idea whose facts are too thin to script.

RESEARCH:
{research_text}

Return ONLY JSON:
{{"topics": [{{"rank": 1, "topic": "...", "hook_number": "...",
"title_draft": "40-60 chars", "why_now": "...", "map_angle": "...",
"risks": "...", "research_gaps": ["..."]}}],
"research_gaps_overall": ["facts the parent should fetch next"]}}
Give at most {count} topics, best first."""
    return chat_json("topics", prompt, max_tokens=10000)


# ---------------------------------------------------------------- script

def script(topic_text, research_text):
    prompt = f"""Write a full video script in markdown for this topic,
following the channel brief exactly.

TOPIC:
{topic_text}

RESEARCH (your ONLY fact source — invent nothing beyond it; attribute
disputed claims; date-stamp current figures; conditional framing for
future events; no predictions or financial advice):
{research_text}

Output markdown with exactly these sections:
# Title (40-60 chars, contradiction + named entity + concrete number)
## Thumbnail (Cinematic Editorial 2027: 3 concepts, each composition type + 0-4 words ivory/gold, hero image prompt with left negative space, no title-word repeat, no SECRET/HIDDEN/SHOCKING unless genuinely apt)
## Beats
Ten beats. For each: "### Beat N — name" then "Narration:" paragraph.
Total narration 760-850 words. Beat 1 hook number first, no intro.
End each act on an open loop. Verdict beat answers the title directly.
Final beat: echo line + next-video pointer.
## Description
First two lines answer the title. Then "Chapters:" list (beat names,
timestamps as MM:SS estimates), "Sources:" numbered list using ONLY
sources named in the research, credits line, then exactly 15 hashtags
(top 3 first) on the last line.
## Tags
Comma-separated tags, about 450-500 characters total.
## Shorts
Two standalone Shorts (original edits, not crops): title (30-50 chars),
hook_text (max 8 words, number/contradiction/question), narration
70-110 words with hook in the first line, payoff in the final seconds,
final line echoing the opening for the loop, vertical footage keywords.
## Fact gaps
Bullet list of anything the script needed that the research did not
prove. Write "none" only if truly none. Never paper over a gap in the
narration — soften or cut the claim and list it here."""
    content, entry = chat("script", prompt, max_tokens=14000)
    return content, [entry]


# ------------------------------------------------------------------ spec

SPEC_GUIDE = """Spec JSON format (validated by pipeline/spec.py):
{
 "title": "40-60 chars",
 "thumbnail": {"lines": [{"text": "OIL &", "color": "ivory"},
                          {"text": "DOLLARS", "color": "gold_bright"}],
               "composition": "symbolic_hero|power_portrait|intelligence_map|evidence|photomontage",
               "hero_prompt": "cinematic photomontage hero, one dominant subject, deep teal/obsidian + ivory/antique gold, clean negative space left third, no text, no fake logos, no living-person likeness",
               "palette": {"teal": "#164B54"}},
 "thumbnail_candidates": ["3 thumbnail objects as above, genuinely different concepts"],
 "output": {"width": 1920, "height": 1080},
 "description": {"answer": "first two lines...",
                 "sources": ["..."], "hashtags": ["#...", "... x15"]},
 "beats": [{
   "name": "Hook",
   "narration": "exact narration text",
   "scenes": [
     {"type": "coverr", "keywords": "kyiv aerial",
      "fallback_keywords": ["city aerial"]},
     {"type": "map", "from": "anchor phrase in narration",
      "until": "later anchor phrase",
      "map": {"view": "world|europe|asia|middle_east|americas|africa|oceania",
              "highlights": ["Ukraine"], "dim": ["Russia"],
              "labels": [{"lon": 30.5, "lat": 50.4, "text": "KYIV",
                          "sub": "2027", "gold": true}]}},
     {"type": "chart", "from": "anchor",
      "chart": {"type": "bar", "title": "...", "subtitle": "...",
                "categories": ["A","B"], "values": [1,2],
                "value_labels": ["1","2"]}},
     {"type": "document", "from": "anchor",
      "document": {"title": "...", "subtitle": "...",
                   "lines": ["...","..."], "footer": "Source: ...",
                   "states": [{"highlight": [0]}]}}
   ],
   "pills": [{"anchor": "phrase as spoken", "big": "€115 BILLION",
              "small": "UKRAINE, 2027"}]
 }],
 "shorts": [{"title": "30-50 chars", "hook_text": "<=8 words, number/?",
             "narration": "65-90 words, hook first line, payoff last, "
                          "final line echoes opening (loop)",
             "loop_close": "final echo line",
             "scenes": [{"keywords": "ocean waves",
                         "fallback_keywords": ["sea coast"]},
                        {"keywords": "cargo ship",
                         "fallback_keywords": ["ship sea"],
                         "from": "verbatim anchor phrase"}],
             "pills": [{"anchor": "verbatim phrase", "big": "36 HOURS",
                        "small": "SUBLABEL"}],
             "hashtags": ["#...", "... x15"]},
            {"title": "...", "...": "second standalone Short, same shape"}]
}
Shorts are ORIGINAL standalone edits (own narration + vertical Coverr
footage + karaoke captions), never crops of the long. 8-12 scenes each,
broad literal keywords. (Legacy range-cut shorts still validate but do
not use them for new specs.)
Rules: scenes after the first in a beat need a "from" anchor that
appears verbatim (word sequence) in that beat's narration; anchors in
spoken order. Map country names are Natural Earth names (e.g.
"United States of America", "Russia", "Ukraine", "Saudi Arabia").
Chart values must come from the script/research numbers only.
Coverr keywords: broad 2-3 words, literal visual match to narration,
plus 1-2 broader fallbacks. At least 3 map scenes, 2 chart scenes, 1
document scene across the video, kept as tight inserts so Coverr
footage stays >=90% of screen time: most beats are coverr-led, graphics
sit between coverr scenes with from/until anchors. One pill per spoken
number/place/date, anchor verbatim in narration. Exactly 15 hashtags.
Thumbnail Cinematic Editorial 2027: 0-4 words, composition type + hero_prompt, ivory/gold Anton type, palette obsidian/teal/ivory/antique gold/crimson adapted per story, no heavy outlines/arrows/circles, no generic SECRET/HIDDEN/SHOCKING, complements title."""


def spec(script_text):
    prompt = f"""Convert this script into an automation spec JSON.
Copy narration text EXACTLY from the script beats (anchors depend on
it). Do not add facts. Follow the format guide exactly.

{SPEC_GUIDE}

SCRIPT:
{script_text}

Return ONLY the JSON object, compact (no pretty-printing). Keep internal reasoning brief; spend output on the JSON."""
    parsed, entries = chat_json("spec", prompt, max_tokens=48000)
    errors = validate_spec(parsed)
    if errors:
        repair = (prompt + "\n\nYour previous spec failed validation:\n- "
                  + "\n- ".join(errors)
                  + "\nReturn the corrected FULL JSON object only.")
        parsed, more = chat_json("spec-repair", repair, max_tokens=48000)
        entries += more
        errors = validate_spec(parsed)
    return parsed, errors, entries


# --------------------------------------------------------- footage review

def footage_review(spec_obj, candidates, image_path=None):
    """candidates: {"scenes": [{"beat": n, "scene": n,
    "narration_excerpt": "...", "keywords": "...",
    "candidates": [{"id","title","duration","width","height"}]}]}
    Returns picks/rejects per scene. With image_path (contact sheet),
    the model also sees the frames (vision verified 2026-12-06)."""
    prompt = f"""Judge Coverr footage candidates for literal visual match
to the narration (sync rule). Reject off-topic clips, and anything
whose title suggests logos, readable text, identifiable people,
watermarks or sponsored content. Prefer the candidate whose title
most literally shows what the voice says at that moment; duration and
width are tie-breakers only.

SPEC TITLE: {spec_obj.get('title')}

SCENES AND CANDIDATES:
{json.dumps(candidates, indent=1)}

Return ONLY JSON:
{{"scenes": [{{"beat": n, "scene": n, "pick": "clip_id or null",
"reject": ["clip_id"], "reason": "one line",
"better_keywords": "only if pick is null"}}]}}"""
    if image_path:
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        mime = "image/png" if image_path.endswith(".png") else "image/jpeg"
        content = [
            {"type": "text", "text": prompt +
             "\nThe attached contact sheet shows one labelled frame per "
             "candidate clip. Judge the actual frames, not just titles."},
            {"type": "image_url",
             "image_url": {"url": f"data:{mime};base64,{b64}"}},
        ]
        text, entry = chat("footage-review", content, max_tokens=10000,
                           json_mode=True)
        try:
            return _extract_json(text), [entry]
        except (ValueError, json.JSONDecodeError):
            pass  # fall through to text-only retry below
    return chat_json("footage-review", prompt, max_tokens=10000)


# ------------------------------------------- autonomous research (Parallel)

def _search_plan(topic, kind="research"):
    """Ask the model for Parallel search objectives/queries."""
    if kind == "trending":
        ask = f"""Propose web searches to find CURRENT geo-economic news
angles for the channel (today's date context: {time.strftime('%Y-%m-%d')}).
Cover different clusters: energy/chokepoints, central banks/currencies,
trade/tariffs, debt/markets, a history anniversary with fresh stakes.
Each search needs one goal-style objective (one sentence, name preferred
sources and recency) and 2-3 short keyword queries (3-6 words each, no
quoted phrases)."""
        count = "5-6"
    else:
        ask = f"""Propose web searches to research this video topic:
{topic}

Cover: the core event/decision and its date, the key numbers (prices,
amounts, percentages), the mechanism/history behind it, who gains/loses,
and what happens next (scheduled dates). Each search needs one
goal-style objective (one sentence, name preferred sources and recency)
and 2-3 short keyword queries (3-6 words each, no quoted phrases)."""
        count = "4-6"
    prompt = ask + f"""

Return ONLY JSON:
{{"searches": [{{"objective": "...", "search_queries": ["...", "..."]}}]}}
Give {count} searches, most important first."""
    parsed, entries = chat_json("research-plan", prompt, max_tokens=8000)
    searches = [s for s in parsed.get("searches", [])
                if s.get("objective") and s.get("search_queries")]
    if not searches:
        raise PipelineError("model returned no usable search plan")
    return searches[:6], entries


def _run_searches(searches):
    """Execute searches via Parallel free keyless MCP. Returns
    (evidence list, stats). Raises websearch.RateLimited through."""
    from . import websearch
    evidence, calls, cached_calls = [], 0, 0
    for plan in searches:
        payload, cached = websearch.web_search(
            plan["objective"], plan["search_queries"])
        calls += 1
        cached_calls += 1 if cached else 0
        evidence.append({
            "objective": plan["objective"],
            "search_queries": plan["search_queries"],
            "results": websearch.normalize_search(payload),
        })
    return evidence, {"parallel_calls": calls,
                      "parallel_cached": cached_calls}


def _evidence_text(evidence, excerpt_chars=700):
    lines = []
    for i, block in enumerate(evidence, 1):
        lines.append(f"\n### Search {i}: {block['objective']}")
        for j, r in enumerate(block["results"], 1):
            lines.append(f"\n[{i}.{j}] {r['title']} | {r['publish_date']}"
                         f" | {r['url']}")
            for ex in r["excerpts"][:2]:
                lines.append(ex[:excerpt_chars])
    return "\n".join(lines)


def research(topic, fetch_top=3):
    """Autonomous research: model plans searches, Parallel (free,
    keyless) executes, model compiles a cited research file.
    Returns (research_markdown, raw_dict, usage_entries, stats)."""
    from . import websearch
    searches, entries = _search_plan(topic, "research")
    evidence, stats = _run_searches(searches)
    # Fetch full excerpts for the first few distinct top sources.
    fetched = []
    if fetch_top:
        urls, seen = [], set()
        for block in evidence:
            for r in block["results"][:2]:
                if r["url"] and r["url"] not in seen:
                    seen.add(r["url"])
                    urls.append(r["url"])
        urls = urls[:fetch_top]
        if urls:
            try:
                payload, cached = websearch.web_fetch(
                    urls, objective=f"Key facts and numbers: {topic}"[:200])
                stats["parallel_calls"] += 1
                stats["parallel_cached"] += 1 if cached else 0
                fetched = websearch.normalize_fetch(payload)
            except websearch.RateLimited:
                stats["fetch_skipped_rate_limit"] = True
    fetch_text = ""
    if fetched:
        fetch_text = "\n\n## Fetched pages\n" + "\n".join(
            f"\n[{f['title']}] {f['publish_date']} | {f['url']}\n"
            + "\n".join(e[:1200] for e in f["excerpts"][:3])
            for f in fetched)
    prompt = f"""Compile a research file for this video topic from the
search evidence below. This file is the ONLY fact source for the script
stage, so accuracy and citation matter more than completeness.

TOPIC: {topic}
TODAY: {time.strftime('%Y-%m-%d')}

RULES: cite ONLY the evidence below; invent nothing. Every number,
date and claim carries its named source, publish date and URL inline.
Where sources conflict, flag the conflict with both values. Attribute
disputed claims. Date-stamp current figures. Note anything stale
(old publish date) as stale. Prefer primary/reputable sources when
evidence quality differs, and say so.

EVIDENCE:
{_evidence_text(evidence)}{fetch_text}

Output markdown:
# Research: <topic>
## Verified facts
Bullets, each ending with (Source name, publish date, URL).
## Timeline
Dated bullets with citations.
## Numbers table
| Figure | Value | As of | Source |
## Conflicts and uncertainty
## What happens next (scheduled dates, conditional)
## Fact gaps
What the script will need that this evidence does not prove.
## Sources
Numbered list: name, date, URL."""
    content, entry = chat("research-compile", prompt, max_tokens=32000)
    entries.append(entry)
    raw = {"topic": topic, "searches": evidence, "fetched": fetched,
           "stats": stats}
    return content, raw, entries, stats


def trending(count=8):
    """Autonomous trending scan: model proposes searches, Parallel
    executes, model ranks topic candidates with sources.
    Returns (result_dict, raw_dict, usage_entries, stats)."""
    searches, entries = _search_plan("", "trending")
    evidence, stats = _run_searches(searches)
    prompt = f"""Rank trending topic candidates for the channel from the
search evidence below. Use ONLY facts in the evidence; do not invent
numbers or events. Avoid topics already covered (see brief). Prefer: a
surprising concrete number, a named entity, a contradiction, a map at
the centre, fresh stakes this week. Every candidate cites its evidence
(source name, publish date, URL). Flag thin evidence honestly.

TODAY: {time.strftime('%Y-%m-%d')}

EVIDENCE:
{_evidence_text(evidence, excerpt_chars=600)}

Return ONLY JSON:
{{"topics": [{{"rank": 1, "topic": "...", "hook_number": "...",
"title_draft": "40-60 chars", "why_now": "...", "map_angle": "...",
"sources": [{{"name": "...", "date": "...", "url": "..."}}],
"risks": "...", "research_gaps": ["..."]}}],
"research_gaps_overall": ["facts to fetch next"]}}
Give at most {count} topics, best first."""
    parsed, more = chat_json("trending", prompt, max_tokens=12000)
    entries += more
    raw = {"searches": evidence, "stats": stats}
    return parsed, raw, entries, stats


# ------------------------------------------------- standalone Shorts (v2)

def shorts(script_text, count=2):
    """Write standalone trending Short concepts from the day's script /
    research. DeepSeek V4.1 Flash ONLY (chat()). Validated in code with
    one repair round-trip. Returns ({"shorts": [...]}, errors, entries)."""
    from .spec import validate_short
    prompt = f"""Write {count} standalone YouTube Shorts for this video's
topic. They are ORIGINAL edits with their own narration, not crops of
the long. Use ONLY facts in the script/research below; invent nothing;
attribute disputed claims; no predictions or financial advice.

SCRIPT / RESEARCH:
{script_text}

2026 Shorts format (hard rules):
- One idea per Short. Hook in the first 1.5 seconds: opening line AND
  hook_text carry a concrete number, a contradiction, or a question.
  No intro, no "welcome", no channel name.
- Narration 65-90 words (30-45 seconds spoken at channel TTS pace). Delay the payoff to
  the final seconds; end each middle sentence on an open loop.
- loop_close: the final spoken line echoes the opening words/number so
  the Short loops seamlessly. The narration must END with that line.
- Title 30-50 characters, curiosity, honest (no clickbait the Short
  does not pay off).
- hook_text: max 8 words, big on-screen text for the first 2 seconds.
- scenes: 8-12 vertical stock scenes. keywords broad 2-3 words,
  literal visual match to the narration at that point. Coverr's
  VERTICAL pool is thin (verified: 'volcano'/'ship' return zero
  vertical hits; single broad words work best: sea, waves, water,
  beach, coast, mountain, city, aerial, fire, storm, island). Prefer
  those visuals; always give 1-2 broader fallback_keywords from that
  list. "from" is an anchor phrase copied verbatim from
  the narration where the scene starts (first scene needs none).
- pills: one per spoken number/place/date, anchor verbatim in the
  narration, big text short (e.g. "36 HOURS"), small sublabel.
- hashtags: exactly 15, top 3 first.
- Mention the full video once, naturally, near the end (funnel to the
  long); do not beg for likes/subscribes.

Return ONLY JSON:
{{"shorts": [{{"title": "...", "hook_text": "...",
"narration": "...", "loop_close": "...",
"scenes": [{{"keywords": "...", "fallback_keywords": ["..."]}},
{{"keywords": "...", "fallback_keywords": ["..."],
"from": "verbatim anchor phrase"}}],
"pills": [{{"anchor": "verbatim phrase", "big": "...", "small": "..."}}],
"hashtags": ["#...", "... x15"]}}]}}"""
    parsed, entries = chat_json("shorts", prompt, max_tokens=16000)
    errors = []
    for i, short in enumerate(parsed.get("shorts") or []):
        errors += [f"short {i + 1}: {m}" for m in validate_short(short)]
    if len(parsed.get("shorts") or []) != count:
        errors.append(f"wanted {count} shorts, got "
                      f"{len(parsed.get('shorts') or [])}")
    if errors:
        repair = (prompt + "\n\nYour previous reply failed validation:\n- "
                  + "\n- ".join(errors)
                  + "\nReturn the corrected FULL JSON object only.")
        parsed, more = chat_json("shorts-repair", repair, max_tokens=16000)
        entries += more
        errors = []
        for i, short in enumerate(parsed.get("shorts") or []):
            errors += [f"short {i + 1}: {m}" for m in validate_short(short)]
    return parsed, errors, entries
