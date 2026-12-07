# Video Build Structure — <YOUR CHANNEL NAME>

Owner's rule (2026-12-06): every video from Day 36 onward follows this structure.
Based on the competitor pattern study of 12 similar documentary channels and
35 videos over 2M views: `research/competitor-pattern-2026-12-06.md`.
Updated 2026-12-06 (owner): 90% Coverr Pro ultra HD footage/photos rule and
full sync rule added below — applies to every build from Day 42 onward.

## Structure for one ~6-minute long video (850–900 words)

- 0:00–0:10 — Number-led hook claim. The single most surprising number first.
  No intro, no logo, no "welcome".
- 0:10–0:35 — Stakes and promise. Why it matters, what the video will prove.
- 0:35–1:30 — How we got here. Three beats maximum, carried by a map.
- 1:30–3:30 — Mechanism. How it works or broke, in three proof steps.
- 3:30–4:45 — Twist or escalation. The part the title did not reveal.
- 4:45–5:35 — Verdict. Answer the title's question directly.
- 5:35–6:00 — Echo line plus end screen to the next video.

Story arc inside that frame: hope/peak, first crack, mechanism, spiral/twist,
human consequence, verdict. End each act on an open loop so viewers continue.
Compress by cutting subplots, never by speeding up the narration.

## Title and thumbnail

- Title: contradiction or collapse framing, one named entity, one concrete
  number. 40–60 characters. No channel-name suffix.
- Thumbnail — **Cinematic Editorial 2027** (full directive:
  [THUMBNAIL_STYLE_GUIDE.md](THUMBNAIL_STYLE_GUIDE.md)): one dominant
  subject, meaningful concept per video, professional photomontage,
  cinematic lighting, natural shadows/depth, 0–4 powerful words in
  Anton/Barlow Condensed ExtraBold/Inter Black, intelligent negative
  space, complements the title (never repeats it), no misleading
  imagery. Palette obsidian #101820 / deep teal #164B54 / ivory
  #EDE5D5 / antique gold #B89A58 / crimson #B8292F, adapted per story.
  Compositions: symbolic hero, historical power portrait, intelligence
  map, investigative evidence, editorial photomontage. Avoid cheap
  clickbait templates, heavy black outlines, random stock, repetitive
  orange/red, circles/arrows/emojis, fake shocked faces, oversaturation,
  artificial glow, generic SECRET/HIDDEN/SHOCKING. Three concepts per
  video, licensed/public-domain imagery, typography rendered separately,
  desktop+mobile preview, export 3 strongest at 3840×2160 (+1280×720
  upload copy) for A/B testing, bottom-right clear.

## Visuals — 90% Coverr Pro ultra HD rule (owner, 2026-12-06)

- **90% of every video's visuals must be Coverr Pro ultra HD footage and
  photos** (owner's paid plan, commercial licence). Always download the
  highest resolution available (UHD/4K first, then HD). Real footage and
  photos carry the hook, stakes, place, consequence, twist and verdict.
- The remaining ~10% is our own signature graphics only: maps (at least 3
  map scenes, highlighted country or route, world-to-region zoom), charts
  (at least 2, one at a time, carrying the mechanism) and one
  document-highlight scene where the narration reads a line. Keep graphic
  scenes tight so the 90/10 balance holds by screen time.
- AI clips or generated stills only where Coverr genuinely cannot show it,
  and they count against the 10%, never the 90%.
- Motion on hook, mechanism, twist and payoff scenes. Visual change every
  3–6 seconds. One consistent colour grade across the whole video.
- Licensed or own/generated material only. Never copyrighted footage, music
  or images. Never sponsored partner content from Coverr (Shutterstock,
  iStock, PremiumBeat). Check every clip/photo for watermark, logos,
  readable fake text and identifiable people before assembly. Premium
  clips must be the non-watermarked download (fresh URLs only).

## Sync rule (owner, 2026-12-06, strengthened same day)

- **Everything on screen must match the voice at that exact moment:**
  footage, photos, animations, stickers, logos, headlines, overlay pills,
  map/chart highlights, thumbnail promise and description. When the voice
  says a place, the screen shows that place; when it says a number, date
  or name, that number/date/name appears on screen on the word, in one
  accent colour, with everything else dimmed.
- No generic filler footage that contradicts or ignores the narration.
  If a scene's footage does not match what is being said, replace the
  footage or re-time the scene — never ship a mismatch silently.
- Check scene by scene at assembly that what is shown, animated and
  highlighted matches what the narration says at that moment, and
  spot-check sync at spoken numbers, places and dates before reporting
  the video done.

## Description and pinned comment

- First two lines answer the title's question in keyword-rich plain language.
- Then chapters, numbered sources, credits.
- Exactly 15 hashtags at the very end, top 3 first. Tags field maxed to
  500 characters, measured in Studio.
- Sources comment posted and pinned on the long. Shorts carry the
  related-video link to the long.

## Shorts (2 per day, standalone originals — v2, 2026-12-07)

- ORIGINAL standalone edits (own narration, vertical Coverr Pro footage,
  burned-in karaoke captions), never plain crops of the long — original
  content boosted since Oct 2026, re-uploads cut.
- 30–45 seconds (QC warns outside 28–48s); hook in the first 1.5s:
  big on-screen hook text + spoken number/contradiction/question;
  payoff delayed to the final seconds; one idea per Short.
- Karaoke captions word-by-word (gold highlight, navy pill), safe
  zones (nothing in top 15% / bottom 20% UI areas); most watch muted.
- Hard cut / visual change every 2–4s, 9:16 full bleed, gold number
  pills synced to spoken anchors; loop-close final line echoes the
  opening (last cut reuses first clip) for seamless replay.
- Own title 30–50 characters, 15 hashtags, AI disclosure Yes,
  related-video link to the long set on upload; mention the full video
  once near the end. No copyrighted/trending music.
- Built autonomously: `brain.py shorts` (DeepSeek V4.1 Flash only)
  writes concepts, `pipeline/shorts_v2.py` renders + QC; parent
  vision-checks contact sheet before upload.

## Compliance gates (unchanged, hard rules)

- Honest AI disclosure on every upload. Original content only.
- No fake views or engagement tricks. Compliance beats cadence.
- Rotate topic clusters; repeating one format without fresh stakes decays.
