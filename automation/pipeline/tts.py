"""Narration TTS per beat. Voice avocado_v2:MAI_03, speed 85.

NEVER speeds 82/83 (Day 15 duration glitch). Includes the proven guards:
- a beat rendering absurdly slow (<70 wpm) is retried once at speed 85;
- if still slow (deterministic, Day 21 lesson), re-render at speed 100 and
  pitch-preserving atempo-stretch to ~145 wpm.
Results are cached by text hash, so re-runs and re-used lines are free.
"""
import os

from .util import cached, duration, log, run

VOICE = os.environ.get('TTS_VOICE', 'avocado_v2:MAI_03')
SPEED = 85
TTS_BIN = os.environ.get('TTS_BIN', 'tts')


def _tts(text, out, speed):
    run([TTS_BIN, '--text-stdin', '--voice', VOICE, '--speed', str(speed),
         '--output', out], input=text)


def _render(text, out):
    _tts(text, out, SPEED)
    words = len(text.split())
    d = duration(out)
    wpm = words / d * 60 if d else 0
    log(f"  tts: {words} words, {d:.1f}s, {wpm:.0f} wpm")
    if wpm >= 70:
        return
    log("  tts: SLOW render, retrying once at speed 85")
    _tts(text, out, SPEED)
    d = duration(out)
    wpm = words / d * 60 if d else 0
    log(f"  tts retry: {d:.1f}s, {wpm:.0f} wpm")
    if wpm >= 70:
        return
    target = words / 145.0 * 60.0
    log(f"  tts: deterministic slowdown, re-render @100 + atempo to {target:.1f}s")
    fast = out + '.fast.mp3'
    _tts(text, fast, 100)
    factor = duration(fast) / target
    run(['ffmpeg', '-y', '-v', 'error', '-i', fast,
         '-filter:a', f'atempo={factor:.4f}', '-c:a', 'libmp3lame', out])
    os.remove(fast)
    log(f"  tts fixed: {duration(out):.1f}s")


def render_beats(beats_spec, cache_dir):
    """Return list of mp3 paths, one per beat, in order."""
    paths = []
    for i, beat in enumerate(beats_spec, 1):
        text = beat['narration']
        path, hit = cached(cache_dir, {'tts': text, 'voice': VOICE, 'speed': SPEED},
                           '.mp3', lambda p, t=text: _render(t, p))
        log(f"beat {i} narration {'(cache)' if hit else ''} {duration(path):.1f}s")
        paths.append(path)
    return paths
