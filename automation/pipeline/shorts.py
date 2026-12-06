"""Shorts cut from the verified long: vertical centre crop, title overlay
48px, loopable ranges from the spec (beat + anchor phrases)."""
import os
import textwrap

from PIL import Image, ImageDraw, ImageFont

from .util import log, run

FONT_B = '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'


def _title_png(text, path):
    img = Image.new('RGBA', (1080, 420), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT_B, 48)
    y = 60
    for line in textwrap.wrap(text, width=26):
        w = d.textlength(line, font=f)
        d.rounded_rectangle([(1080 - w) / 2 - 28, y - 14,
                             (1080 + w) / 2 + 28, y + 66],
                            radius=18, fill=(8, 18, 30, 210))
        d.text(((1080 - w) / 2, y), line, font=f, fill=(242, 193, 78, 255))
        y += 92
    img.save(path)


def make_shorts(spec, beats, long_path, work_dir, out_dir):
    """Returns list of dicts(file, title, duration_s, bytes, ranges)."""
    results = []
    names = ['video-short-main.mp4', 'video-short-2.mp4',
             'video-short-3.mp4', 'video-short-4.mp4']
    for idx, short in enumerate(spec.get('shorts') or []):
        chunks = []
        for r in short['ranges']:
            beat = beats[r['beat'] - 1]
            start = (beat.anchor(r['from'], r.get('from_occurrence', 1))
                     if r.get('from') else beat.start)
            end = (beat.anchor(r['until'], r.get('until_occurrence', 1), end=True)
                   if r.get('until') else beat.end)
            chunks.append((start, end))
        total = sum(e - s for s, e in chunks)
        inputs = []
        for s, e in chunks:
            inputs += ['-ss', f'{s:.2f}', '-t', f'{e - s:.2f}', '-i', long_path]
        title_png = os.path.join(work_dir, f'short{idx}-title.png')
        _title_png(short['title'], title_png)
        inputs += ['-loop', '1', '-i', title_png]
        n = len(chunks)
        fc = [f"[{i}:v]crop='ih*9/16':ih,scale=1080:1920,fps=30,setsar=1[v{i}]"
              for i in range(n)]
        fc.append(''.join(f'[v{i}]' for i in range(n)) +
                  f'concat=n={n}:v=1:a=0[vc]')
        fc.append(f'[vc][{n}:v]overlay=0:120,format=yuv420p[vout]')
        fc.append(''.join(f'[{i}:a]' for i in range(n)) +
                  f'concat=n={n}:v=0:a=1,afade=t=out:st={total - 0.3:.2f}:d=0.3[aout]')
        out = os.path.join(out_dir, names[idx])
        run(['ffmpeg', '-y', '-v', 'error'] + inputs +
            ['-filter_complex', ';'.join(fc), '-map', '[vout]', '-map', '[aout]',
             '-t', f'{total:.2f}', '-c:v', 'libx264', '-preset', 'veryfast',
             '-crf', '23', '-c:a', 'aac', '-b:a', '128k',
             '-movflags', '+faststart', out])
        log(f"  short {short['title']!r} {total:.1f}s {os.path.getsize(out)} bytes")
        results.append(dict(file=os.path.basename(out), title=short['title'],
                            duration_s=round(total, 2),
                            bytes=os.path.getsize(out),
                            ranges=[[round(s, 2), round(e, 2)] for s, e in chunks]))
    return results
