"""Coverr Pro stock fetch via helpers/coverr.py.

Rules enforced here:
- real footage only: AI-generated hits are filtered out client-side (the
  helper's -is_ai_generated filter does not reliably exclude them);
- landscape, downloadable, never a clip id in the used-clips registry,
  never the same clip twice in one video (unless pinned by clip_id);
- prefer duration >= scene need, then UHD (>=3840 wide), then HD;
- download fresh every time a clip is first needed (premium URLs expire
  and then silently serve watermarked files), ffprobe-verify the result;
- the download-stats ping failure is known and acceptable; files are
  verified by probe + QC frames instead. It is recorded, never hidden.
Sponsored partner content (Shutterstock/iStock/PremiumBeat) cannot be
identified from search metadata; the parent vision-checks QC frames.
"""
import json
import os

from .util import PipelineError, duration, log, run, video_stream

HELPER = os.environ.get('COVERR_HELPER') or os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), 'helpers', 'coverr.py')
REGISTRY = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), 'used-clips.json')


def load_registry():
    if os.path.exists(REGISTRY):
        with open(REGISTRY) as f:
            return json.load(f)
    return {'used': [], 'rejected': []}


def save_registry(reg):
    with open(REGISTRY, 'w') as f:
        json.dump(reg, f, indent=1)


def search(keywords, page_size=20, vertical=False):
    r = run(['python3', HELPER, 'search', keywords,
             '--page-size', str(page_size),
             '--filter', f"is_vertical:{str(vertical).lower()},"
                         '-is_ai_generated:true'],
            check=False)
    if r.returncode != 0:
        raise PipelineError(f"Coverr search failed for {keywords!r}: {r.stderr[-500:]}")
    try:
        return json.loads(r.stdout).get('hits', [])
    except json.JSONDecodeError:
        raise PipelineError(f"Coverr search returned non-JSON for {keywords!r}")


def _relevance(hit, keywords):
    """Keyword-token overlap with the clip title/tags. Duration/resolution
    ranking alone picked off-topic clips in the Day 41 test (a skull-painted
    man for 'night sky', a rooftop pool for 'city aerial'), so relevance
    outranks everything except being usable at all."""
    text = (hit.get('title') or '').lower()
    tags = hit.get('tags') or []
    if isinstance(tags, list):
        text += ' ' + ' '.join(str(t).lower() for t in tags)
    words = {w for w in ''.join(
        c if c.isalnum() else ' ' for c in text).split() if len(w) > 2}
    return sum(1 for w in keywords.lower().split()
               if len(w) > 2 and w in words)


def _rank(hit, need_s, keywords='', vertical=False):
    dur = float(hit.get('duration') or 0)
    width = hit.get('max_width') or 0
    height = hit.get('max_height') or 0
    rel = _relevance(hit, keywords)
    if vertical:
        # Shorts: full-height vertical first (1080x1920 target; true
        # vertical UHD is rare on Coverr, largest rendition still used)
        res = (0 if height >= 1920 else 1 if height >= 1280 else 2)
    else:
        res = (0 if width >= 3840 else 1 if width >= 1920 else 2)
    return (
        0 if rel else 1,                    # on-topic first
        -rel,                               # more keyword matches first
        0 if dur >= need_s else 1,          # long enough
        res,                                # UHD/full-height, HD, rest
        abs(dur - max(need_s, 8)),          # then closest duration
    )


def _download(clip_id, dest):
    r = run(['python3', HELPER, 'download', clip_id, dest], check=False)
    ping_ok = None
    try:
        ping_ok = json.loads(r.stdout).get('download_ping')
    except Exception:
        pass
    if r.returncode != 0 or not os.path.exists(dest) or os.path.getsize(dest) == 0:
        raise PipelineError(
            f"Coverr download failed for {clip_id}: {(r.stdout + r.stderr)[-500:]}")
    return ping_ok


def fetch_scene(scene, need_s, cache_dir, excluded_ids, vertical=False,
                title_blocklist=()):
    """Pick + download one clip for a coverr scene.

    Returns dict(id, title, path, width, height, duration, premium, ping_ok).
    excluded_ids: registry + already-chosen ids for this video.
    vertical=True searches 9:16 stock for Shorts (largest rendition,
    same licence/reject rules).
    """
    os.makedirs(cache_dir, exist_ok=True)
    pinned = scene.get('clip_id')
    keyword_sets = [scene.get('keywords')] + list(scene.get('fallback_keywords') or [])
    keyword_sets = [k for k in keyword_sets if k]

    candidates = []
    if pinned:
        candidates = [{'id': pinned, 'title': '(pinned by spec)',
                       'duration': 9999, 'max_width': 3840, 'max_height': 2160,
                       'is_premium': None}]
    else:
        for keywords in keyword_sets:
            hits = search(keywords, vertical=vertical)
            usable = [h for h in hits
                      if not h.get('is_ai_generated')
                      and h.get('downloadable')
                      and not any(b in (h.get('title') or '').lower()
                                  for b in title_blocklist)
                      and (((h.get('max_height') or 0) > (h.get('max_width') or 0))
                           if vertical else
                           ((h.get('max_width') or 0) > (h.get('max_height') or 0)))
                      and h['id'] not in excluded_ids]
            usable.sort(key=lambda h: _rank(h, need_s, keywords, vertical))
            log(f"  coverr {keywords!r}: {len(hits)} hits, {len(usable)} usable")
            candidates.extend(usable)
            if usable and _relevance(usable[0], keywords) \
                    and float(usable[0].get('duration') or 0) >= need_s:
                break
    if not candidates:
        raise PipelineError(
            f"no usable Coverr clip for keywords {keyword_sets} "
            f"(need {need_s:.0f}s); broaden keywords or pin a clip_id")

    errors = []
    for hit in candidates[:6]:
        dest = os.path.join(cache_dir, hit['id'] + '.mp4')
        ping_ok = 'cached'
        try:
            have = os.path.exists(dest) and os.path.getsize(dest) > 0
            if have and (hit.get('max_width') or 0) >= 3840:
                # Cache may hold the old 1080p rendition (helper fixed
                # 2026-12-06 to fetch the largest/original rendition);
                # re-download so the 90% share is genuinely ultra HD.
                vs0 = video_stream(dest)
                if vs0 and vs0['width'] < 3840:
                    have = False
            if have and vertical and (hit.get('max_height') or 0) >= 1920:
                vs0 = video_stream(dest)
                if vs0 and vs0['height'] < 1920:
                    have = False
            if not have:
                ping_ok = _download(hit['id'], dest)
            vs = video_stream(dest)
            if not vs:
                raise PipelineError('no video stream')
            info = dict(id=hit['id'], title=hit.get('title', ''),
                        path=dest, width=vs['width'], height=vs['height'],
                        duration=round(duration(dest), 2),
                        premium=hit.get('is_premium'), ping_ok=ping_ok,
                        relevance=_relevance(
                            hit, ' '.join(k for k in keyword_sets if k)))
            log(f"  coverr picked {info['id']} {info['width']}x{info['height']} "
                f"{info['duration']}s premium={info['premium']} ping={ping_ok}")
            return info
        except PipelineError as e:
            errors.append(f"{hit['id']}: {e}")
            if os.path.exists(dest):
                os.remove(dest)
    raise PipelineError("all Coverr candidates failed:\n  " + "\n  ".join(errors))
