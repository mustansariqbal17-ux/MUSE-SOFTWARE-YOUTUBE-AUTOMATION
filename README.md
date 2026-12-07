# Muse Software YouTube Automation

A complete, mostly-autonomous production system for a faceless YouTube
documentary channel. Give it a topic and it researches the web, writes a
fact-checked script, plans every scene, downloads licensed ultra-HD stock
footage, draws its own maps/charts, narrates, edits, and quality-checks
the result — producing one ~6-minute long video, 2 Shorts, a thumbnail
and a ready-to-paste description. A human does the final fact-check,
watches the QC frames, and uploads. The software itself **never uploads
and never signs in anywhere**.

Built and proven in daily production in December 2026 for a geo-economic
history documentary channel (one long + two Shorts per day).

## Features

- **AI brain** — one model only, by design: **DeepSeek V4.1 Flash**
  (`deepseek/deepseek-v4.1-flash`, 1M-token context) via
  [CommandCode](https://commandcode.ai). It ranks trending topics,
  plans research, writes scripts/titles/tags/hashtags, generates the
  full scene-by-scene production spec, and can vision-check footage
  contact sheets. The model name is hard-coded; there is no setting to
  change it.
- **Free web research** — [Parallel](https://parallel.ai)'s free,
  keyless MCP search (`web_search` / `web_fetch`). No account, no API
  key, no payment. The model plans searches, Parallel executes them,
  the model compiles a cited research file (every number with source
  name, date and URL; conflicts and gaps flagged; invent nothing).
- **90% licensed ultra-HD footage** — [Coverr](https://coverr.co) Pro
  stock. The downloader always takes the largest rendition (the API's
  `urls.mp4` is only 1080p; true UHD 3840×2160 is the "original"
  rendition — this software knows the difference). QC measures the
  footage/graphics split by screen seconds and warns under 90%.
- **Full sync** — every scene start and every on-screen headline
  ("gold pill") is anchored to the spoken phrase. When the voice says
  a number, place or date, it appears on screen on the word.
- **Signature graphics** — navy/gold Natural Earth maps (highlighted
  countries, labels, zoom views), bar/line/fork charts, and a
  document-highlight card, all drawn by the software.
- **Broadcast-safe audio** — narration rendered separately, measured
  loudnorm to ≈ −16 LUFS / ≤ −1.5 dBTP, muxed without re-encoding,
  and envelope-compared against the raw narration twice. Any
  divergence fails the run instead of shipping a glitch.
- **Self-QC** — ffprobe checks, loudness, faststart, 90/10 split,
  per-clip resolution report, QC frames plus a labelled contact sheet
  (one frame per stock clip) for the human vision check.
- **Resumable** — TTS, downloads, graphics and segments are
  content-hash cached; re-runs after a tweak redo only what changed.
- **No clip reuse** — a used/rejected clip registry stops the same
  stock clip appearing in two videos.
- **Trending Shorts, integrated** — the same single command also
  produces 2 **original standalone Shorts** (own narration, never
  crops of the long; original content is boosted, re-uploads are cut).
  Format from 2026 Shorts research: hook in the first 1.5 seconds
  (big on-screen hook text + spoken number/contradiction/question),
  30–45s sweet spot, payoff delayed to the final seconds, burned-in
  karaoke captions word-by-word (gold highlight, navy pill, safe
  zones clear of the Shorts UI), hard cut every 2–4 seconds,
  full-bleed vertical Coverr footage (largest rendition; relevant
  landscape UHD centre-cropped when the vertical pool is thin), gold
  number pills synced to the voice, and a loop-close final line
  echoing the opening so the Short replays. No music (licence risk;
  trending audio is no longer boosted).

## Architecture

```
                        ┌─────────────────────────────────────────┐
   topic ─────────────► │  BRAIN (DeepSeek V4.1 Flash only)       │
                        │  CHANNEL_BRIEF.md = system context      │
                        │  trending → research → script → spec    │
                        └──────┬───────────────────┬──────────────┘
              search queries   │                   │  spec.json
                        ┌──────▼───────┐           │
                        │ Parallel MCP │           │
                        │ free keyless │           │
                        │ web search   │           │
                        └──────────────┘           │
                        ┌──────────────────────────▼──────────────┐
                        │  RENDER PIPELINE (run.py, 7 stages)     │
                        │  1 TTS narration per beat               │
                        │  2 Coverr UHD fetch + graphics draw     │
                        │  3 segment render (sync anchors)        │
                        │  4 separate audio render + loudnorm     │
                        │  5 assembly: pills, grade, fade, mux    │
                        │  6 standalone trending Shorts (v2)       │
                        │  7 QC: probe/envelope/split/frames      │
                        └──────────────────┬──────────────────────┘
                                           ▼
              video-long-final.mp4 + 2 Shorts + thumbnail
              + description.txt + report.json + qc/ frames
                                           ▼
                        HUMAN: fact-check → watch QC → upload
                        (AI disclosure Yes, pinned sources)
```

## Workflow (one video)

```bash
# 1. (Optional) find today's topic from live news
python3 automation/brain.py trending --out topics.json

# 2. Research the topic on the live web (free, cited)
python3 automation/brain.py research \
  --topic "OPEC+ met and decided nothing" --out research.md

# 3. Model writes the script from the research only
python3 automation/brain.py script \
  --topic topic.txt --research research.md --out script.md

#    >>> HUMAN: fact-check every number against the cited sources <<<

# 4. Model turns the approved script into a production spec
python3 automation/brain.py spec --script script.md --out spec.json

# 5. Render EVERYTHING in one command: long + thumbnail +
#    description + 2 standalone trending Shorts + combined QC
python3 automation/run.py spec.json out/

# 6. HUMAN: check out/qc/contact-sheet.jpg + summary.txt,
#    reject bad clips (automation/used-clips.json), re-run if needed,
#    then upload manually with AI disclosure and pinned sources.
```

Already have a script/spec? Skip straight to step 5. See
`automation/examples/spec-example.json` for a complete worked spec, and
[docs/HOW_TO_USE.md](docs/HOW_TO_USE.md) for the step-by-step guide.

## New system? Start here

**[docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md)** is the complete
installation guide for a brand-new computer (written for a new person or
a new AI agent): system requirements, every software download with
official links, which API keys are required and how to get/store them
safely, step-by-step install + verification commands, how the daily
process works end to end, troubleshooting, and the rules that must never
break.

## Requirements

- Python 3.11+ (3.10 also works)
- FFmpeg + ffprobe on PATH
- A TTS command-line tool (see Configuration — bring your own voice)
- Coverr account with API access (Pro plan for premium/UHD downloads)
- CommandCode account with Provider API access (GOAT plan or above)
- Noto Sans fonts (or set `FONT_BOLD` / `FONT_REGULAR` / `FONT_SEMIBOLD`)
- No Parallel account needed (free keyless search)

## Installation

```bash
git clone https://github.com/<you>/Muse-Software-YouTube-automation.git
cd Muse-Software-YouTube-automation
pip install -r requirements.txt
cp .env.example .env   # then fill in your keys (see below)
```

## Configuration

API keys are read from **environment variables only** — never hard-code
them, never commit them.

| Variable | Required | What it is |
|---|---|---|
| `COVERR_API_KEY` | yes | Coverr API key (coverr.co → account → API). Sent as `x-api-key`. |
| `COMMANDCODE_API_KEY` | yes | CommandCode API key (commandcode.ai → Studio → API Keys). Sent as Bearer. |
| `TTS_BIN` | no | Path to your TTS CLI (default `tts` on PATH). |
| `TTS_VOICE` | no | Voice id passed to the TTS CLI. |
| `COVERR_HELPER` | no | Override path to `helpers/coverr.py`. |
| `NE_GEOJSON` | no | Override path to the Natural Earth countries file. |
| `FONT_BOLD` / `FONT_REGULAR` / `FONT_SEMIBOLD` | no | Font file paths. |

```bash
export COVERR_API_KEY="your-coverr-key"
export COMMANDCODE_API_KEY="your-commandcode-key"
```

**TTS interface:** the pipeline calls
`$TTS_BIN --text-stdin --voice $TTS_VOICE --speed <n> --output <file.mp3>`
with the narration text on stdin. Any TTS CLI matching that interface
works; adapt `automation/pipeline/tts.py` if yours differs. Speed 85 is
the proven setting for the reference voice — never use 82/83 (a known
duration glitch in the reference TTS).

**Channel brief:** edit `automation/CHANNEL_BRIEF.md` with your own
channel name, niche, rules and already-covered topics (template with
placeholders in `docs/CHANNEL_BRIEF.template.md`). This file is the
model's system context on every call — it is what makes the output
sound like *your* channel.

## Spec format (summary)

One JSON file describes the whole video: `title`, `thumbnail`
(Cinematic Editorial 2027: 0–4 words, composition type, hero prompt/image
— see [docs/THUMBNAIL_STYLE_GUIDE.md](docs/THUMBNAIL_STYLE_GUIDE.md)), `output` resolution, `description` (answer lines,
numbered sources, exactly 15 hashtags), `beats[]` (narration text,
ordered `scenes[]`, sync `pills[]`), and `shorts[]` — standalone
Short concepts: `title` (30–50 chars), `hook_text` (≤8 words with a
number/contradiction/question), `narration` (55–100 words, hook in
the first line, payoff last), `loop_close`, vertical-footage
`scenes[]`, sync `pills[]`, exactly 15 `hashtags`. (Legacy range-cut
shorts — title + beat ranges — still validate for old specs.) Scene types: `coverr` (keywords/fallbacks or pinned
`clip_id`), `map`, `chart`, `document`, `still`. Scenes and pills are
anchored to phrases in the narration, which is how sync is enforced.
Validation fails loudly listing every problem before anything renders.
Full details and a worked example: `automation/examples/spec-example.json`
and [docs/HOW_TO_USE.md](docs/HOW_TO_USE.md).

## Brain commands

```bash
python3 automation/brain.py trending --out topics.json
python3 automation/brain.py research --topic "<topic>" --out research.md
python3 automation/brain.py topics --research research.md --out topics.json
python3 automation/brain.py script --topic topic.txt --research research.md --out script.md
python3 automation/brain.py spec --script script.md --out spec.json
python3 automation/brain.py shorts --script script.md --out shorts-spec.json
python3 automation/brain.py footage-review --spec spec.json \
    --candidates candidates.json --image out/qc/contact-sheet.jpg --out picks.json
```

Token usage is logged to `automation/brain-usage.log`. Typical spend:
~45–50k tokens per research run, ~50k for script + spec.

## Rules the software enforces

- **90% Coverr ultra-HD footage/photos**, highest resolution available;
  the remaining ~10% is own signature graphics only (maps, charts,
  document highlight).
- **Thumbnails — Cinematic Editorial 2027**: one dominant subject,
  professional photomontage, cinematic grade (obsidian/deep teal/ivory/
  antique gold/crimson, adapted per story), 0–4 words in Anton, no heavy
  outlines/arrows/clickbait templates, 3840×2160 master + 1280×720 copy,
  3 A/B candidates. Full directive:
  [docs/THUMBNAIL_STYLE_GUIDE.md](docs/THUMBNAIL_STYLE_GUIDE.md).
- **Full sync**: footage, animations, headlines, highlights, thumbnail
  promise and description must match the voice at that exact moment.
- **One AI model only**: DeepSeek V4.1 Flash. Hard-coded.
- **Shorts rules validated in code**: title 30–50 chars, hook with
  number/contradiction/question, loop-close required, ≥6 scenes,
  verbatim anchors, exactly 15 hashtags; QC probes 1080×1920,
  envelope, faststart and caption chunks per Short.
- **Compliance**: licensed or own/generated material only; never
  sponsored partner content on Coverr (Shutterstock/iStock/PremiumBeat
  are not covered by the Coverr licence); honest titles/thumbnails;
  AI disclosure on every upload; no fake engagement; no price
  predictions or financial advice; future events framed conditionally;
  figures date-stamped. See
  [docs/VIDEO_BUILD_STRUCTURE.md](docs/VIDEO_BUILD_STRUCTURE.md).

## Tools & software used

| Tool | Role | Cost |
|---|---|---|
| Python 3 | pipeline, graphics, orchestration | free |
| FFmpeg / ffprobe | editing, loudnorm, QC probing | free |
| DeepSeek V4.1 Flash via CommandCode | research planning, scripts, specs, vision checks | GOAT plan |
| Parallel MCP search | live web research | free, keyless |
| Coverr Pro API | licensed UHD stock footage | Pro plan |
| Natural Earth (public domain) | map data (bundled, 110m countries) | free |
| matplotlib + Pillow + numpy | maps, charts, cards, thumbnails, audio QC | free |
| Local TTS CLI | narration voice | bring your own |

Details in [docs/TOOLS.md](docs/TOOLS.md).

## Costs (typical, per video)

- Parallel search: **free** (keyless tier, rate-limited, cached).
- CommandCode: ~100k tokens of DeepSeek V4.1 Flash (research + script
  + spec) against your plan credits. Off-peak is cheaper.
- Coverr: included in Pro plan; downloads are licensed, no per-clip fee.
- Compute: a full render is ~10–20 minutes on a modest VM; re-runs are
  mostly cache hits.

## Limitations (honest)

- The model cannot browse by itself — Parallel search browses for it,
  and a human must still fact-check every number before render.
- Stock keyword search is semantically weak; off-topic clips happen.
  The contact-sheet reject loop is part of the workflow.
- Word timing inside beats is proportional, not measured; pill sync is
  estimated and spot-checked.
- Coverr's API helper exposes video only (no photos); stills count
  against the 10% graphics budget.
- Free Parallel tier quota is unpublished; on HTTP 429 the research
  command exits with a clear message — wait, or supply your own
  research file.
- Coverr's vertical pool is smaller and true vertical UHD is rare;
  the renderer falls back to centre-cropping relevant landscape UHD.
  Caption timing is proportional, like pill timing.
- No music track (licence risk), no auto-upload (by design).

## Safety

- **Never commit API keys.** `.env` is git-ignored; keys live in
  environment variables only.
- The software never uploads, never signs in, and never touches your
  YouTube account. Uploading stays a human action.
- Check every clip for logos, readable text, identifiable people and
  watermarks before publishing — stock licences include no model/brand
  releases.

## Licence

The code in this repository is the channel owner's own work; see
[LICENSE](LICENSE). Stock footage remains under the
[Coverr licence](https://coverr.co/license) — commercial use in
finished videos is allowed on Pro with no credit required; standalone
resale and AI-training use are not. Map data is Natural Earth
(public domain). You are responsible for your own channel's compliance
with YouTube policy, including AI-content disclosure.
