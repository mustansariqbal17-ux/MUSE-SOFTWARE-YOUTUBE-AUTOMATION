#!/usr/bin/env python3
"""Automated video production for <YOUR CHANNEL NAME>.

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

from pipeline import assemble, audio, coverr as coverr_mod, graphics, qc, shorts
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
    graphics.render_thumbnail(spec['thumbnail'], thumb_path)
    short_results = shorts.make_shorts(spec, beats, long_path, work_dir, out_dir)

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
        thumbnail=dict(file='thumbnail-1280.jpg',
                       bytes=os.path.getsize(thumb_path)),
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
    text = '\n'.join(summary) + '\n'
    with open(os.path.join(out_dir, 'summary.txt'), 'w') as f:
        f.write(text)
    print('\n' + text)
    return 1 if qc_result['hard_fail'] else 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv))
    except PipelineError as e:
        print(f"\nPIPELINE FAILED: {e}", file=sys.stderr)
        sys.exit(1)
