"""Spec loading and validation.

A spec is one JSON file describing a whole video. Validation fails loudly
with every problem listed at once, before any rendering starts.
See README.md for the format and examples/spec-day41.json for a full example.
"""
import json
import os

from .util import PipelineError, norm_words

SCENE_TYPES = {'coverr', 'map', 'chart', 'document', 'still'}
CHART_TYPES = {'bar', 'line', 'fork'}
MAP_VIEWS = {'world', 'europe', 'asia', 'middle_east', 'americas', 'africa',
             'oceania', 'custom'}


def load_spec(path):
    if not os.path.exists(path):
        raise PipelineError(f"spec file not found: {path}")
    try:
        with open(path) as f:
            spec = json.load(f)
    except json.JSONDecodeError as e:
        raise PipelineError(f"spec is not valid JSON ({path}): {e}")
    errors = validate(spec)
    if errors:
        raise PipelineError("spec validation failed:\n  - " + "\n  - ".join(errors))
    return spec


def _anchor_exists(narration, phrase):
    bw, pw = norm_words(narration), norm_words(phrase or '')
    if not pw:
        return False
    return any(bw[i:i + len(pw)] == pw for i in range(len(bw) - len(pw) + 1))


def validate(spec):
    e = []
    if not isinstance(spec, dict):
        return ["spec root must be a JSON object"]

    title = spec.get('title', '')
    if not title:
        e.append("title is required")
    elif not (20 <= len(title) <= 70):
        e.append(f"title is {len(title)} chars; structure wants 40-60")

    # Cinematic Editorial 2027: 0-4 words, composition type, hero/map.
    comps = {'symbolic_hero', 'power_portrait', 'intelligence_map',
             'evidence', 'photomontage'}
    for label, thumb in [('thumbnail', spec.get('thumbnail') or {})] + [
            (f'thumbnail_candidates[{i}]', c) for i, c in
            enumerate(spec.get('thumbnail_candidates') or [])]:
        lines = thumb.get('lines') or []
        if sum(len(l.get('text', '').split()) for l in lines) > 4:
            e.append(f"{label} text exceeds 4 words (directive: 0-4)")
        comp = thumb.get('composition')
        if comp and comp not in comps:
            e.append(f"{label}.composition {comp!r} not in {sorted(comps)}")
        for l in lines:
            if l.get('color') and l['color'] not in (
                    'ivory', 'gold', 'gold_bright', 'crimson', 'white'):
                e.append(f"{label} line colour {l['color']!r} off-palette")

    out = spec.get('output') or {}
    w, h = out.get('width', 1920), out.get('height', 1080)
    if (w, h) not in [(1920, 1080), (3840, 2160), (2560, 1440)]:
        e.append(f"output {w}x{h} unsupported; use 1920x1080, 2560x1440 or 3840x2160")

    desc = spec.get('description') or {}
    tags = desc.get('hashtags') or []
    if tags and len(tags) != 15:
        e.append(f"description.hashtags has {len(tags)} entries; exactly 15 required")

    beats = spec.get('beats') or []
    if not beats:
        e.append("beats is required and must not be empty")
    for bi, beat in enumerate(beats, 1):
        where = f"beat {bi} ({beat.get('name', '?')})"
        narration = beat.get('narration', '')
        if len(narration.split()) < 10:
            e.append(f"{where}: narration missing or under 10 words")
        scenes = beat.get('scenes') or []
        if not scenes:
            e.append(f"{where}: at least one scene is required")
        for si, scene in enumerate(scenes):
            sw = f"{where} scene {si + 1}"
            stype = scene.get('type')
            if stype not in SCENE_TYPES:
                e.append(f"{sw}: type {stype!r} not in {sorted(SCENE_TYPES)}")
                continue
            if si > 0 and not scene.get('from'):
                e.append(f"{sw}: scenes after the first need a 'from' anchor phrase")
            for key in ('from', 'until'):
                if scene.get(key) and not _anchor_exists(narration, scene[key]):
                    e.append(f"{sw}: {key} anchor not in narration: {scene[key]!r}")
            if stype == 'coverr':
                if not (scene.get('keywords') or scene.get('clip_id')):
                    e.append(f"{sw}: coverr scene needs keywords or clip_id")
            elif stype == 'map':
                m = scene.get('map') or {}
                if m.get('view', 'world') not in MAP_VIEWS:
                    e.append(f"{sw}: map.view {m.get('view')!r} not in {sorted(MAP_VIEWS)}")
                if m.get('view') == 'custom' and not (m.get('xlim') and m.get('ylim')):
                    e.append(f"{sw}: custom map view needs xlim and ylim")
                for state in m.get('states') or []:
                    if state.get('from') and not _anchor_exists(narration, state['from']):
                        e.append(f"{sw}: map state anchor not in narration: {state['from']!r}")
            elif stype == 'chart':
                c = scene.get('chart') or {}
                if c.get('type') not in CHART_TYPES:
                    e.append(f"{sw}: chart.type {c.get('type')!r} not in {sorted(CHART_TYPES)}")
                if c.get('type') == 'bar' and not (
                        c.get('categories') and c.get('values')
                        and len(c['categories']) == len(c['values'])):
                    e.append(f"{sw}: bar chart needs equal-length categories and values")
                if c.get('type') == 'line' and len(c.get('points') or []) < 2:
                    e.append(f"{sw}: line chart needs at least 2 points")
                if c.get('type') == 'fork' and not (c.get('left') and c.get('right')):
                    e.append(f"{sw}: fork chart needs left and right")
            elif stype == 'document':
                d = scene.get('document') or {}
                if not (d.get('title') and d.get('lines')):
                    e.append(f"{sw}: document needs title and lines")
                for state in d.get('states') or []:
                    if state.get('from') and not _anchor_exists(narration, state['from']):
                        e.append(f"{sw}: document state anchor not in narration: {state['from']!r}")
                    for li in state.get('highlight') or []:
                        if not (0 <= li < len(d.get('lines') or [])):
                            e.append(f"{sw}: document highlight line {li} out of range")
            elif stype == 'still':
                if not scene.get('path'):
                    e.append(f"{sw}: still scene needs a path to an image file")
        for pill in beat.get('pills') or []:
            if not pill.get('big'):
                e.append(f"{where}: pill missing 'big' text")
            if not _anchor_exists(narration, pill.get('anchor', '')):
                e.append(f"{where}: pill anchor not in narration: {pill.get('anchor')!r}")

    for si, short in enumerate(spec.get('shorts') or []):
        if short.get('narration') or short.get('scenes'):
            # standalone Short (shorts_v2): original edit, own narration
            e += [f"short {si + 1}: {m}" for m in validate_short(short)]
            continue
        if not short.get('title'):
            e.append(f"short {si + 1}: title required")
        elif not (20 <= len(short['title']) <= 60):
            e.append(f"short {si + 1}: title {len(short['title'])} chars; want 30-50")
        ranges = short.get('ranges') or []
        if not ranges:
            e.append(f"short {si + 1}: ranges required")
        for r in ranges:
            b = r.get('beat', 0)
            if not (1 <= b <= len(beats)):
                e.append(f"short {si + 1}: range beat {b} out of range 1-{len(beats)}")
                continue
            narration = beats[b - 1].get('narration', '')
            for key in ('from', 'until'):
                if r.get(key) and not _anchor_exists(narration, r[key]):
                    e.append(f"short {si + 1}: {key} anchor not in beat {b}: {r[key]!r}")
    return e


# ------------------------------------------------- standalone Shorts (v2)
# 2026 research format: hook in first 1.5s (number / contradiction /
# question), 30-45s sweet spot (~70-110 narration words at channel TTS
# pace), payoff delayed to the final seconds, loop-close echo, one idea,
# title 30-50 chars, original standalone edit (never a plain crop).

_CONTRA = ('but', 'yet', 'still', 'never', 'no one', 'nobody', 'again',
           'twice', 'instead', 'anyway', 'despite', 'without')
# narration spells numbers out ("thirty-six hours") — those are hooks too
_NUMWORDS = ('one', 'two', 'three', 'four', 'five', 'six', 'seven',
             'eight', 'nine', 'ten', 'eleven', 'twelve', 'twenty',
             'thirty', 'forty', 'fifty', 'sixty', 'seventy', 'eighty',
             'ninety', 'hundred', 'thousand', 'million', 'billion',
             'trillion', 'first', 'second', 'third', 'half', 'double')


def _hook_ok(text):
    t = (text or '').lower()
    words = set(norm_words(t))
    return bool(any(c.isdigit() for c in t) or '?' in t
                or any(w in t for w in _CONTRA)
                or words & set(_NUMWORDS))


def validate_short(short):
    """Validate one standalone-Short spec dict. Returns error list."""
    e = []
    if not isinstance(short, dict):
        return ["short must be a JSON object"]
    title = short.get('title', '')
    if not (30 <= len(title) <= 50):
        e.append(f"title {len(title)} chars; want 30-50")
    hook = short.get('hook_text', '')
    if not hook:
        e.append("hook_text required (big on-screen text, first 2s)")
    elif len(hook.split()) > 8:
        e.append("hook_text over 8 words; keep it punchy")
    elif not _hook_ok(hook):
        e.append("hook_text needs a number, contradiction or question")
    lines = short.get('lines') or []
    narration = short.get('narration') or ' '.join(
        l.get('text', '') if isinstance(l, dict) else str(l) for l in lines)
    words = len(narration.split())
    if not (55 <= words <= 100):
        e.append(f"narration {words} words; want 65-90 (30-45s)")
    first = ' '.join(narration.split()[:14])
    if narration and not _hook_ok(first):
        e.append("opening line needs a number, contradiction or question "
                 "in the first ~14 words (1.5s hook)")
    if not short.get('loop_close'):
        e.append("loop_close required (last line echoes the opening)")
    scenes = short.get('scenes') or []
    if len(scenes) < 6:
        e.append(f"scenes {len(scenes)}; want >=6 (cut every 2-4s)")
    for i, scene in enumerate(scenes):
        if not (scene.get('keywords') or scene.get('clip_id')):
            e.append(f"scene {i + 1}: needs keywords or clip_id")
        if scene.get('from') and not _anchor_exists(narration, scene['from']):
            e.append(f"scene {i + 1}: from anchor not in narration: "
                     f"{scene['from']!r}")
    for pill in short.get('pills') or []:
        if not pill.get('big'):
            e.append("pill missing 'big' text")
        if not _anchor_exists(narration, pill.get('anchor', '')):
            e.append(f"pill anchor not in narration: {pill.get('anchor')!r}")
    tags = short.get('hashtags') or []
    if tags and len(tags) != 15:
        e.append(f"hashtags has {len(tags)} entries; exactly 15 required")
    return e
