"""Narration audio: rendered SEPARATELY, muxed with -c:a copy.

Day 36 defect lesson (hard rule): rendering audio inside the big overlay
filter graph corrupted the track from ~4.8s (395.3s of samples timestamped
over 401.3s, 96kHz AAC). So: concat beats -> wav -> measured/linear
loudnorm + 1s afade -> AAC 48kHz m4a, then envelope-verify against the
raw narration. Divergence FAILS the run.
"""
import json
import os
import re

import numpy as np

from .util import PipelineError, duration, log, run


def concat_narration(beat_mp3s, work_dir):
    list_path = os.path.join(work_dir, 'audio-concat.txt')
    with open(list_path, 'w') as f:
        for p in beat_mp3s:
            f.write(f"file '{os.path.abspath(p)}'\n")
    raw = os.path.join(work_dir, 'audio-raw.wav')
    run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0',
         '-i', list_path, '-ar', '48000', '-ac', '2', raw])
    return raw


def measure_loudnorm(path):
    r = run(['ffmpeg', '-i', path, '-af',
             'loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json',
             '-f', 'null', '-'])
    m = re.search(r'\{[^{}]*"input_i"[^{}]*\}', r.stderr, re.S)
    if not m:
        raise PipelineError('loudnorm measurement produced no JSON')
    return json.loads(m.group(0))


def render_audio(raw_wav, work_dir):
    total = duration(raw_wav)
    meas = measure_loudnorm(raw_wav)
    log(f"  loudnorm measured I={meas['input_i']} TP={meas['input_tp']}")
    out = os.path.join(work_dir, 'audio-final.m4a')
    # High-crest narration (quiet integrated, peaks near 0 dB) makes
    # loudnorm fall back to dynamic compression at I=-16, which can
    # drop envelope correlation under the 0.98 gate (Day 47: 0.9796,
    # divergence 0). Step the target down until the envelope passes;
    # QC loudness range is -17.5..-14.5 LUFS. If none pass, keep the
    # I=-16 render so the caller still fails loudly.
    for target in (-16, -16.5, -17, -17.5):
        ln = (f"loudnorm=I={target}:TP=-2.2:LRA=11"
              f":measured_I={meas['input_i']}"
              f":measured_TP={meas['input_tp']}"
              f":measured_LRA={meas['input_lra']}"
              f":measured_thresh={meas['input_thresh']}"
              f":offset={meas['target_offset']}:linear=true")
        run(['ffmpeg', '-y', '-v', 'error', '-i', raw_wav,
             '-af', f'{ln},afade=t=out:st={total - 1:.2f}:d=1,'
                    'aresample=48000',
             '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', out])
        if envelope_check(raw_wav, out, f'audio-I{target}')['ok']:
            if target != -16:
                log(f'  loudnorm target stepped down to I={target} '
                    'for envelope gate')
            return out, meas
    return out, meas


def envelope_check(raw_wav, candidate, label):
    """Compare candidate audio against raw narration. Returns dict; the
    caller decides pass/fail. Divergence = speech where narration is
    silent (bins far above scaled raw), the Day 36 signature."""
    import subprocess
    def env(path):
        r = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1',
                            '-ar', '16000', '-f', 'f32le', '-'],
                           capture_output=True)
        x = np.frombuffer(r.stdout, dtype=np.float32)
        n = 1600
        m = len(x) // n
        x = x[:m * n].reshape(m, n)
        return np.sqrt(np.mean(x ** 2, axis=1)), m / 10.0

    env_raw, d_raw = env(raw_wav)
    env_out, d_out = env(candidate)
    k = min(len(env_raw), len(env_out))
    mask = env_raw[:k] > 0.02
    ratio = float(np.median(env_out[:k][mask] / env_raw[:k][mask]))
    scaled = env_raw[:k] * ratio
    kk = max(k - 10, 1)  # ignore final 1s afade
    rel = np.abs(env_out[:kk] - scaled[:kk]) / np.maximum(scaled[:kk], 0.01)
    over = int(np.sum(env_out[:kk] > scaled[:kk] * 1.35 + 0.01))
    corr30 = float(np.corrcoef(env_out[:300], scaled[:300])[0, 1])
    corr_full = float(np.corrcoef(env_out[:kk], scaled[:kk])[0, 1])
    ok = abs(d_out - d_raw) < 0.15 and corr_full > 0.98 and over == 0
    result = dict(label=label, raw_s=round(d_raw, 3), out_s=round(d_out, 3),
                  gain_ratio=round(ratio, 4), corr_first30=round(corr30, 5),
                  corr_full=round(corr_full, 5), divergence_bins=over,
                  bins_over_35pct=int(np.sum(rel > 0.35)), ok=bool(ok))
    log(f"  envelope {label}: corr30={corr30:.4f} corr={corr_full:.4f} "
        f"divergence_bins={over} dur {d_raw:.2f}/{d_out:.2f} "
        f"{'PASS' if ok else 'FAIL'}")
    return result
