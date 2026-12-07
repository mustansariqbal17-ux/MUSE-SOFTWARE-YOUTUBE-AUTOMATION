"""Assembly: spec scenes -> timed segments -> pills -> final long video.

Proven Days 36-41 method, generalised:
- scene durations follow narration; scene starts are anchor phrases;
- Coverr clip scenes trim, or clip + Ken Burns hold on the last frame;
- graphic/still scenes are zoompan holds (graphics static, stills slow zoom);
- segments rendered CRF 18, concat-copied, then ONE single-input drawtext
  graph burns gold pills + 1s fade (looped overlay inputs deadlock under
  memory pressure — Day 37 lesson), CRF 23;
- audio is muxed -c:a copy from the separately rendered track (Day 36
  lesson). This module never filters audio.
"""
import os

from . import coverr as coverr_mod
from . import graphics
from .util import (Beat, PipelineError, cached, content_hash, duration,
                   file_fingerprint, log, run)

FPS = 30
GRADE = 'eq=saturation=1.06:contrast=1.03:brightness=0.005'
FONT_B = '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'
FONT_SB = '/usr/share/fonts/truetype/noto/NotoSans-SemiBold.ttf'


def build_beats(spec, beat_mp3s):
    beats, t = [], 0.0
    for i, (bspec, mp3) in enumerate(zip(spec['beats'], beat_mp3s), 1):
        d = duration(mp3)
        beats.append(Beat(i, bspec.get('name', f'Beat {i}'),
                          bspec['narration'], t, d))
        t += d
    return beats, t


def plan_segments(spec, beats, total):
    """Flatten spec scenes (expanding map/document states) into timed
    segments: dicts with beat, type, start, end, dur, scene payload."""
    segments = []
    for beat, bspec in zip(beats, spec['beats']):
        scenes = bspec['scenes']
        starts = []
        for si, scene in enumerate(scenes):
            if si == 0:
                starts.append(beat.start)
            else:
                starts.append(beat.anchor(scene['from'],
                                          scene.get('from_occurrence', 1)))
        for si, scene in enumerate(scenes):
            start = starts[si]
            end = starts[si + 1] if si + 1 < len(scenes) else beat.end
            if scene.get('until'):
                end = min(end, beat.anchor(scene['until'],
                                           scene.get('until_occurrence', 1)))
            if end - start < 0.5:
                raise PipelineError(
                    f"beat {beat.index} scene {si + 1} ({scene['type']}) is "
                    f"{end - start:.2f}s; anchors too close together")
            segments.extend(_expand_states(beat, scene, start, end))
    segments.sort(key=lambda s: s['start'])
    # close any gaps (until anchors) by extending the previous segment
    for i in range(len(segments) - 1):
        if segments[i]['end'] < segments[i + 1]['start']:
            segments[i]['end'] = segments[i + 1]['start']
            segments[i]['dur'] = segments[i]['end'] - segments[i]['start']
    if segments and segments[-1]['end'] < total:
        segments[-1]['end'] = total
        segments[-1]['dur'] = total - segments[-1]['start']
    return segments


def _expand_states(beat, scene, start, end):
    """Map/document scenes may carry anchored states (highlight sweeps)."""
    payload_key = {'map': 'map', 'document': 'document'}.get(scene['type'])
    states = (scene.get(payload_key) or {}).get('states') if payload_key else None
    if not states:
        return [dict(beat=beat.index, type=scene['type'], scene=scene,
                     start=start, end=end, dur=end - start, state=None)]
    starts = [start]
    for state in states[1:]:
        starts.append(beat.anchor(state['from'], state.get('from_occurrence', 1))
                      if state.get('from') else starts[-1])
    out = []
    for i, state in enumerate(states):
        s = starts[i]
        e = starts[i + 1] if i + 1 < len(states) else end
        if e - s < 0.4:
            raise PipelineError(
                f"beat {beat.index} {scene['type']} state {i + 1} is "
                f"{e - s:.2f}s; state anchors too close")
        out.append(dict(beat=beat.index, type=scene['type'], scene=scene,
                        start=s, end=e, dur=e - s, state=state))
    return out


def resolve_sources(segments, spec_dir, work_dir, cache_dir, width, height,
                    registry):
    """Fetch Coverr clips and render graphics; attach seg['source'] path
    and seg['clip'] info. Returns list of clip infos used."""
    excluded = set(registry.get('used', [])) | set(registry.get('rejected', []))
    chosen = []
    for seg in segments:
        scene = seg['scene']
        if seg['type'] == 'coverr':
            info = coverr_mod.fetch_scene(
                scene, seg['dur'], os.path.join(cache_dir, 'coverr'),
                excluded | {c['id'] for c in chosen})
            seg['source'] = info['path']
            seg['clip'] = info
            seg['offset'] = scene.get('offset', 0)
            chosen.append(info)
        elif seg['type'] in ('map', 'chart', 'document'):
            payload = dict(scene[seg['type']])
            if seg['state']:
                payload = {**payload, **{k: v for k, v in seg['state'].items()
                                         if k not in ('from', 'from_occurrence')}}
            payload.pop('states', None)
            key = {'gfx': seg['type'], 'payload': payload, 'w': width, 'h': height}

            def produce(path, t=seg['type'], p=payload, st=seg['state']):
                if t == 'map':
                    graphics.render_map(p, path, width, height)
                elif t == 'chart':
                    graphics.render_chart(p, path, width, height)
                else:
                    graphics.render_document(
                        p, (st or {}).get('highlight', []), path, width, height)

            path, _ = cached(os.path.join(cache_dir, 'graphics'), key,
                             '.png', produce)
            seg['source'] = path
        elif seg['type'] == 'still':
            path = scene['path']
            if not os.path.isabs(path):
                path = os.path.join(spec_dir, path)
            if not os.path.exists(path):
                raise PipelineError(f"still not found: {path}")
            seg['source'] = path
    return chosen


def _render_segment(seg, out, width, height):
    frames = max(1, round(seg['dur'] * FPS))
    src = seg['source']
    if seg['type'] == 'coverr':
        offset = seg.get('offset', 0)
        clip_dur = duration(src) - offset
        if clip_dur >= seg['dur']:
            vf = (f'scale={width}:{height}:force_original_aspect_ratio=increase,'
                  f'crop={width}:{height},fps={FPS},{GRADE},format=yuv420p')
            run(['ffmpeg', '-y', '-v', 'error', '-ss', str(offset), '-i', src,
                 '-t', f"{seg['dur']:.3f}", '-vf', vf, '-an', '-c:v', 'libx264',
                 '-preset', 'veryfast', '-crf', '18', out])
        else:
            last = out + '.last.png'
            run(['ffmpeg', '-y', '-v', 'error',
                 '-ss', str(offset + clip_dur - 0.1), '-i', src,
                 '-frames:v', '1', last])
            hold_frames = max(1, round((seg['dur'] - clip_dur) * FPS))
            big_w, big_h = int(width * 4 / 3), int(height * 4 / 3)
            fc = (f'[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,'
                  f'crop={width}:{height},fps={FPS},trim=duration={clip_dur:.3f},'
                  f'setpts=PTS-STARTPTS[a];'
                  f'[1:v]scale={big_w}:{big_h},'
                  f"zoompan=z='min(1+0.0006*on,1.10)':d={hold_frames}"
                  f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                  f':s={width}x{height}:fps={FPS}[b];'
                  f'[a][b]concat=n=2:v=1:a=0,{GRADE},format=yuv420p[v]')
            run(['ffmpeg', '-y', '-v', 'error', '-ss', str(offset), '-i', src,
                 '-loop', '1', '-i', last, '-filter_complex', fc, '-map', '[v]',
                 '-frames:v', str(frames), '-an', '-c:v', 'libx264',
                 '-preset', 'veryfast', '-crf', '18', out])
            os.remove(last)
    else:
        zoom = 'min(1+0.0005*on,1.08)' if seg['type'] == 'still' else '1'
        big_w, big_h = int(width * 4 / 3), int(height * 4 / 3)
        vf = (f'scale={big_w}:{big_h}:force_original_aspect_ratio=increase,'
              f'crop={big_w}:{big_h},'
              f"zoompan=z='{zoom}':d={frames}:x='iw/2-(iw/zoom/2)'"
              f":y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={FPS},"
              f'{GRADE},format=yuv420p')
        run(['ffmpeg', '-y', '-v', 'error', '-loop', '1', '-i', src,
             '-vf', vf, '-frames:v', str(frames), '-an', '-c:v', 'libx264',
             '-preset', 'veryfast', '-crf', '18', out])


def render_segments(segments, work_dir, cache_dir, width, height):
    """Render segments in parallel (ffmpeg subprocesses; zoompan is
    single-threaded, so serial rendering wastes the machine)."""
    from concurrent.futures import ThreadPoolExecutor
    seg_dir = os.path.join(work_dir, 'segments')
    os.makedirs(seg_dir, exist_ok=True)

    def one(i_seg):
        i, seg = i_seg
        key = {'seg': seg['type'], 'src': file_fingerprint(seg['source']),
               'dur': round(seg['dur'], 3), 'offset': seg.get('offset', 0),
               'w': width, 'h': height}
        path, hit = cached(os.path.join(cache_dir, 'segments'), key, '.mp4',
                           lambda p, s=seg: _render_segment(s, p, width, height))
        log(f"  seg {i + 1}/{len(segments)} beat{seg['beat']} "
            f"{seg['start']:.1f}-{seg['end']:.1f}s {seg['type']}"
            f"{' (cache)' if hit else ''}")
        return path

    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(one, enumerate(segments)))


def plan_pills(spec, beats, total):
    pills = []
    for beat, bspec in zip(beats, spec['beats']):
        for pill in bspec.get('pills') or []:
            start = beat.anchor(pill['anchor'], pill.get('occurrence', 1))
            pills.append(dict(beat=beat.index, anchor=pill['anchor'],
                              big=pill['big'], small=pill.get('small', ''),
                              start=start, beat_end=beat.end))
    pills.sort(key=lambda p: p['start'])
    for i, p in enumerate(pills):
        nxt = pills[i + 1]['start'] if i + 1 < len(pills) else total
        p['end'] = min(nxt, p['beat_end'], p['start'] + 7.0)
    return pills


def render_long(seg_files, pills, audio_final, total, work_dir, out_path,
                width, height):
    """Concat segments, burn pills + fade in one graph, mux audio copy."""
    concat_list = os.path.join(work_dir, 'concat.txt')
    with open(concat_list, 'w') as f:
        for sf in seg_files:
            f.write(f"file '{os.path.abspath(sf)}'\n")
    video_only = os.path.join(work_dir, 'video-only.mp4')
    run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0',
         '-i', concat_list, '-c', 'copy', video_only])
    log(f"  video-only {duration(video_only):.2f}s (narration {total:.2f}s)")

    s = width / 1920
    pill_dir = os.path.join(work_dir, 'pills')
    os.makedirs(pill_dir, exist_ok=True)
    filters = []
    for i, p in enumerate(pills):
        for j, (txt, font, size, color, y) in enumerate([
                (p['big'], FONT_B, int(64 * s), '0xF2C14E', f'h-{int(218 * s)}'),
                (p['small'], FONT_SB, int(40 * s), '0xF5F7FA', f'h-{int(132 * s)}')]):
            if not txt:
                continue
            tf = os.path.join(pill_dir, f'dt{i:03d}_{j}.txt')
            with open(tf, 'w') as f:
                f.write(txt)
            filters.append(
                f"drawtext=fontfile={font}:textfile={tf}:expansion=none"
                f":fontsize={size}:fontcolor={color}:box=1"
                f":boxcolor=0x08121ECC:boxborderw={int(18 * s)}"
                f":x={int(70 * s)}:y={y}"
                f":enable='between(t,{p['start']:.2f},{p['end']:.2f})'")
    filters.append(f'fade=t=out:st={total - 1:.2f}:d=1')
    filters.append('format=yuv420p')
    video_fade = os.path.join(work_dir, 'video-fade.mp4')
    run(['ffmpeg', '-y', '-v', 'error', '-i', video_only,
         '-vf', ','.join(filters), '-t', f'{total:.3f}', '-r', str(FPS),
         '-c:v', 'libx264', '-preset', 'veryfast', '-threads', '4', '-crf', '26',
         '-an', video_fade])
    run(['ffmpeg', '-y', '-v', 'error', '-i', video_fade, '-i', audio_final,
         '-map', '0:v', '-map', '1:a', '-c', 'copy', '-t', f'{total:.3f}',
         '-movflags', '+faststart', out_path])
    log(f"  long: {out_path} {os.path.getsize(out_path)} bytes "
        f"{duration(out_path):.2f}s")
    return out_path
