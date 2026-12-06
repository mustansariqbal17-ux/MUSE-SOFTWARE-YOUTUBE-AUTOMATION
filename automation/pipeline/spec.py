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

    thumb = spec.get('thumbnail') or {}
    lines = thumb.get('lines') or []
    if not lines:
        e.append("thumbnail.lines is required (max 3 words total)")
    elif sum(len(l.get('text', '').split()) for l in lines) > 3:
        e.append("thumbnail text exceeds 3 words")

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
