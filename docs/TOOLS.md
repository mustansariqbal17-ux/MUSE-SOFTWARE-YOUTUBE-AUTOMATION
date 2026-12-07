# Tools & software used

Everything this system runs on, what each piece does, and what it costs.

## AI model — DeepSeek V4.1 Flash via CommandCode

- Provider: [commandcode.ai](https://commandcode.ai), Provider API
  (`https://api.commandcode.ai/provider/v1/chat/completions`,
  OpenAI-compatible, Bearer key).
- **One model only, hard-coded:** `deepseek/deepseek-v4.1-flash`
  (1M-token context window). No other model is ever called; there is
  no configuration option to change it.
- Plan: GOAT or above (Provider API access is not included in the Go
  plan; Go keys get `403 upgrade_required`).
- Verified capabilities (2026-12-06): vision input (image data URIs),
  function tool-calling (parent-executed), JSON mode. **No native web
  search** — that is what Parallel is for.
- Jobs: trending-topic ranking, research planning + cited compilation,
  script/title/tags/hashtags/thumbnail drafts, production spec
  generation, footage candidate review (metadata + contact-sheet
  vision).
- Cost: plan credits; ~100k tokens per video typical. DeepSeek V4
  peak pricing applies weekday peak hours UTC; off-peak is cheaper.

## Web search — Parallel (free, keyless)

- Provider: [parallel.ai](https://parallel.ai) Search MCP,
  `https://mcp.parallel.ai/mcp`, streamable HTTP JSON-RPC.
- Tools used: `web_search` (objective + 2–3 keyword queries →
  ranked URLs with titles, publish dates, excerpts) and `web_fetch`
  (URLs → excerpts). Both are **free with no account and no API key**
  at lower rate limits.
- Important: sending a key/OAuth switches Parallel to per-call
  billing. This software **never sends a credential** to Parallel.
- Politeness built in: 8s minimum between calls, exponential backoff
  on HTTP 429, query-hash result cache.
- Docs: https://docs.parallel.ai/integrations/mcp/quickstart

## Stock footage — Coverr Pro API

- Provider: [coverr.co](https://coverr.co), REST API at
  `https://api.coverr.co`, key in the `x-api-key` header.
- Plan: Pro (premium clips + commercial licence, no credit required).
- Key technical fact: `urls.mp4` in API responses is only the 1080p
  rendition. The full-quality file (often 3840×2160 UHD) is
  `default_variant.renditions[]` type `original` with a token-signed
  URL. `helpers/coverr.py` always downloads the largest rendition.
- Licence: commercial use in finished videos allowed, editing
  allowed, no credit on Pro. Never use sponsored partner content
  (Shutterstock / iStock / PremiumBeat) shown on Coverr — not covered.
  No standalone resale, no AI-training use, no model/brand releases
  (check clips for logos/faces/text yourself).
- Known quirk: the required download-stats ping currently returns a
  non-JSON error; downloads are verified by ffprobe + frames instead.

## Editing & rendering — FFmpeg

- Segment rendering, Ken Burns holds, gold-pill headline overlays
  (single-input drawtext graph), colour grade, loudnorm audio,
  standalone Shorts rendering (vertical crop/Ken Burns, karaoke captions, hook text), faststart muxing. ffprobe verifies every file.
- Audio rule learned the hard way: narration is rendered separately
  and muxed with `-c:a copy`; audio inside the big video filter graph
  corrupted a track once. Envelope comparison gates every render.

## Graphics — Python (matplotlib, Pillow, numpy)

- Navy/gold maps from **Natural Earth** public-domain data
  (`assets/geo/ne_110m_countries.geojson`, 110m countries, bundled).
- Bar/line/fork charts, document-highlight cards, thumbnails —
  all typeset by the software, one consistent visual system.
- numpy powers the audio envelope QC. `requests` powers the Parallel
  MCP client. Fonts: Noto Sans (configurable paths).

## Narration — local TTS CLI (bring your own)

- Interface: `$TTS_BIN --text-stdin --voice $TTS_VOICE --speed <n>
  --output <file.mp3>`, narration text on stdin.
- Reference setup: voice `avocado_v2:MAI_03` at speed 85 (never
  82/83 — duration glitch). Slow-render guards retry and, if needed,
  re-render + pitch-preserving stretch. Results cached by text hash.
- Any TTS matching the interface works; adapt
  `automation/pipeline/tts.py` if yours differs. Check your TTS
  licence covers commercial YouTube use, and disclose AI narration
  on upload.

## What is deliberately NOT used

- No auto-upload / YouTube API posting (human uploads; account safety).
- No music library (licence risk; channel uses none).
- No AI-generated footage in the 90% (real licensed stock only;
  AI stills, if ever used, count against the 10%).
- No other AI models. One model, by owner rule.
