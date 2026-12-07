# How to use — step by step

For a new user, from zero to a finished video ready to upload.

## 0. What you need first

1. **Python 3.10+** and **FFmpeg** installed (`python3 --version`,
   `ffmpeg -version`).
2. **Coverr Pro account** — sign up at coverr.co, then create an API
   key in your account settings.
3. **CommandCode account on the GOAT plan or above** (the Provider API
   is not available on the Go plan) — commandcode.ai → Studio → API
   Keys → Generate API key.
4. **A TTS command-line tool** that accepts
   `--text-stdin --voice <id> --speed <n> --output <file.mp3>`.
5. No Parallel account — web search is free and keyless.

## 1. Install

```bash
git clone https://github.com/<you>/Muse-Software-YouTube-automation.git
cd Muse-Software-YouTube-automation
pip install -r requirements.txt
export COVERR_API_KEY="your-coverr-key"
export COMMANDCODE_API_KEY="your-commandcode-key"
```

Quick smoke tests:

```bash
python3 helpers/coverr.py search "city skyline aerial" --page-size 3
echo "Reply with exactly: OK" > /tmp/prompt.txt
python3 helpers/commandcode.py chat /tmp/prompt.txt --max-tokens 50
```

Both should return JSON. If CommandCode answers `403
upgrade_required`, your plan has no Provider API access.

## 2. Teach it your channel

Edit `automation/CHANNEL_BRIEF.md`: replace every `<PLACEHOLDER>` with
your channel name, handle, niche, audience, cadence, rules and the
list of topics you have already covered (so it never repeats one).
This file is sent to the model on every call. The example brief is a
faceless geo-economic history documentary channel; keep the structure,
change the facts.

Also read `docs/VIDEO_BUILD_STRUCTURE.md` — the video format rules
(hook, beats, title/thumbnail, 90% footage, full sync, compliance).

## 3. Make a video (full autonomous flow)

```bash
# a) Optional: what's trending in your niche today?
python3 automation/brain.py trending --out topics.json

# b) Research your topic on the live web (free Parallel search).
#    Output: research.md with cited facts + research-raw.json evidence.
python3 automation/brain.py research \
  --topic "The strait that moves 60% of world grain" --out research.md

# c) Write the script. Put the chosen title/angle in topic.txt first.
echo "Title: ... Angle: ..." > topic.txt
python3 automation/brain.py script \
  --topic topic.txt --research research.md --out script.md
```

**Stop. Fact-check `script.md` against the sources in `research.md`.**
Fix anything wrong, trim narration to ~760–850 words, confirm the
title is honest and the thumbnail (Cinematic Editorial 2027, 0–4 words,
see THUMBNAIL_STYLE_GUIDE.md) complements it without repeating it.
This human gate is not optional.

```bash
# d) Turn the approved script into a production spec (validated JSON).
#    The spec includes 2 standalone trending-Short concepts.
python3 automation/brain.py spec --script script.md --out spec.json
#    (Or generate Shorts separately and merge the array into the spec:
#     python3 automation/brain.py shorts --script script.md --out shorts.json)

# e) Render EVERYTHING in one command: long + thumbnail + description
#    + 2 standalone trending Shorts + combined QC.
python3 automation/run.py spec.json out/
```

Outputs in `out/`: `video-long-final.mp4`, `video-short-main.mp4`,
`video-short-2.mp4`, `thumbnail-3840.jpg` + `thumbnail-1280.jpg`,
`description.txt`,
`report.json`, `summary.txt`, and `qc/` frames (incl. Shorts contact
sheets + hook/caption frames).

**Trending Shorts format (built in):** original standalone edits, not
crops — hook text + spoken number/contradiction/question in the first
1.5s, 30–45s, payoff in the final seconds, burned-in karaoke captions
(word-by-word, gold highlight, safe zones), hard cut every 2–4s,
full-bleed vertical Coverr footage, loop-close line echoing the
opening. The validator rejects Shorts without a real hook/loop.

## 4. Quality-check before upload

1. Read `out/summary.txt` — QC must be ALL PASS; note the Coverr split
   (target ≥90%) and any warnings.
2. Open `out/qc/contact-sheet.jpg` — one labelled frame per stock
   clip. Reject anything off-topic, or showing logos, readable fake
   text, identifiable faces or watermarks: add its id to `rejected`
   in `automation/used-clips.json`, tighten that scene's keywords in
   `spec.json`, and re-run step (e). Caches make re-runs fast.
   Optionally let the model pre-judge:
   `python3 automation/brain.py footage-review --spec spec.json --candidates candidates.json --image out/qc/contact-sheet.jpg --out picks.json`
3. Watch the first 30 seconds and spot-check headline sync against
   the voice. Check each Short's hook frame (first 2s) and captions.

## 5. Upload (manual, by design)

The software never uploads. In YouTube Studio: upload the long with
the exact title/description from `description.txt` (15 hashtags),
custom thumbnail, **AI disclosure = Yes**, not made for kids, Public.
Post and pin the sources comment. Upload both Shorts with their own
titles, AI disclosure Yes, and set the related-video link to the long.
Verify the public pages show the right title, description and
hashtags. Back up the files, then delete local media if you wish —
keep scripts, specs and reports.

## 6. Writing a spec by hand

Skip the brain entirely if you prefer: copy
`automation/examples/spec-example.json`, change title/narration/scenes,
and run step (e). Key rules:

- Beats in spoken order; scenes anchored with `from` phrases that
  appear verbatim in the narration.
- Coverr keywords broad and simple (2–3 words) plus 1–2 fallbacks —
  "boats marina" works, "harbour dawn boats" returns nothing.
- Map/chart/document scenes are tight inserts; footage carries ~90%
  of screen time.
- One gold pill per spoken number/place/date.
- Exactly 15 hashtags, top 3 first; thumbnail 0–4 words, Cinematic
  Editorial 2027 style (docs/THUMBNAIL_STYLE_GUIDE.md), 3840×2160 master
  + 1280×720 upload copy, 3 A/B candidates.
- Shorts: title 30–50 chars, `hook_text` ≤8 words with a
  number/contradiction/question, narration 55–100 words (hook first
  line, payoff last), `loop_close` echoing the opening, ≥6 vertical
  scenes, 15 hashtags.

## Troubleshooting

- **`COMMANDCODE_API_KEY ... is not set`** — export the variable in
  the same shell.
- **HTTP 403 `upgrade_required`** — CommandCode plan has no Provider
  API access (GOAT or above required). Do not retry unchanged.
- **Parallel HTTP 429** — free-tier rate limit. Wait a few minutes
  (results are cached) or supply your own research file to
  `brain.py script`.
- **Model output truncated** — reasoning tokens eat the budget; the
  brain already requests large caps and fails loudly if truncated.
- **Coverr download ping failed** — known Coverr API quirk, recorded
  in the report; files are verified by probe and frames instead.
- **Watermarked premium clip** — premium URLs expire; the pipeline
  always fetches fresh. Delete the cached clip and re-run.
- **Slow render** — default 1920×1080 output from UHD source is the
  sweet spot; 3840×2160 output is a spec option but much slower.
