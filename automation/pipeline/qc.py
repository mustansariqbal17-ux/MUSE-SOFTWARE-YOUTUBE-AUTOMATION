"""Automatic QC: probe outputs, loudness, faststart, 90/10 split,
envelope re-check on the final file, QC frame extraction, sync list.

Hard failures (run must not ship): audio envelope divergence, missing or
unprobeable outputs, loudness far off target, no faststart.
Warnings: Coverr share under 90%, long graphic holds, clip shorter than
its scene (Ken Burns hold used).
"""
import os

from .audio import envelope_check, measure_loudnorm
from .util import duration, ffprobe, log, run


def _faststart(path):
    with open(path, 'rb') as f:
        head = f.read(4_000_000)
    moov, mdat = head.find(b'moov'), head.find(b'mdat')
    return moov != -1 and (mdat == -1 or moov < mdat), moov, mdat


def _probe_summary(path):
    info = ffprobe(path)
    v = next((s for s in info['streams'] if s['codec_type'] == 'video'), {})
    a = next((s for s in info['streams'] if s['codec_type'] == 'audio'), {})
    return dict(duration_s=round(float(info['format']['duration']), 2),
                bytes=os.path.getsize(path),
                width=v.get('width'), height=v.get('height'),
                vcodec=v.get('codec_name'), acodec=a.get('codec_name'),
                sample_rate=a.get('sample_rate'))


def extract_frames(long_path, segments, shorts, out_dir, qc_dir):
    os.makedirs(qc_dir, exist_ok=True)
    frames = []

    def grab(src, t, name):
        path = os.path.join(qc_dir, name)
        run(['ffmpeg', '-y', '-v', 'error', '-ss', f'{t:.2f}', '-i', src,
             '-frames:v', '1', '-q:v', '3', path], check=False)
        if os.path.exists(path):
            frames.append(path)

    total = duration(long_path)
    grab(long_path, 2, 'frame-hook.jpg')
    seen = set()
    for seg in segments:
        if seg['type'] in ('map', 'chart', 'document') and seg['type'] not in seen:
            seen.add(seg['type'])
            grab(long_path, (seg['start'] + seg['end']) / 2,
                 f"frame-{seg['type']}.jpg")
    grab(long_path, max(total - 25, 1), 'frame-verdict.jpg')
    grab(long_path, max(total - 3, 1), 'frame-end.jpg')
    for i, short in enumerate(shorts):
        grab(os.path.join(out_dir, short['file']), 2, f'frame-short{i + 1}.jpg')
    thumb = os.path.join(out_dir, 'thumbnail-1280.jpg')
    if os.path.exists(thumb):
        frames.append(thumb)
    sheet = _contact_sheet(segments, qc_dir)
    if sheet:
        frames.append(sheet)
    return frames


def _contact_sheet(segments, qc_dir):
    """One labelled frame per Coverr clip: the parent's single-image
    vision check for logos, fake text, watermarks, identifiable people
    and off-topic footage (the Day 41 test proved keyword search alone
    cannot be trusted)."""
    clips = [s for s in segments if s['type'] == 'coverr' and s.get('source')]
    if not clips:
        return None
    try:
        from PIL import Image, ImageDraw
        thumbs = []
        for seg in clips:
            tmp = os.path.join(qc_dir, f"_clip-{seg['clip']['id']}.jpg")
            run(['ffmpeg', '-y', '-v', 'error', '-ss', '2', '-i', seg['source'],
                 '-frames:v', '1', '-vf', 'scale=480:-1', tmp], check=False)
            if not os.path.exists(tmp):
                continue
            im = Image.open(tmp).convert('RGB')
            d = ImageDraw.Draw(im)
            d.rectangle([0, 0, 280, 24], fill=(0, 0, 0))
            d.text((5, 5), f"beat{seg['beat']} {seg['clip']['id']}",
                   fill=(255, 200, 0))
            thumbs.append(im)
            os.remove(tmp)
        if not thumbs:
            return None
        cols = 4
        rows = (len(thumbs) + cols - 1) // cols
        w = max(t.width for t in thumbs)
        h = max(t.height for t in thumbs)
        sheet = Image.new('RGB', (cols * w, rows * h))
        for i, im in enumerate(thumbs):
            sheet.paste(im, ((i % cols) * w, (i // cols) * h))
        path = os.path.join(qc_dir, 'contact-sheet.jpg')
        sheet.save(path, quality=85)
        return path
    except Exception:
        return None


def run_qc(long_path, shorts, segments, pills, raw_wav, out_dir, qc_dir):
    checks, warnings = [], []

    def check(name, ok, detail):
        checks.append(dict(name=name, ok=bool(ok), detail=detail))
        log(f"  QC {'PASS' if ok else 'FAIL'} {name}: {detail}")

    summary = _probe_summary(long_path)
    check('long_probe', summary['vcodec'] == 'h264' and summary['acodec'] == 'aac',
          f"{summary['width']}x{summary['height']} {summary['duration_s']}s "
          f"{summary['bytes']} bytes")
    check('audio_sample_rate', str(summary['sample_rate']) == '48000',
          f"{summary['sample_rate']} Hz (must be 48000, never 96000)")

    env = envelope_check(raw_wav, long_path, 'final-vs-raw')
    check('audio_envelope', env['ok'],
          f"corr={env['corr_full']} divergence_bins={env['divergence_bins']}")

    meas = measure_loudnorm(long_path)
    lufs, peak = float(meas['input_i']), float(meas['input_tp'])
    check('loudness', -17.5 <= lufs <= -14.5 and peak <= -1.0,
          f"{lufs} LUFS, true peak {peak} dBTP")

    fs, moov, mdat = _faststart(long_path)
    check('faststart', fs, f"moov at {moov}, mdat at {mdat}")

    for short in shorts:
        p = os.path.join(out_dir, short['file'])
        s = _probe_summary(p)
        fs_s, _, _ = _faststart(p)
        check(f"short_{short['file']}",
              s['width'] == 1080 and s['height'] == 1920 and fs_s,
              f"{s['width']}x{s['height']} {s['duration_s']}s faststart={fs_s}")

    if summary['bytes'] > 125_000_000:
        warnings.append(
            f"long is {summary['bytes'] / 1e6:.0f}MB, over the 125MB "
            f"channel limit (90% real footage encodes larger than "
            f"graphics; raise CRF in assemble.render_long if needed)")
    total_s = sum(s['dur'] for s in segments)
    coverr_s = sum(s['dur'] for s in segments if s['type'] == 'coverr')
    gfx_s = total_s - coverr_s
    split = round(100 * coverr_s / total_s, 1) if total_s else 0
    if split < 90:
        warnings.append(
            f"Coverr share {split}% is under the owner's 90% rule "
            f"({coverr_s:.0f}s footage / {gfx_s:.0f}s graphics)")
    for seg in segments:
        if seg['type'] != 'coverr' and seg['dur'] > 12:
            warnings.append(
                f"beat {seg['beat']} {seg['type']} scene holds "
                f"{seg['dur']:.0f}s (graphic scenes should stay tight)")
        if seg['type'] == 'coverr' and seg.get('clip') and \
                seg['clip']['duration'] < seg['dur']:
            warnings.append(
                f"beat {seg['beat']} clip {seg['clip']['id']} is "
                f"{seg['clip']['duration']}s for a {seg['dur']:.0f}s scene "
                f"(Ken Burns hold fills the rest)")

    frames = extract_frames(long_path, segments, shorts, out_dir, qc_dir)
    sync = [dict(t=round(p['start'], 2), anchor=p['anchor'],
                 pill=f"{p['big']} | {p['small']}") for p in pills]

    return dict(checks=checks, warnings=warnings,
                hard_fail=any(not c['ok'] for c in checks),
                long=summary, loudness_lufs=lufs, true_peak_dbtp=peak,
                envelope=env, coverr_seconds=round(coverr_s, 1),
                graphics_seconds=round(gfx_s, 1), coverr_split_pct=split,
                qc_frames=[os.path.basename(f) for f in frames],
                sync_spot_checks=sync)
