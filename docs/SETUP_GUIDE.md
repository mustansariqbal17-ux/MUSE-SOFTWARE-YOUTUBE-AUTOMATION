# Complete Setup Guide — install on a new system, from zero

This guide is for a new person **or a new AI agent** setting this system up
on a brand-new computer. Follow it top to bottom, in order. When you finish
the verification steps in §6, the system is ready to produce videos.

> **Golden rule for agents:** if a step fails, read the error, check
> §11 Troubleshooting, and check the official documentation linked in §13
> before declaring something impossible. Never invent an API key, a price,
> or a fact. Never sign in to any account without the owner's explicit
> go-ahead (§12).

---

## 1. What this system does

A mostly-autonomous production system for a **faceless YouTube documentary
channel** (finance, economics, geopolitics, history, global power). Give it
a topic; it produces, in **one render command**:

- 1 long video (~6 minutes, 1920×1080 default, up to 3840×2160)
- 2 original standalone trending Shorts (1080×1920, 30–45s, hook in the
  first 1.5s, karaoke captions, loop-close ending — never crops of the long)
- Thumbnail in the channel's signature style (3840×2160 master +
  1280×720 upload copy, 3 A/B candidates)
- Ready-to-paste description (answer first, chapters, numbered sources,
  exactly 15 hashtags)
- QC report: loudness, voice-sync envelope check, 90%-footage split,
  contact sheet of every stock clip for human vision check

The flow is: **research → script → spec → render → human QC → manual
upload**. The software itself **never uploads and never signs in anywhere** —
publishing is always a human action with manual gates (§7).

### The AI brain

One model only, by owner rule: **DeepSeek V4.1 Flash**
(`deepseek/deepseek-v4.1-flash`, 1M-token context) via
[CommandCode](https://commandcode.ai). The model name is hard-coded in
`automation/pipeline/brain.py`; there is no setting to change it, and no
other model may be used on this provider. Brain commands:

```bash
python3 automation/brain.py trending   --out topics.json
python3 automation/brain.py research   --topic "<topic>" --out research.md
python3 automation/brain.py topics     --research research.md --out topics.json
python3 automation/brain.py script     --topic topic.txt --research research.md --out script.md
python3 automation/brain.py spec       --script script.md --out spec.json
python3 automation/brain.py shorts     --script script.md --out shorts-spec.json
python3 automation/brain.py footage-review --spec spec.json \
    --candidates candidates.json --image out/qc/contact-sheet.jpg --out picks.json
```

Web research uses [Parallel](https://parallel.ai)'s **free, keyless** MCP
search — no account, no key, no payment (§5.3). The model plans searches,
Parallel executes them, the model compiles a cited research file. The model
must not invent facts; it returns a fact-gaps list instead. A human still
fact-checks every number before rendering.

`automation/CHANNEL_BRIEF.md` is the model's system context on every call:
channel identity, niche, structure rules, compliance gates, and every topic
already covered (so it never repeats one). Edit it for your channel (§6.7).

---

## 2. System requirements

| Item | Minimum | Recommended | Why |
|---|---|---|---|
| OS | Linux, macOS, or Windows with WSL2 | Linux (Ubuntu 22.04+) | Pipeline is Python + FFmpeg; proven on Linux |
| CPU | 4 cores | 8+ cores | Segment rendering runs 3 parallel workers; a cold render is ~10–20 min on a modest VM |
| RAM | 8 GB | 16 GB | UHD clip decoding + parallel segments |
| Disk | 30 GB free | 100 GB+ free | UHD stock downloads, content-hash cache, renders (~100 MB per long video, cache grows; safe to prune, it rebuilds) |
| Internet | Broadband | Fast, unmetered | UHD clips are tens of MB each; ~20–40 clips per video |
| GPU | Not required | — | Everything is CPU (FFmpeg software encode) |

**Important disk warning:** never put video intermediates in `/tmp` — on
many systems it is a small RAM disk (tmpfs) and a render will die with
"No space left on device". Keep work on real disk inside the project folder.

---

## 3. Software to download and install

Install these in order. Official links only.

### 3.1 Git
- Download: <https://git-scm.com/downloads>
- Linux: `sudo apt install git` · macOS: `brew install git` ·
  Windows: installer from the link above (or use WSL2, §3.7)
- Check: `git --version`

### 3.2 Python 3.11 or newer
- Download: <https://www.python.org/downloads/>
- Linux: `sudo apt install python3 python3-pip python3-venv`
- macOS: `brew install python@3.12`
- Windows: installer from python.org — tick **"Add python.exe to PATH"**
- Check: `python3 --version` (must print 3.11+; the code also runs on
  3.10, but 3.11+ is the supported target for new installs)

### 3.3 FFmpeg + ffprobe (the video editor)
- Download: <https://ffmpeg.org/download.html>
- Linux: `sudo apt install ffmpeg`
- macOS: `brew install ffmpeg`
- Windows: download a release build from the link above, unzip, and add
  its `bin` folder to PATH (in WSL2 just use the Linux command)
- Check: `ffmpeg -version` and `ffprobe -version` — both must work.
  FFmpeg does all editing: joining clips/maps/charts, headline pills,
  loudness normalisation, Shorts rendering. ffprobe does QC probing.

### 3.4 Python packages (`requirements.txt`)
Installed in §6.3 with pip. What they are:
- `requests` — HTTP client (Coverr API, CommandCode API, Parallel MCP)
- `numpy` — audio envelope maths for the voice-sync QC gate
- `Pillow` — maps, charts, document cards, thumbnails, contact sheets
- `matplotlib` — chart rendering

### 3.5 Fonts (free, OFL licence)
Thumbnail typography uses three Google Fonts. Font binaries are **not**
stored in this repo; download them once into `automation/assets/fonts/`
(licence texts are already in that folder):

- **Anton** — <https://fonts.google.com/specimen/Anton> ·
  direct file: <https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf>
- **Barlow Condensed ExtraBold** — <https://fonts.google.com/specimen/Barlow+Condensed> ·
  direct file: <https://github.com/google/fonts/raw/main/ofl/barlowcondensed/BarlowCondensed-ExtraBold.ttf>
- **Inter Black** — <https://fonts.google.com/specimen/Inter> ·
  direct file: <https://github.com/google/fonts/raw/main/ofl/inter/Inter%5Bopsz%2Cwght%5D.ttf>
  (save/rename it to `Inter-Black.ttf`)

```bash
cd automation/assets/fonts
curl -L -o Anton-Regular.ttf https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf
curl -L -o BarlowCondensed-ExtraBold.ttf https://github.com/google/fonts/raw/main/ofl/barlowcondensed/BarlowCondensed-ExtraBold.ttf
curl -L -o "Inter-Black.ttf" "https://github.com/google/fonts/raw/main/ofl/inter/Inter%5Bopsz%2Cwght%5D.ttf"
cd ../../..
```

In-video headline pills use Noto Sans by default
(<https://fonts.google.com/noto>); on Linux:
`sudo apt install fonts-noto-core`, or point `FONT_BOLD` / `FONT_REGULAR` /
`FONT_SEMIBOLD` at font files you already have (§6.5).

### 3.6 Map data — already included
Natural Earth 110m countries (public domain,
<https://www.naturalearthdata.com>) is bundled at
`assets/geo/ne_110m_countries.geojson`. Nothing to download. Override with
the `NE_GEOJSON` environment variable if you keep it elsewhere.

### 3.7 Windows note
Use **WSL2** (Windows Subsystem for Linux, Ubuntu):
<https://learn.microsoft.com/windows/wsl/install>. Then follow all Linux
commands inside the WSL terminal. Keep the project inside the Linux
filesystem (`~/...`), not under `/mnt/c/`, for render speed.

### 3.8 Browser (for publishing only)
Any modern browser (Chrome recommended) for YouTube Studio uploads and
Test & Compare. The software never drives the browser; a human uploads.

### 3.9 Optional: faster-whisper (not required)
Word timing inside narration beats is proportional (estimated, then
spot-checked) because no speech-recognition aligner is bundled. If you
want measured word timings you can add
[faster-whisper](https://github.com/SYSTRAN/faster-whisper)
(`pip install faster-whisper`) and wire it into the timing code yourself —
the system works correctly without it.

### 3.10 Text-to-speech (bring your own voice)
Narration needs a TTS command-line tool. The reference system uses a local
TTS CLI with voice id `avocado_v2:MAI_03` at speed 85. On a new system,
install **any** TTS CLI that matches this interface, or adapt
`automation/pipeline/tts.py` to yours:

```
$TTS_BIN --text-stdin --voice $TTS_VOICE --speed <n> --output <file.mp3>
```

(narration text arrives on stdin). Set `TTS_BIN` (default `tts` on PATH)
and `TTS_VOICE` in your environment (§6.5). Use a voice you have the
rights to use commercially. Speed 85 is the proven setting for the
reference voice — never use 82/83 (a known duration glitch in that TTS).

---

## 4. Accounts you need (before API keys)

| Account | Plan needed | Where | Used for |
|---|---|---|---|
| Coverr | **Pro** (paid) | <https://coverr.co> | Licensed ultra-HD stock footage (~90% of every video) |
| CommandCode | **GOAT or above** (Provider API access) | <https://commandcode.ai> | DeepSeek V4.1 Flash brain (research planning, scripts, specs) |
| Parallel | **None** — free, keyless | <https://parallel.ai> | Live web search for research |
| Google / YouTube | Free channel | <https://studio.youtube.com> | Publishing (manual), AI disclosure, Test & Compare |
| Google Drive | Free/paid | <https://drive.google.com> | Backup archive of finished videos |
| GitHub | Free | <https://github.com> | This repo; your own copy/fork |
| fal.ai (optional) | Pay-as-you-go | <https://fal.ai> | AI hero stills for thumbnails when no strong real photo exists |

Only Coverr and CommandCode cost money. Everything else is free or
bring-your-own.

---

## 5. API keys — what, where, and how to store them safely

### 5.0 The one safety rule

Keys live **only in environment variables** (or a local `.env` file that is
git-ignored). **Never** hard-code a key in code, never commit it, never
paste it into chat/logs/issues, never put it in a URL. If a key is ever
exposed, rotate it immediately (create a new key in the provider's
dashboard, delete the old one) and share the new key only through a secure
store, never in plain chat.

The repo ships `.env.example` (placeholders) and a `.gitignore` that
excludes `.env`, caches, media and logs. Copy `.env.example` to `.env`,
fill in your real values, and load it in your shell (§6.5) — or export the
variables directly. `.env.example` explained:

```bash
COVERR_API_KEY=<redacted>
COMMANDCODE_API_KEY=<redacted>
# Optional:
# TTS_BIN=tts
# TTS_VOICE=avocado_v2:MAI_03
```

### 5.1 Coverr Pro — `COVERR_API_KEY` (required)

1. Sign up at <https://coverr.co> and subscribe to the **Pro** plan
   (premium + ultra-HD downloads need it).
2. In your account settings, create an **API key**.
3. Set it as `COVERR_API_KEY`. The helper sends it in the `x-api-key`
   header; you never type it into code.

**Licence rules you must follow** (full text: <https://coverr.co/license>):
- Commercial use in finished videos is allowed; editing/remixing allowed.
- **No credit needed on Pro** (only the free Demo API tier must credit).
- Premium clips must be the **non-watermarked** download. Signed premium
  URLs expire after ~24 hours and then silently serve a watermarked file —
  the pipeline always fetches fresh URLs and never stores them; you must
  still check every premium clip for a watermark before publishing.
- **Never use sponsored partner content** shown on Coverr (Shutterstock,
  iStock, PremiumBeat) — it is **not** covered by the Coverr licence.
- No standalone resale, no AI-training use.
- No model/brand/landmark releases — QC every clip for logos, readable
  text and identifiable people.

**Ultra-HD method (important):** the Coverr API's `urls.mp4` is only the
1080p rendition and `urls.mp4_preview` is 360p, even when the clip is
3840×2160. True ultra HD is in `default_variant.renditions[]` as type
`original` (token-signed URL). `helpers/coverr.py` already always
downloads the largest rendition and reports the real width/height — if you
ever write your own downloader, copy that logic or you will silently ship
1080p.

### 5.2 CommandCode — `COMMANDCODE_API_KEY` (required)

1. Sign up at <https://commandcode.ai> on the **GOAT plan or above**
   (Provider API access is not included in the Go plan — it returns
   `403 upgrade_required`).
2. Go to **Studio → API Keys → Generate API key**.
3. Set it as `COMMANDCODE_API_KEY`. Sent as a Bearer token to
   `https://api.commandcode.ai/provider/v1/chat/completions`
   (OpenAI-compatible). Docs: <https://commandcode.ai/docs/provider>.

**Hard rule:** the only model this system may call is
**`deepseek/deepseek-v4.1-flash`** (1M context). It is hard-coded in
`automation/pipeline/brain.py` and `helpers/commandcode.py`. Do not add a
model setting, do not call any other model on this provider.

Typical spend: ~45–50k tokens per research run, ~50k for script + spec
(~100k per video), logged to `automation/brain-usage.log`. Off-peak hours
are cheaper; check current pricing in the provider docs.

### 5.3 Parallel free web search — NO key (required behaviour)

Research uses Parallel's free keyless MCP endpoint
`https://mcp.parallel.ai/mcp` (`web_search` / `web_fetch`, streamable HTTP
MCP / JSON-RPC). Docs:
<https://docs.parallel.ai/integrations/mcp/quickstart>.

- **Never send any credential to Parallel.** Keyless calls are free at
  lower rate limits; calls with a key/OAuth bill money. The client in
  `automation/pipeline/websearch.py` sends no `Authorization` header by
  design — keep it that way.
- It self-limits (≥8s between calls, backoff on HTTP 429, results cached
  under `automation/cache/search/`). On free-tier exhaustion the research
  command exits with code 2 and a clear message: wait, or supply your own
  research file to `brain.py script`.

### 5.4 Optional: image generator for thumbnail heroes

Thumbnails follow the Cinematic Editorial 2027 directive
([THUMBNAIL_STYLE_GUIDE.md](THUMBNAIL_STYLE_GUIDE.md)): one dominant
cinematic subject, professional photomontage. Prefer a strong real Coverr
UHD frame; when stock cannot show the concept, generate a hero still with
an image model (reference system: fal.ai flux models, <https://fal.ai>,
pay-as-you-go API key) — **no text in the generated image** (typography is
rendered separately for accuracy), no real-person likeness, no fake logos.
Save the still and reference it as `hero_image` in the spec; the render
itself stays offline/deterministic. AI disclosure on upload covers AI
heroes (§7).

### 5.5 Google / YouTube / Drive / GitHub (no API keys in this system)

- **YouTube channel:** create at <https://studio.youtube.com>. Publishing
  is manual (§7); the software holds no YouTube credentials.
- **Google Drive:** create an archive folder (e.g. "Final Videos",
  "Shorts") and back up every finished video + thumbnail; verify backups
  by exact byte size before deleting any local copy.
- **GitHub:** clone/fork this repo with your own account. Never commit
  `.env`, media, caches or logs (`.gitignore` already excludes them).

### 5.6 Environment variables reference

| Variable | Required | Meaning |
|---|---|---|
| `COVERR_API_KEY` | yes | Coverr API key (sent as `x-api-key`) |
| `COMMANDCODE_API_KEY` | yes | CommandCode API key (sent as Bearer) |
| `TTS_BIN` | no | Path to your TTS CLI (default `tts` on PATH) |
| `TTS_VOICE` | no | Voice id passed to the TTS CLI |
| `COVERR_HELPER` | no | Override path to `helpers/coverr.py` |
| `NE_GEOJSON` | no | Override path to the Natural Earth countries file |
| `FONT_BOLD` / `FONT_REGULAR` / `FONT_SEMIBOLD` | no | Noto Sans (or other) font file paths for in-video pills |

---

## 6. Installation, step by step

### 6.1 Clone the repo
```bash
git clone https://github.com/<owner>/MUSE-SOFTWARE-YOUTUBE-AUTOMATION.git
cd MUSE-SOFTWARE-YOUTUBE-AUTOMATION
```
(Replace `<owner>` with the account that hosts your copy.)

### 6.2 Create a virtual environment
```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows WSL/macOS/Linux
# Windows native PowerShell: .venv\Scripts\Activate.ps1
```

### 6.3 Install Python packages
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 6.4 Install FFmpeg + fonts
Follow §3.3 and §3.5, then confirm:
```bash
ffmpeg -version && ffprobe -version
ls automation/assets/fonts/   # Anton-Regular.ttf, BarlowCondensed-ExtraBold.ttf, Inter-Black.ttf
```

### 6.5 Set your keys
```bash
cp .env.example .env
# edit .env with your real keys, then load it:
set -a; source .env; set +a
# …or export directly:
export COVERR_API_KEY="your-coverr-key"
export COMMANDCODE_API_KEY="your-commandcode-key"
export TTS_BIN="tts"                 # your TTS CLI
export TTS_VOICE="your-voice-id"
```

### 6.6 Verify everything (do not skip)
```bash
# 1. All code compiles
python3 -m compileall automation helpers

# 2. Brain + renderer help work (shorts command must be listed)
python3 automation/brain.py --help
python3 automation/run.py --help

# 3. Example spec validates clean
python3 - <<'EOF'
import sys
sys.path.insert(0, 'automation')
from pipeline.spec import load_spec, validate
spec = load_spec('automation/examples/spec-example.json')
print('validate errors:', validate(spec))
EOF

# 4. Coverr key works (search only, downloads nothing)
python3 helpers/coverr.py search "city skyline aerial" --page-size 3

# 5. CommandCode key + the one model exist in the catalog
python3 helpers/commandcode.py models-check
```
Expected: compile silent OK; help text printed; `validate errors: []`;
Coverr returns JSON hits; models-check confirms
`deepseek/deepseek-v4.1-flash` is present. A `403 upgrade_required` from
CommandCode means your plan has no Provider API access (§5.2) — upgrade,
do not retry unchanged.

### 6.7 Teach it your channel
Edit `automation/CHANNEL_BRIEF.md`: replace every placeholder with your
channel name, handle, niche, audience, cadence, rules and topics already
covered (template: [CHANNEL_BRIEF.template.md](CHANNEL_BRIEF.template.md)).
Read [VIDEO_BUILD_STRUCTURE.md](VIDEO_BUILD_STRUCTURE.md) (video format)
and [THUMBNAIL_STYLE_GUIDE.md](THUMBNAIL_STYLE_GUIDE.md) (thumbnail
directive) before your first production.

---

## 7. How the process works, end to end (daily)

One video = one long + 2 Shorts. The stages, with the human gates marked:

1. **Topic (optional):** `brain.py trending` ranks today's topics from live
   news (Parallel free search), or pick from your plan.
2. **Research:** `brain.py research --topic "..." --out research.md` —
   model plans searches → Parallel executes → cited research file (every
   number with source name, date, URL; conflicts/gaps flagged).
3. **Script:** `brain.py script` writes title, thumbnail concept,
   ~760–850-word narration, description, sources, 15 hashtags, tags —
   from the research only, inventing nothing.
4. **🛑 HUMAN GATE — fact-check:** verify every number/date/quote against
   the cited sources. Fix the script, date-stamp "now" figures, frame
   future events conditionally, confirm the title is honest and the
   thumbnail complements it without repeating it. **Never skip this.**
5. **Spec + Shorts:** `brain.py spec` turns the approved script into a
   validated JSON production spec (beats, scenes anchored to spoken
   phrases, sync pills, thumbnail concepts, 2 standalone Short concepts).
   Validation fails loudly listing every problem before anything renders.
6. **Render (one command):** `python3 automation/run.py spec.json out/`
   - TTS narration per beat (cached by text hash)
   - Coverr UHD footage fetch (largest rendition, ffprobe-verified,
     used/rejected registry so clips never repeat across videos) +
     own maps/charts/document graphics drawn
   - Segment rendering with sync anchors; gold headline pills appear on
     the spoken number/place/date
   - Audio rendered separately: measured loudnorm ≈ −16 LUFS,
     true-peak ≤ −1.5 dBTP, muxed without re-encoding, envelope-compared
     against raw narration — divergence fails the run
   - 2 standalone trending Shorts (see rules below)
   - Thumbnail 3840×2160 + 1280×720 (+ A/B candidates)
   - QC: probe, faststart, loudness, envelope, 90/10 footage split,
     contact sheet
7. **🛑 HUMAN GATE — vision check:** read `out/summary.txt` (QC must be
   ALL PASS) and open `out/qc/contact-sheet.jpg`. Reject off-topic clips,
   logos, readable fake text, faces, watermarks: add the clip id to
   `rejected` in `automation/used-clips.json`, tighten that scene's
   keywords (or pin a known-good `clip_id`), re-run step 6 — caches make
   re-runs fast. Optionally pre-judge with `brain.py footage-review`.
   Watch the first 30 seconds; spot-check pill sync and each Short's hook
   frame + captions.
8. **Backup:** upload long + thumbnail + Shorts to your Drive archive;
   verify each file by **exact byte size** before trusting the backup.
9. **🛑 HUMAN GATE — publish (manual, by design):** in YouTube Studio,
   duplicate-check the exact title first, then upload the long with the
   exact title/description from `description.txt` (exactly 15 hashtags —
   more makes YouTube ignore all of them), custom thumbnail (or upload
   the 3 candidates to **Test & Compare**; winner is picked by watch-time
   share), **AI disclosure = Yes**, not made for kids, Public. Post and
   pin the sources comment. Upload both Shorts with their own titles,
   one-line description + same 15 hashtags, AI disclosure Yes, and set
   the related-video link to the long.
10. **Verify live:** open the public pages; confirm title, description,
    hashtags, thumbnail. A scheduler/agent report is never proof — only
    the live page is.
11. **Cleanup:** once published and Drive backup verified, delete local
    media copies; keep scripts, specs, reports and logs. Never delete the
    Drive archive.

### Thumbnail rules (summary — full directive in THUMBNAIL_STYLE_GUIDE.md)
Cinematic Editorial 2027: one dominant subject, meaningful concept per
video, professional photomontage, cinematic lighting/depth, 0–4 powerful
words in Anton/Barlow Condensed/Inter Black, signature palette (obsidian
`#101820`, deep teal `#164B54`, ivory `#EDE5D5`, antique gold `#B89A58`,
crimson `#B8292F`) adapted per story, negative space, thumbnail complements
the title. Composition types: symbolic cinematic hero, historical power
portrait, geopolitical intelligence map, investigative evidence, conceptual
editorial photomontage. Avoid cheap clickbait templates, excessive black
outlines, random stock, repetitive orange/red, unnecessary circles/arrows/
emojis, fake shocked faces, oversaturation, artificial glow, generic
SECRET/HIDDEN/SHOCKING. Workflow: 3 genuinely different concepts →
licensed/public-domain imagery → compose + grade → typography rendered
separately → preview desktop + small mobile → evaluate → export the 3
strongest (3840×2160 JPG/PNG, sRGB, bottom-right corner clear) for
YouTube A/B testing.

### Trending Shorts rules (summary)
Original standalone edits, never crops of the long. Hook in the first
1.5 seconds (big hook text + spoken number/contradiction/question), 30–45s,
payoff delayed to the final seconds, burned-in karaoke captions word by
word (current word gold, safe zones clear of Shorts UI), hard cut every
2–4 seconds, full-bleed 1080×1920 Coverr footage (relevant landscape UHD
centre-cropped when the vertical pool is thin), gold number pills synced
to the voice, loop-close final line echoing the opening. Title 30–50
chars, exactly 15 hashtags, no music (licence risk). The validator
enforces hook/loop/anchors/hashtags in code.

### Video structure (summary — full rules in VIDEO_BUILD_STRUCTURE.md)
~6-minute long: number-led hook 0:00–0:10, stakes, 3-beat history on a
map, mechanism in 3 proof steps, twist, verdict, echo line. Title =
contradiction + named entity + concrete number (40–60 chars). ≥3 map
scenes, ≥2 chart scenes, 1 document-highlight scene; **90% Coverr ultra-HD
footage**, ~10% own graphics as tight inserts; visual change every 3–6s;
everything on screen matches the voice at that exact moment.

---

## 8. Folder structure

```
.
├── README.md                  project overview + quick start
├── requirements.txt           Python packages (requests, numpy, Pillow, matplotlib)
├── .env.example               key placeholders — copy to .env, never commit .env
├── .gitignore                 excludes .env, caches, media, logs
├── LICENSE
├── assets/geo/                Natural Earth countries geojson (bundled)
├── helpers/
│   ├── coverr.py              Coverr search/download (largest-rendition UHD)
│   └── commandcode.py         CommandCode chat/models-check (one model, hard-coded)
├── automation/
│   ├── run.py                 ONE-COMMAND renderer: long + Shorts + thumbnail + QC
│   ├── brain.py               brain CLI (trending/research/script/spec/shorts/…)
│   ├── CHANNEL_BRIEF.md       model system context — edit for your channel
│   ├── used-clips.json        used/rejected stock-clip registry (no reuse)
│   ├── examples/spec-example.json   complete worked spec — copy and adapt
│   ├── assets/fonts/          Anton / Barlow Condensed / Inter (download, §3.5)
│   ├── cache/                 content-hash cache (safe to prune; rebuilds)
│   └── pipeline/
│       ├── brain.py           DeepSeek-only model calls + prompts
│       ├── websearch.py       Parallel free keyless MCP client
│       ├── spec.py            spec validation (fails loudly, up front)
│       ├── tts.py             narration via your TTS CLI
│       ├── coverr.py          footage search/ranking/download/QC
│       ├── graphics.py        maps, charts, document card
│       ├── thumbnails.py      Cinematic Editorial 2027 thumbnails + A/B candidates
│       ├── assemble.py        segment render, pills, grade, mux
│       ├── audio.py           separate audio render, loudnorm, envelope gate
│       ├── shorts_v2.py       standalone trending Shorts renderer
│       ├── shorts.py          legacy range-cut Shorts (old specs only)
│       ├── qc.py              probe/loudness/envelope/90-10 split/contact sheet
│       └── util.py            shared helpers
└── docs/
    ├── SETUP_GUIDE.md         this file
    ├── HOW_TO_USE.md          step-by-step production guide
    ├── THUMBNAIL_STYLE_GUIDE.md   thumbnail Master Directive
    ├── VIDEO_BUILD_STRUCTURE.md   video format + compliance rules
    ├── CHANNEL_BRIEF.template.md  brief template with placeholders
    ├── TOOLS.md               tools/software reference
    └── SKILL.md               agent skill summary
```

**Spec format:** one JSON file describes the whole video — `title`,
`thumbnail` (0–4 words, composition type, hero prompt/image, palette),
`output` resolution, `description` (answer lines, numbered sources,
exactly 15 hashtags), `beats[]` (narration, ordered `scenes[]`, sync
`pills[]`), `shorts[]` (standalone concepts). Scene types: `coverr`
(keywords/fallbacks or pinned `clip_id`), `map`, `chart`, `document`,
`still`. Scenes and pills anchor to phrases that appear verbatim in the
narration — that is how sync is enforced. Worked example:
`automation/examples/spec-example.json`.

**Outputs** (in your chosen `out/` folder): `video-long-final.mp4`,
`video-short-main.mp4`, `video-short-2.mp4`, `thumbnail-3840.jpg`,
`thumbnail-1280.jpg` (+ candidates), `description.txt`, `report.json`,
`summary.txt`, `qc/` frames and contact sheets.

---

## 9. Costs (typical, per video)

- Parallel search: **free** (keyless tier, rate-limited, cached).
- CommandCode: ~100k DeepSeek V4.1 Flash tokens against your plan.
- Coverr: included in Pro plan; no per-clip fee.
- Optional image generator: per-image pricing if you use one.
- Compute: your own machine; ~10–20 min per cold render.

---

## 10. Updating the software

```bash
git pull
pip install -r requirements.txt   # if requirements changed
python3 -m compileall automation helpers
```
Re-run the §6.6 verification after every update. Keep your `.env`,
`CHANNEL_BRIEF.md` edits and `used-clips.json` — they are your local state.

---

## 11. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `COVERR_API_KEY ... is not set` / `COMMANDCODE_API_KEY ... is not set` | Export the variable in the same shell (§6.5), or `set -a; source .env; set +a`. |
| CommandCode `403 upgrade_required` | Plan has no Provider API access. Upgrade to GOAT or above; do not retry unchanged. |
| Parallel HTTP 429 | Free-tier rate limit. Wait a few minutes (results are cached) or supply your own research file to `brain.py script`. Never "fix" it by adding a key — keyed calls bill. |
| Coverr download-stats ping fails ("provider response was not valid JSON") | Known Coverr API quirk. Downloads are verified complete by file size / ffprobe / frame count instead; the failure is recorded in the report. Not a blocker. |
| Premium clip has a watermark | Signed premium URL expired (~24h) and served the watermarked file. Delete the cached clip and re-run; the pipeline always fetches fresh URLs. Never publish a watermarked clip. |
| Clips are only 1080p, not UHD | Something downloaded `urls.mp4` instead of the largest `default_variant.renditions[]` "original". Use `helpers/coverr.py` logic (§5.1). Some clips genuinely max out at HD — the QC report lists real resolution per clip. |
| Off-topic stock clips | Keyword search matches tokens, not intent. Use broad 2–3-word keywords + 1–2 fallbacks, reject bad ids in `automation/used-clips.json`, or pin known-good `clip_id`s in the spec. The contact-sheet loop (§7 step 7) is part of the workflow, not an error. |
| Coverr split under 90% (QC warning) | Graphics scenes too long. Make map/chart/document scenes tight inserts: start the following footage scene at the graphic's `until` anchor. |
| Loudnorm / envelope gate fails | High-crest narration: the audio stage automatically steps the loudnorm target down (−16 → −16.5 → −17 → −17.5 LUFS) until the envelope passes. If it still fails, the run stops rather than shipping a glitch — check the raw narration file for TTS artefacts and re-render that beat. |
| Voice glitch in finished video | Audio must be rendered separately and muxed with `-c:a copy`; never route audio through the big video filter graph. The envelope gate exists to catch exactly this — divergence = do not ship. |
| "No space left on device" during render | Intermediates landed in a small `/tmp` tmpfs, or disk is full. Work inside the project folder on real disk (§2); prune `automation/cache/` if needed (it rebuilds). |
| Font missing / thumbnail text falls back | Download the three fonts into `automation/assets/fonts/` (§3.5) with exact filenames; install Noto Sans or set `FONT_BOLD` etc. |
| Model output truncated | Reasoning tokens eat the budget; the brain requests large caps and fails loudly if truncated. Re-run; if persistent, shorten the research file. |
| Render very slow | Default 1920×1080 output from UHD source is the sweet spot. 3840×2160 output is a spec option but much slower/larger. Re-runs are mostly cache hits. |
| Spec validation errors | Read the list — every problem is named (hashtag count, thumbnail words, anchors not in narration, Short hook/loop, …). Fix the spec; validation is protecting the render. |
| TTS errors / wrong duration | Check `TTS_BIN`/`TTS_VOICE` and the CLI interface (§3.10). For the reference voice use speed 85, never 82/83. |

---

## 12. Rules that must never break

1. **One AI model only:** `deepseek/deepseek-v4.1-flash` via CommandCode.
   Hard-coded; never add another model or a model setting.
2. **Parallel stays keyless:** never send a key/OAuth to Parallel; keyed
   calls bill. Free tier or your own research file — those are the options.
3. **Licensed material only:** own/generated or properly licensed
   commercial-use content. Zero copyright issues. Never sponsored partner
   content on Coverr (Shutterstock/iStock/PremiumBeat). Never copyrighted
   music/footage without a licence.
4. **AI disclosure = Yes** on every upload (long and Shorts).
5. **Honest packaging:** titles/thumbnails promise only what the video
   delivers. No fake views/engagement, no invented facts/numbers, no
   price predictions or financial advice, future events framed
   conditionally, figures date-stamped.
6. **Human gates are mandatory:** fact-check before render, vision-check
   the contact sheet before upload, verify the live public page after
   publish. A run report is never proof of publish.
7. **Ask before any login:** never attempt a sign-in anywhere without the
   owner's explicit go-ahead. Never ask for passwords/API keys in chat —
   secure store / environment variables only. If a sign-in shows a
   verification number, share the number with the owner to confirm on
   their phone; never bypass verification.
8. **Full sync + 90% rule:** visuals, voice, headlines, highlights,
   thumbnail promise and description match at every moment; ≥90% Coverr
   ultra-HD footage, ~10% own graphics.
9. **Exactly 15 hashtags** in every description, top 3 first.
10. **Backup before delete:** verify the Drive backup by exact byte size
    before deleting any local copy; never delete the archive.

---

## 13. References (official documentation)

- Python downloads: <https://www.python.org/downloads/>
- FFmpeg downloads: <https://ffmpeg.org/download.html> ·
  docs: <https://ffmpeg.org/documentation.html>
- Git: <https://git-scm.com/downloads>
- WSL2 (Windows): <https://learn.microsoft.com/windows/wsl/install>
- Coverr: <https://coverr.co> · licence: <https://coverr.co/license>
- CommandCode: <https://commandcode.ai> ·
  Provider API docs: <https://commandcode.ai/docs/provider>
- Parallel MCP (free keyless search):
  <https://docs.parallel.ai/integrations/mcp/quickstart> ·
  install: <https://docs.parallel.ai/integrations/mcp/installation>
- Google Fonts: Anton <https://fonts.google.com/specimen/Anton> ·
  Barlow Condensed <https://fonts.google.com/specimen/Barlow+Condensed> ·
  Inter <https://fonts.google.com/specimen/Inter> ·
  Noto <https://fonts.google.com/noto> (all OFL-licensed)
- Natural Earth (public-domain map data): <https://www.naturalearthdata.com>
- fal.ai (optional thumbnail hero stills): <https://fal.ai>
- faster-whisper (optional word alignment):
  <https://github.com/SYSTRAN/faster-whisper>
- YouTube Studio: <https://studio.youtube.com> ·
  YouTube Help (AI-content disclosure, thumbnail Test & Compare,
  upload specs): <https://support.google.com/youtube>
- Google Drive: <https://drive.google.com>
- GitHub: <https://github.com>

In-repo guides: [HOW_TO_USE.md](HOW_TO_USE.md) ·
[THUMBNAIL_STYLE_GUIDE.md](THUMBNAIL_STYLE_GUIDE.md) ·
[VIDEO_BUILD_STRUCTURE.md](VIDEO_BUILD_STRUCTURE.md) ·
[CHANNEL_BRIEF.template.md](CHANNEL_BRIEF.template.md) ·
[TOOLS.md](TOOLS.md) · [SKILL.md](SKILL.md)

---

*If you are an AI agent reading this on a new system: install in §6 order,
verify with §6.6, edit the channel brief, then produce one video through
§7 with both human gates. Report only what you have verified — if
something is uncertain, say so plainly.*
