"""Shared helpers: subprocess, ffprobe, content-hash caching, word timing."""
import hashlib
import json
import os
import re
import subprocess
import sys


class PipelineError(Exception):
    """Fatal, clearly-worded pipeline failure."""


def run(cmd, check=True, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if check and r.returncode != 0:
        raise PipelineError(
            f"command failed ({r.returncode}): {' '.join(map(str, cmd[:8]))} ...\n"
            f"{r.stderr[-2500:]}")
    return r


def ffprobe(path):
    r = run(['ffprobe', '-v', 'error', '-show_streams', '-show_format',
             '-of', 'json', path])
    return json.loads(r.stdout)


def duration(path):
    return float(ffprobe(path)['format']['duration'])


def video_stream(path):
    for s in ffprobe(path)['streams']:
        if s['codec_type'] == 'video':
            return s
    return None


def content_hash(obj):
    """Stable short hash of any JSON-able object / string / bytes."""
    if isinstance(obj, (dict, list)):
        data = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()
    elif isinstance(obj, str):
        data = obj.encode()
    else:
        data = obj
    return hashlib.sha256(data).hexdigest()[:16]


def file_fingerprint(path):
    st = os.stat(path)
    return f"{os.path.basename(path)}:{st.st_size}:{int(st.st_mtime)}"


def cached(cache_dir, key_obj, ext, producer):
    """Return path for key_obj in cache_dir, calling producer(path) if absent.

    producer must write the file at the given path. A zero-byte or missing
    result is treated as failure, never cached as success.
    """
    os.makedirs(cache_dir, exist_ok=True)
    path = os.path.join(cache_dir, content_hash(key_obj) + ext)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return path, True
    tmp = path[:-len(ext)] + '.part' + ext if ext else path + '.part'
    producer(tmp)
    if not os.path.exists(tmp) or os.path.getsize(tmp) == 0:
        raise PipelineError(f"producer made no output for {path}")
    os.replace(tmp, path)
    return path, False


def norm_words(s):
    return re.sub(r'[^a-z0-9 ]', '', s.lower()).split()


class Beat:
    """One narration beat with proportional word timings.

    Word start times are estimated by character weight (len+1) inside the
    beat — the proven Days 36-41 method (faster-whisper unavailable).
    """

    def __init__(self, index, name, text, start, dur):
        self.index = index          # 1-based
        self.name = name
        self.text = text
        self.start = start
        self.dur = dur
        self.end = start + dur
        words = text.split()
        weights = [len(w) + 1 for w in words]
        total = sum(weights)
        self.word_starts = []
        acc = 0.0
        for w in weights:
            self.word_starts.append(acc / total * dur)
            acc += w
        self.words = words

    def anchor(self, phrase, occurrence=1, end=False):
        """Absolute time of a phrase's first word (or just after its last)."""
        bw = norm_words(self.text)
        pw = norm_words(phrase)
        if not pw:
            raise PipelineError(f"beat {self.index}: empty anchor phrase")
        hits = [i for i in range(len(bw) - len(pw) + 1)
                if bw[i:i + len(pw)] == pw]
        if len(hits) < occurrence:
            raise PipelineError(
                f"beat {self.index} ({self.name}): anchor not found: "
                f"{phrase!r} (found {len(hits)}x, wanted occurrence {occurrence})")
        idx = hits[occurrence - 1] + (len(pw) if end else 0)
        if idx >= len(self.word_starts):
            return self.end
        return self.start + self.word_starts[idx]


def log(msg):
    print(msg, flush=True)


def fail(msg):
    print(f"ERROR: {msg}", file=sys.stderr, flush=True)
    raise PipelineError(msg)
