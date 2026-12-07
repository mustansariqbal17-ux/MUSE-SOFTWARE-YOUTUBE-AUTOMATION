#!/usr/bin/env python3
"""Automated video production for your documentary channel.

Usage: python3 automation/run.py <spec.json> <output_dir>

Input: one spec JSON (title, thumbnail, beats with narration + scenes +
pills, shorts, description). Output in <output_dir>:
  video-long-final.mp4, video-short-main.mp4, video-short-2.mp4,
  thumbnail-1280.jpg, description.txt, report.json, summary.txt, qc/*.jpg
Work files and caches live under <output_dir>/work and automation/cache,
so re-runs resume instead of redoing finished stages.

This tool never uploads and never signs in anywhere. The parent agent
vision-checks qc/ frames, then uploads.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pipeline import (assemble, audio, coverr as coverr_mod, graphics, qc,
                      shorts, shorts_v2, thumbnails)
from pipeline.spec import load_spec
from pipeline.tts import render_beats
from pipeline.util import PipelineError, log

AUTOMATION_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(AUTOMATION_DIR, 'cache')


def build_description(spec, beats):
    desc = spec.get('description') or {}
    lines = []
    if desc.get('answer'):
        lines += [desc['answer'], '']
    lines.append('Chapters:')
    for beat in beats:
        m, s = divmod(int(beat.start), 60)
        lines.append(f"{m}:{s:02d} {beat.name}")
    lines.append('')
    if desc.get('sources'):
        lines.append('Sources:')
        for i, src in enumerate(desc['sources'], 1):
            lines.append(f"{i}. {src}")
        lines.append('')
    lines.append(desc.get('credits',
                          'Stock footage via Coverr (Pro licence); maps drawn '
                          'from Natural Earth public-domain data; charts and '
                          'document card typeset by the channel. Narration is '
                          'synthetic. This video is not financial advice.'))
    if desc.get('hashtags'):
        lines += ['', ' '.join(desc['hashtags'])]
    return '\n'.join(lines) + '\n'


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    spec_path, out_dir = os.path.abspath(argv[1]), os.path.abspath(argv[2])
    spec = load_spec(spec_path)
    spec_dir = os.path.dirname(spec_path)
    work_dir = os.path.join(out_dir, 'work')
    qc_dir = os.path.join(out_dir, 'qc')
    os.makedirs(work_dir, exist_ok=True)
    width = (spec.get('output') or {}).get('width', 1920)
    height = (spec.get('output') or {}).get('height', 1080)
    log(f"=== {spec['title']} ({width}x{height}) -> {out_dir}")

    log('[1/7] narration TTS')
    beat_mp3s = render_beats(spec['beats'], os.path.join(CACHE_DIR, 'tts'))
    beats, total = assemble.build_beats(spec, beat_mp3s)
    words = sum(len(b.words) for b in beats)
    log(f"  {words} words, narration {total:.1f}s")

    log('[2/7] plan segments + fetch Coverr / render graphics')
    segments = assemble.plan_segments(spec, beats, total)
    registry = coverr_mod.load_registry()
    clips = assemble.resolve_sources(segments, spec_dir, work_dir, CACHE_DIR,
                                     width, height, registry)

    log('[3/7] render segments')
    seg_files = assemble.render_segments(segments, work_dir, CACHE_DIR,
                                         width, height)

    log('[4/7] narration audio (separate render, Day 36 rule)')
    raw_wav = audio.concat_narration(beat_mp3s, work_dir)
    audio_final, meas = audio.render_audio(raw_wav, work_dir)
    env_audio = audio.envelope_check(raw_wav, audio_final, 'audio-final-vs-raw')
    if not env_audio['ok']:
        raise PipelineError('audio envelope verification FAILED; not assembling')

    log('[5/7] assemble long (pills + fade, mux audio copy)')
    pills = assemble.plan_pills(spec, beats, total)
    long_path = os.path.join(out_dir, 'video-long-final.mp4')
    assemble.render_long(seg_files, pills, audio_final, total, work_dir,
                         long_path, width, height)

    log('[6/7] thumbnail + shorts')
    thumb_path = os.path.join(out_dir, 'thumbnail-1280.jpg')
    # Cinematic Editorial 2027 (THUMBNAIL_STYLE_GUIDE.md): hero_image/map
    # specs render via thumbnails.py (3840 master + 1280); legacy motif
    # specs fall back to graphics so old runs never break.
    thumb_spec = spec['thumbnail']
    thumb_info = {'file': 'thumbnail-1280.jpg'}
    try:
        thumb_info.update(thumbnails.render_thumbnail_v2(
            thumb_spec, os.path.join(out_dir, 'thumbnail-3840.jpg'),
            thumb_path))
        thumb_info['style'] = 'cinematic-editorial-2027'
        if spec.get('thumbnail_candidates'):
            thumb_info['candidates'] = thumbnails.render_candidates(
                spec['thumbnail_candidates'], out_dir)
    except (ValueError, FileNotFoundError, KeyError) as exc:
        log(f'thumbnail v2 unavailable ({exc}); legacy thumbnail')
        graphics.render_thumbnail(thumb_spec, thumb_path)
        thumb_info['style'] = 'legacy-fallback'
    # Shorts: standalone originals (narration+scenes, shorts_v2) and/or
    # legacy range-cuts from the long; naming follows spec order.
    short_results, short_clip_ids = [], []
    for idx, short in enumerate(spec.get('shorts') or []):
        if short.get('narration') or short.get('scenes'):
            result = shorts_v2.render_short(
                short, os.path.join(out_dir, shorts_v2.NAMES[idx]),
                os.path.join(work_dir, f'short{idx + 1}'), CACHE_DIR,
                registry, excluded_ids=[c['id'] for c in clips] + short_clip_ids,
                label=f'short{idx + 1}')
            short_clip_ids += [c['id'] for c in result['clips']]
            short_results.append(result)
        else:
            legacy = shorts.make_shorts({'shorts': [short]}, beats,
                                        long_path, work_dir, out_dir)[0]
            target = shorts_v2.NAMES[idx]
            if legacy['file'] != target:
                os.replace(os.path.join(out_dir, legacy['file']),
                           os.path.join(out_dir, target))
                legacy['file'] = target
            short_results.append(legacy)

    log('[7/7] QC')
    qc_result = qc.run_qc(long_path, short_results, segments, pills,
                          raw_wav, out_dir, qc_dir)

    with open(os.path.join(out_dir, 'description.txt'), 'w') as f:
        f.write(build_description(spec, beats))

    # register clips only after a completed build, so a failed run does
    # not burn good footage
    for clip in clips:
        if clip['id'] not in registry['used']:
            registry['used'].append(clip['id'])
    for clip_id in short_clip_ids:
        if clip_id not in registry['used']:
            registry['used'].append(clip_id)
    coverr_mod.save_registry(registry)

    report = dict(
        title=spec['title'], words=words, narration_s=round(total, 2),
        beats=[dict(beat=b.index, name=b.name, start=round(b.start, 2),
                    dur=round(b.dur, 2), words=len(b.words)) for b in beats],
        segments=[dict(beat=s['beat'], type=s['type'],
                       start=round(s['start'], 2), end=round(s['end'], 2),
                       clip=(s.get('clip') or {}).get('id'))
                  for s in segments],
        pills_count=len(pills),
        coverr_clips=[{k: c[k] for k in
                       ('id', 'title', 'width', 'height', 'duration',
                        'premium', 'ping_ok')} for c in clips],
        loudnorm_measured=meas,
        thumbnail=dict(thumb_info, bytes=os.path.getsize(thumb_path)),
        shorts=short_results,
        qc=qc_result,
    )
    with open(os.path.join(out_dir, 'report.json'), 'w') as f:
        json.dump(report, f, indent=1)

    summary = [
        f"{spec['title']}",
        f"long: {qc_result['long']['duration_s']}s "
        f"{qc_result['long']['bytes']} bytes "
        f"{qc_result['long']['width']}x{qc_result['long']['height']} "
        f"{qc_result['loudness_lufs']} LUFS / {qc_result['true_peak_dbtp']} dBTP",
        f"Coverr split: {qc_result['coverr_split_pct']}% "
        f"({qc_result['coverr_seconds']}s footage / "
        f"{qc_result['graphics_seconds']}s graphics), {len(clips)} clips",
        'shorts: ' + '; '.join(
            f"{s['title']!r} {s['duration_s']}s" for s in short_results),
        'QC: ' + ('ALL PASS' if not qc_result['hard_fail'] else 'HARD FAIL'),
    ]
    summary += [f"  {'PASS' if c['ok'] else 'FAIL'} {c['name']}: {c['detail']}"
                for c in qc_result['checks']]
    summary += [f"  WARNING: {w}" for w in qc_result['warnings']]
    # combined Shorts QC (standalone v2 shorts carry their own checks)
    for s in short_results:
        sqc = s.get('qc')
        if sqc:
            summary.append(
                f"short QC {s['file']} {s['title']!r}: "
                + ('ALL PASS' if not sqc['hard_fail'] else 'HARD FAIL')
                + f" ({s.get('cuts')} cuts, {s.get('caption_chunks')} "
                  f"caption chunks, hook {s.get('hook_text')!r})")
            summary += [f"  {'PASS' if c['ok'] else 'FAIL'} {c['name']}: "
                        f"{c['detail']}" for c in sqc['checks']]
            summary += [f"  WARNING: {w}" for w in sqc['warnings']]
            summary.append(f"  contact sheet: {sqc['contact_sheet']}")
            summary.append(f"  AI disclosure: {s.get('ai_disclosure')}")
            summary.append(f"  related video: {s.get('related_video')}")
    text = '\n'.join(summary) + '\n'
    with open(os.path.join(out_dir, 'summary.txt'), 'w') as f:
        f.write(text)
    print('\n' + text)
    shorts_fail = any((s.get('qc') or {}).get('hard_fail')
                      for s in short_results)
    return 1 if (qc_result['hard_fail'] or shorts_fail) else 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv))
    except PipelineError as e:
        print(f"\nPIPELINE FAILED: {e}", file=sys.stderr)
        sys.exit(1)
