# YouTube Thumbnail Production — Master Directive V2.0

## Cinematic Editorial 2027 (owner directive, 2026-12-07)

Replace the existing thumbnail design system with our new signature style: Cinematic Editorial 2027.

### Objective
Produce world-class, premium, curiosity-driven YouTube thumbnails for a faceless documentary channel covering finance, economics, geopolitics, history, business and global power.

Take design inspiration from fern, MagnatesMedia, James Jani, Johnny Harris and premium investigative documentaries. Never directly copy another creator's thumbnails.

### Mandatory design rules
- Use one dominant visual subject.
- Create a meaningful visual concept specific to each video.
- Use professional photomontage, realistic imagery, cinematic lighting, natural shadows and depth.
- Maintain strong visual hierarchy and excellent mobile readability.
- Use zero to four powerful words by default.
- Use typography such as Anton, Barlow Condensed ExtraBold or Inter Black.
- Use negative space intelligently.
- Make the thumbnail and video title complement each other rather than repeat the same words.
- Use relevant historical figures, verified archival images, maps and objects when appropriate.
- Avoid misleading imagery and unsupported historical claims.

### Signature colors
- Obsidian: #101820
- Deep teal: #164B54
- Ivory: #EDE5D5
- Antique gold: #B89A58
- Crimson accent: #B8292F

Adapt the palette to each story. Do not force every thumbnail into the same colors.

### Supported composition types
1. Symbolic cinematic hero.
2. Historical power portrait.
3. Geopolitical intelligence map.
4. Investigative evidence.
5. Conceptual editorial photomontage.

### Strictly avoid
- Cheap clickbait templates.
- Excessive black text outlines.
- Random stock photographs.
- Repetitive orange and red backgrounds.
- Unnecessary circles, arrows and emojis.
- Fake shocked faces.
- Oversaturated colors.
- Artificial-looking glow effects.
- Generic SECRET, HIDDEN and SHOCKING headlines unless genuinely appropriate.

### Automated production workflow
1. Analyze the video script, title and target audience.
2. Research relevant visual references and current successful thumbnails in our niche.
3. Identify the strongest emotional or intellectual curiosity hook.
4. Develop three genuinely different thumbnail concepts.
5. Source appropriate licensed or public-domain imagery.
6. Compose and color-grade the visuals professionally.
7. Render typography separately for perfect accuracy.
8. Preview each thumbnail at desktop and small mobile sizes.
9. Evaluate all three candidates for readability, curiosity, relevance, originality, visual quality and factual accuracy.
10. Reject weak candidates and regenerate them.
11. Export the three strongest versions for YouTube A/B testing.

### Export specifications
- Resolution: 3840 × 2160.
- Aspect ratio: 16:9.
- Format: High-quality JPG or PNG.
- Color space: sRGB.
- Keep the bottom-right corner free of important information.
- Also export a 1280 × 720 upload copy.

### System integration
- This file is the permanent thumbnail design guide (THUMBNAIL_STYLE_GUIDE.md).
- Integrated into the YouTube automation pipeline (`automation/pipeline/thumbnails.py`); applies to every future thumbnail.
- Keep a visual reference image as your quality benchmark. Do not simply reuse its objects, layout or colors for unrelated videos.
- Use existing tools wherever possible without adding paid subscriptions unnecessarily.
- The final result must look professionally art-directed, not automatically template-generated.

### Implementation notes (automation)
- Spec: `thumbnail: {lines: [{text, color}], composition, hero_prompt | hero_image, palette}`; 0–4 words total. Optional `thumbnail_candidates: [ {...}, {...}, {...} ]` for 3 A/B versions (thumbnail-a/b/c).
- Hero image: AI image-generator cinematic still (no text in image, no fake logos, no likeness of living people; historical figures only from verified archival/public-domain sources) or a licensed stock frame (e.g. Coverr Pro). Typography always rendered separately by the pipeline (Anton / Barlow Condensed ExtraBold / Inter Black, ivory + antique gold, subtle shadow only, no heavy black outline).
- Grade: obsidian/deep-teal shadows, ivory/antique-gold highlights, gentle vignette and depth; adapt per story.
