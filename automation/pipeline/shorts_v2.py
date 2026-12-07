"""Standalone trending Shorts renderer (v2, owner order 2026-12-07).

Original 9:16 edits, NOT crops of the long (original content boosted
since Oct 2026; re-uploads cut). Format from 2026 research:
- hook in the first 1.5s: big on-screen hook text (number /
  contradiction / question) + spoken hook, payoff delayed to the end;
- 30-45s sweet spot (QC warns outside 28-48s);
- burned-in karaoke captions, word-by-word gold highlight, navy pill
  background, safe zones (nothing in top 15% / bottom 20% UI areas) —
  most viewers watch muted;
- hard cut / visual change every 2-4s, full-bleed vertical Coverr Pro
  footage (largest rendition), Ken Burns hold when a clip is short;
- loop close: final line echoes the opening and the last cut reuses
  the first clip, so it replays seamlessly;
- gold number pills synced to spoken anchors;
- separate-audio loudnorm + envelope gate (Day 36 rule), faststart.
No music (licence/compliance; trending audio no longer boosted).
This module never uploads and never signs in.

Spec per short:
  {"title": "30-50 chars", "hook_text": "<=8 words, number/contradiction/?",
   "narration": "70-110 words"  (or "lines": [{"text": "..."}, ...]),
   "loop_close": "final echo line (also spoken at narration end)",
   "scenes": [{"keywords": "ocean waves", "fallback_keywords": [...],
               "from": "anchor phrase in narration"}  | {"clip_id": "..."}],
   "pills": [{"anchor": "phrase", "big": "36 HOURS", "small": "..."}],
   "hashtags": ["#...", "... x15"]}
"""
import json
import os
import textwrap

from PIL import Image, ImageDraw, ImageFont

from . import audio as audio_mod
from . import coverr as coverr_mod
from .spec import validate_short
from .tts import render_beats
from .util import Beat, PipelineError, duration, log, run, video_stream

W, H, FPS = 1080, 1920, 30
GRADE = 'eq=saturation=1.06:contrast=1.03:brightness=0.005'
FONT_B = '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'
FONT_SB = '/usr/share/fonts/truetype/noto/NotoSans-SemiBold.ttf'
CAP_Y = 1160          # caption baseline zone (~60% height, above UI)
HOOK_Y = 330          # below top-15% UI zone (288px)
PILL_Y = 640
# Day 47 test lesson: token relevance picked BBQ for 'fire smoke', yoga
# for 'storm clouds', a book for 'rocky coast'. Block people/lifestyle
# titles in Shorts fetches (faces + off-topic both).
TITLE_BLOCKLIST = ('man ', 'woman', 'girl', 'boy ', 'people', 'person',
                   'yoga', 'bbq', 'barbecue', 'grill', 'book', 'carousel',
                   'pool', 'selfie', 'portrait', 'couple', 'dance',
                   'workout', 'fitness', 'makeup', 'fashion')
NAMES = ['video-short-main.mp4', 'video-short-2.mp4',
         'video-short-3.mp4', 'video-short-4.mp4']


def _narration(short):
    if short.get('narration'):
        return short['narration'].strip()
    return ' '.join(l.get('text', '') if isinstance(l, dict) else str(l)
                    for l in short.get('lines') or []).strip()


def _lines(short):
    if short.get('lines'):
        return [l.get('text', '') if isinstance(l, dict) else str(l)
                for l in short['lines'] if (l.get('text') if isinstance(l, dict) else l)]
    # split narration into sentences for per-line TTS timing
    import re
    parts = re.split(r'(?<=[.!?])\s+', _narration(short))
    return [p for p in parts if p.strip()]


def _plan_cuts(short, beat, total):
    """Scene spans from anchors, subdivided into 2-4s cuts."""
    scenes = short['scenes']
    starts = [0.0]
    for scene in scenes[1:]:
        starts.append(beat.anchor(scene['from']) if scene.get('from')
                      else None)
    # fill missing anchors evenly between known points
    known = [(i, s) for i, s in enumerate(starts) if s is not None]
    known.append((len(scenes), total))
    for (i0, s0), (i1, s1) in zip(known, known[1:]):
        for i in range(i0 + 1, i1):
            starts[i] = s0 + (s1 - s0) * (i - i0) / (i1 - i0)
    cuts = []
    for i, scene in enumerate(scenes):
        start = starts[i]
        end = starts[i + 1] if i + 1 < len(scenes) else total
        span = end - start
        if span < 0.8:
            raise PipelineError(
                f"short scene {i + 1} span {span:.2f}s; anchors too close")
        n = max(1, round(span / 3.2))
        while span / n > 4.2:
            n += 1
        for k in range(n):
            cuts.append(dict(scene=i, start=start + span * k / n,
                             end=start + span * (k + 1) / n,
                             dur=span / n, sub=k))
    return cuts


def _render_cut(clip_path, offset, dur, out):
    clip_dur = duration(clip_path) - offset
    frames = max(1, round(dur * FPS))
    if clip_dur >= dur:
        vf = (f'scale={W}:{H}:force_original_aspect_ratio=increase,'
              f'crop={W}:{H},fps={FPS},{GRADE},format=yuv420p')
        run(['ffmpeg', '-y', '-v', 'error', '-ss', f'{offset:.2f}',
             '-i', clip_path, '-t', f'{dur:.3f}', '-vf', vf, '-an',
             '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', out])
    else:
        last = out + '.last.png'
        run(['ffmpeg', '-y', '-v', 'error',
             '-ss', f'{offset + max(clip_dur - 0.1, 0):.2f}', '-i', clip_path,
             '-frames:v', '1', last])
        hold = max(1, round((dur - clip_dur) * FPS))
        big_w, big_h = int(W * 4 / 3), int(H * 4 / 3)
        fc = (f'[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,'
              f'crop={W}:{H},fps={FPS},trim=duration={clip_dur:.3f},'
              f'setpts=PTS-STARTPTS[a];'
              f'[1:v]scale={big_w}:{big_h},'
              f"zoompan=z='min(1+0.0012*on,1.12)':d={hold}"
              f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
              f':s={W}x{H}:fps={FPS}[b];'
              f'[a][b]concat=n=2:v=1:a=0,{GRADE},format=yuv420p[v]')
        run(['ffmpeg', '-y', '-v', 'error', '-ss', f'{offset:.2f}',
             '-i', clip_path, '-loop', '1', '-i', last,
             '-filter_complex', fc, '-map', '[v]',
             '-frames:v', str(frames), '-an', '-c:v', 'libx264',
             '-preset', 'veryfast', '-crf', '18', out])
        os.remove(last)


def _textfile(work_dir, name, text):
    path = os.path.join(work_dir, name)
    with open(path, 'w') as f:
        f.write(text)
    return path


def _overlay_filters(short, beat, total, work_dir):
    """One single-input drawtext graph: hook, karaoke captions, pills.
    (Looped overlay inputs deadlock — Day 37 lesson.)"""
    filters = []
    # --- hook text, first 2.2s, big, centred, safe zone
    hook_lines = textwrap.wrap(short['hook_text'].upper(), width=16)[:3]
    for i, line in enumerate(hook_lines):
        tf = _textfile(work_dir, f'hook{i}.txt', line)
        filters.append(
            f"drawtext=fontfile={FONT_B}:textfile={tf}:expansion=none"
            f":fontsize=96:fontcolor=0xF2C14E:box=1:boxcolor=0x08121ED9"
            f":boxborderw=26:x=(w-text_w)/2:y={HOOK_Y + i * 128}"
            f":enable='between(t,0,2.2)'")
    # --- karaoke captions: 3-word chunks, current word gold
    font = ImageFont.truetype(FONT_B, 58)
    space = font.getlength(' ')
    words = beat.words
    chunks = [words[i:i + 3] for i in range(0, len(words), 3)]
    wi = 0
    for ci, chunk in enumerate(chunks):
        widths = [font.getlength(w) for w in chunk]
        total_w = sum(widths) + space * (len(chunk) - 1)
        x0 = (W - total_w) / 2
        chunk_start = beat.word_starts[wi]
        chunk_end = (beat.word_starts[wi + len(chunk)]
                     if wi + len(chunk) < len(words) else total)
        # navy pill behind whole chunk
        tf = _textfile(work_dir, f'cap{ci}.txt', ' '.join(chunk))
        filters.append(
            f"drawtext=fontfile={FONT_B}:textfile={tf}:expansion=none"
            f":fontsize=58:fontcolor=0xF5F7FA:box=1:boxcolor=0x08121ED9"
            f":boxborderw=20:x={x0:.0f}:y={CAP_Y}"
            f":enable='between(t,{chunk_start:.2f},{chunk_end:.2f})'")
        x = x0
        for j, word in enumerate(chunk):
            w_start = beat.word_starts[wi + j]
            w_end = (beat.word_starts[wi + j + 1]
                     if wi + j + 1 < len(words) else total)
            tf = _textfile(work_dir, f'cap{ci}w{j}.txt', word)
            filters.append(
                f"drawtext=fontfile={FONT_B}:textfile={tf}:expansion=none"
                f":fontsize=58:fontcolor=0xF2C14E"
                f":x={x:.0f}:y={CAP_Y}"
                f":enable='between(t,{w_start:.2f},{w_end:.2f})'")
            x += widths[j] + space
        wi += len(chunk)
    # --- gold number pills, synced to anchors
    pills = []
    for pill in short.get('pills') or []:
        pills.append((beat.anchor(pill['anchor']), pill))
    pills.sort(key=lambda p: p[0])
    for i, (start, pill) in enumerate(pills):
        end = min(pills[i + 1][0] if i + 1 < len(pills) else total,
                  start + 4.0)
        for j, (txt, font_path, size, color, y) in enumerate([
                (pill['big'], FONT_B, 72, '0xF2C14E', PILL_Y),
                (pill.get('small', ''), FONT_SB, 42, '0xF5F7FA', PILL_Y + 96)]):
            if not txt:
                continue
            tf = _textfile(work_dir, f'pill{i}_{j}.txt', txt)
            filters.append(
                f"drawtext=fontfile={font_path}:textfile={tf}:expansion=none"
                f":fontsize={size}:fontcolor={color}:box=1"
                f":boxcolor=0x08121ECC:boxborderw=18:x=56:y={y}"
                f":enable='between(t,{start:.2f},{end:.2f})'")
    return filters, len(chunks)


def _contact_sheet(clip_infos, out_path, label):
    cols = 4
    rows = (len(clip_infos) + cols - 1) // cols
    tw, th = 270, 480
    sheet = Image.new('RGB', (cols * tw, rows * (th + 28)), (10, 10, 10))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(FONT_SB, 20)
    for i, info in enumerate(clip_infos):
        frame = out_path + f'.f{i}.jpg'
        run(['ffmpeg', '-y', '-v', 'error', '-ss',
             f"{min(1.5, info['duration'] / 2):.2f}", '-i', info['path'],
             '-frames:v', '1', '-vf', f'scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th}',
             frame])
        img = Image.open(frame)
        x, y = (i % cols) * tw, (i // cols) * (th + 28)
        sheet.paste(img, (x, y + 28))
        d.text((x + 6, y + 4), f"{label} s{i + 1} {info['id']}",
               font=font, fill=(242, 193, 78))
        os.remove(frame)
    sheet.save(out_path, quality=85)
    return out_path


def render_short(short, out_path, work_dir, cache_dir, registry,
                 excluded_ids=None, label='short'):
    """Render one standalone Short. Returns result dict incl. clips."""
    errors = validate_short(short)
    if errors:
        raise PipelineError('short spec invalid:\n  - ' + '\n  - '.join(errors))
    os.makedirs(work_dir, exist_ok=True)
    narration = _narration(short)
    line_mp3s = render_beats(
        [{'narration': t} for t in _lines(short)],
        os.path.join(cache_dir, 'tts'))
    total = sum(duration(p) for p in line_mp3s)
    beat = Beat(1, short['title'], narration, 0.0, total)
    log(f"  {label}: {len(narration.split())} words, narration {total:.1f}s")

    cuts = _plan_cuts(short, beat, total)
    excluded = set(registry.get('used', [])) | set(registry.get('rejected', []))
    excluded |= set(excluded_ids or [])
    scene_clips = {}
    # Coverr vertical pool is thin (verified 2026-12-07: 'volcano' and
    # 'ship' return 0 vertical hits; single broad words work). Broaden
    # automatically: scene keywords -> fallbacks -> single words ->
    # generic vertical-safe pool, logging every broadening (sync cost
    # is visible, never silent).
    generic = ['sea', 'waves', 'water', 'beach', 'coast', 'mountain',
               'city', 'aerial', 'fire']
    for i, scene in enumerate(short['scenes']):
        span = sum(c['dur'] for c in cuts if c['scene'] == i)
        excl = excluded | {c['id'] for c in scene_clips.values()}
        info = None
        try:
            info = coverr_mod.fetch_scene(
                scene, min(span, 4.2), os.path.join(cache_dir, 'coverr'),
                excl, vertical=True,
                title_blocklist=TITLE_BLOCKLIST)
        except PipelineError:
            info = None
        if info is None or not info.get('relevance'):
            # Vertical pool is thin/off-topic for many subjects (Day 47
            # test: bubbles, carousel, pool). A relevant landscape UHD
            # clip centre-cropped to 9:16 (3840x2160 -> 1215x1920 crop)
            # beats an irrelevant vertical clip for sync. Same licence.
            try:
                land = coverr_mod.fetch_scene(
                    scene, min(span, 4.2),
                    os.path.join(cache_dir, 'coverr'),
                    excl | ({info['id']} if info else set()),
                    vertical=False,
                    title_blocklist=TITLE_BLOCKLIST)
                if land.get('relevance') and (
                        info is None or not info.get('relevance')):
                    log(f"  {label} scene {i + 1}: vertical pick "
                        f"off-topic; using landscape UHD crop "
                        f"{land['id']} {land['width']}x{land['height']}")
                    land['landscape_crop'] = True
                    info = land
            except PipelineError:
                pass
        if info is None:
            words = []
            for kw in [scene.get('keywords')] + list(
                    scene.get('fallback_keywords') or []):
                words += [w for w in (kw or '').split() if len(w) > 3]
            broad = dict(scene)
            broad.pop('clip_id', None)
            broad['keywords'] = words[0] if words else generic[i % len(generic)]
            broad['fallback_keywords'] = words[1:] + \
                generic[i % len(generic):] + generic[:i % len(generic)]
            log(f"  {label} scene {i + 1}: vertical pool empty for "
                f"{scene.get('keywords')!r}; broadening to "
                f"{broad['keywords']!r} + generic fallbacks")
            info = coverr_mod.fetch_scene(
                broad, min(span, 4.2), os.path.join(cache_dir, 'coverr'),
                excl, vertical=True,
                title_blocklist=TITLE_BLOCKLIST)
        scene_clips[i] = info
    if short.get('loop_visual', True) and len(cuts) > 1:
        cuts[-1]['clip_override'] = scene_clips[cuts[0]['scene']]

    cut_files = []
    for ci, cut in enumerate(cuts):
        info = cut.get('clip_override') or scene_clips[cut['scene']]
        room = max(info['duration'] - cut['dur'], 0)
        offset = (cut['sub'] * (cut['dur'] + 1.3)) % room if room > 0.5 else 0
        out = os.path.join(work_dir, f'cut{ci:02d}.mp4')
        _render_cut(info['path'], offset, cut['dur'], out)
        cut_files.append(out)
    log(f"  {label}: {len(cuts)} cuts "
        f"({min(c['dur'] for c in cuts):.1f}-{max(c['dur'] for c in cuts):.1f}s), "
        f"{len(scene_clips)} vertical clips")

    concat_list = os.path.join(work_dir, 'concat.txt')
    with open(concat_list, 'w') as f:
        for cf in cut_files:
            f.write(f"file '{os.path.abspath(cf)}'\n")
    video_only = os.path.join(work_dir, 'video-only.mp4')
    run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0',
         '-i', concat_list, '-c', 'copy', video_only])

    # audio separate (Day 36 rule) + envelope gate
    raw_wav = audio_mod.concat_narration(line_mp3s, work_dir)
    audio_final, meas = audio_mod.render_audio(raw_wav, work_dir)
    env = audio_mod.envelope_check(raw_wav, audio_final, f'{label}-audio')
    if not env['ok']:
        raise PipelineError(f'{label}: audio envelope FAILED; not assembling')

    filters, n_chunks = _overlay_filters(short, beat, total, work_dir)
    filters.append('format=yuv420p')
    video_text = os.path.join(work_dir, 'video-text.mp4')
    run(['ffmpeg', '-y', '-v', 'error', '-i', video_only,
         '-vf', ','.join(filters), '-t', f'{total:.3f}', '-r', str(FPS),
         '-c:v', 'libx264', '-preset', 'veryfast', '-threads', '4',
         '-crf', '21', '-an', video_text])
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    run(['ffmpeg', '-y', '-v', 'error', '-i', video_text, '-i', audio_final,
         '-map', '0:v', '-map', '1:a', '-c', 'copy', '-t', f'{total:.3f}',
         '-movflags', '+faststart', out_path])

    # QC
    vs = video_stream(out_path)
    dur = duration(out_path)
    with open(out_path, 'rb') as f:
        head = f.read(2_000_000)
    env_final = audio_mod.envelope_check(raw_wav, out_path, f'{label}-final')
    warnings = []
    if not (28 <= dur <= 48):
        warnings.append(f'duration {dur:.1f}s outside 28-48s sweet spot')
    if max(c['dur'] for c in cuts) > 4.5:
        warnings.append('a cut exceeds 4.5s (visual-change rule)')
    checks = [
        dict(name='probe_1080x1920',
             ok=bool(vs and vs['width'] == W and vs['height'] == H),
             detail=f"{vs['width']}x{vs['height']} {dur:.2f}s" if vs else 'no stream'),
        dict(name='envelope', ok=env_final['ok'],
             detail=f"corr={env_final['corr_full']} "
                    f"divergence={env_final['divergence_bins']}"),
        dict(name='faststart', ok=0 <= head.find(b'moov') < head.find(b'mdat'),
             detail=f"moov {head.find(b'moov')} mdat {head.find(b'mdat')}"),
        dict(name='captions', ok=n_chunks >= 10,
             detail=f'{n_chunks} karaoke chunks, {len(beat.words)} words'),
        dict(name='hook', ok=bool(short.get('hook_text')),
             detail=short.get('hook_text', '')),
    ]
    qc_dir = os.path.join(work_dir, 'qc')
    os.makedirs(qc_dir, exist_ok=True)
    sheet = _contact_sheet([scene_clips[i] for i in sorted(scene_clips)],
                           os.path.join(qc_dir, f'{label}-contact-sheet.jpg'),
                           label)
    frames = {}
    for name, t in [('hook', 1.0), ('caption', total * 0.5),
                    ('end', max(total - 0.6, 0))]:
        fp = os.path.join(qc_dir, f'{label}-frame-{name}.jpg')
        run(['ffmpeg', '-y', '-v', 'error', '-ss', f'{t:.2f}', '-i', out_path,
             '-frames:v', '1', '-q:v', '3', fp])
        frames[name] = fp
    result = dict(
        file=os.path.basename(out_path), title=short['title'],
        hook_text=short['hook_text'], loop_close=short.get('loop_close'),
        duration_s=round(dur, 2), bytes=os.path.getsize(out_path),
        words=len(narration.split()), cuts=len(cuts),
        caption_chunks=n_chunks,
        clips=[{k: c[k] for k in ('id', 'title', 'width', 'height',
                                  'duration', 'premium', 'ping_ok')}
               for c in scene_clips.values()],
        hashtags=short.get('hashtags') or [],
        ai_disclosure='Yes — synthetic narration, licensed Coverr stock, '
                      'typeset captions (set AI disclosure on upload)',
        related_video='link to the day long (set on upload)',
        qc=dict(checks=checks, warnings=warnings,
                hard_fail=any(not c['ok'] for c in checks),
                contact_sheet=sheet, frames=frames))
    log(f"  {label}: {out_path} {dur:.1f}s {result['bytes']} bytes "
        f"QC {'PASS' if not result['qc']['hard_fail'] else 'HARD FAIL'}"
        + (f" warnings={warnings}" if warnings else ''))
    return result


def make_shorts_v2(shorts_spec, out_dir, work_dir, cache_dir, registry):
    """Render all standalone shorts; returns (results, clip_ids_used)."""
    results, used_ids = [], []
    for idx, short in enumerate(shorts_spec):
        label = f'short{idx + 1}'
        result = render_short(
            short, os.path.join(out_dir, NAMES[idx]),
            os.path.join(work_dir, label), cache_dir, registry,
            excluded_ids=used_ids, label=label)
        results.append(result)
        used_ids += [c['id'] for c in result['clips']]
    return results, used_ids


def main(argv):
    """Standalone: python3 -m pipeline.shorts_v2 <shorts-spec.json> <out_dir>
    Spec file: {"shorts": [...]} or a bare list. Registers clips after a
    completed build, like run.py."""
    if len(argv) != 3:
        print(__doc__)
        return 2
    with open(argv[1]) as f:
        data = json.load(f)
    shorts_spec = data['shorts'] if isinstance(data, dict) else data
    out_dir = os.path.abspath(argv[2])
    automation_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    registry = coverr_mod.load_registry()
    results, used_ids = make_shorts_v2(
        shorts_spec, out_dir, os.path.join(out_dir, 'work'),
        os.path.join(automation_dir, 'cache'), registry)
    for clip_id in used_ids:
        if clip_id not in registry['used']:
            registry['used'].append(clip_id)
    coverr_mod.save_registry(registry)
    with open(os.path.join(out_dir, 'shorts-report.json'), 'w') as f:
        json.dump(results, f, indent=1)
    print(json.dumps([{k: r[k] for k in ('file', 'title', 'duration_s',
                                         'bytes', 'cuts')} for r in results],
                     indent=1))
    return 1 if any(r['qc']['hard_fail'] for r in results) else 0


if __name__ == '__main__':
    import sys
    try:
        sys.exit(main(sys.argv))
    except PipelineError as e:
        print(f"\nSHORTS FAILED: {e}", file=sys.stderr)
        sys.exit(1)
