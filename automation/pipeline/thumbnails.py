"""Cinematic Editorial 2027 thumbnails (owner Master Directive V2.0,
2026-12-07). Guide: docs/THUMBNAIL_STYLE_GUIDE.md

One dominant subject, professional photomontage hero (AI image-generator still or
Coverr frame or intelligence map), cinematic grade to the signature palette
(obsidian/teal shadows, ivory/antique-gold highlights), typography rendered
separately in Anton condensed, ivory + antique gold, subtle shadow only —
NO heavy black outline, no arrows/circles/emojis. 0-4 words. Exports
3840x2160 master + 1280x720 upload copy, bottom-right kept clear.

Spec thumbnail: {lines:[{text,color: ivory|gold|crimson}], composition:
symbolic_hero|power_portrait|intelligence_map|evidence|photomontage,
hero_image: path, hero_prompt: str (generate via your image tool, save file,
passes hero_image), palette: {...overrides}, map: {...} for intelligence_map}
Optional spec thumbnail_candidates: [thumb, thumb, thumb] -> a/b/c exports.
"""
import json
import math
import os

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

PALETTE = {'obsidian': '#101820', 'teal': '#164B54', 'ivory': '#EDE5D5',
           'gold': '#B89A58', 'gold_bright': '#D9B96A', 'crimson': '#B8292F'}
_FONT_DIR = os.path.join(os.path.dirname(__file__), '..', 'assets', 'fonts')
FONTS = {'anton': os.path.join(_FONT_DIR, 'Anton-Regular.ttf'),
         'barlow': os.path.join(_FONT_DIR, 'BarlowCondensed-ExtraBold.ttf'),
         'inter': os.path.join(_FONT_DIR, 'Inter-Black.ttf')}
GEO = os.environ.get('NE_GEOJSON') or os.path.join(
    os.path.dirname(__file__), '..', '..', 'assets', 'geo',
    'ne_110m_countries.geojson')
MASTER = (3840, 2160)
UPLOAD = (1280, 720)


def _rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def cover(im, size, focus=(0.5, 0.5)):
    w, h = size
    scale = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * scale), round(im.height * scale)),
                   Image.LANCZOS)
    x = int((im.width - w) * focus[0]); y = int((im.height - h) * focus[1])
    return im.crop((x, y, x + w, y + h))


def grade(im, palette=None, left_darken=0.55, vignette=0.35):
    """Cinematic grade: teal/obsidian shadows, warm ivory-gold highlights,
    gentle vignette, left-side falloff for typography negative space."""
    p = {**PALETTE, **(palette or {})}
    im = ImageEnhance.Color(im).enhance(0.92)          # no oversaturation
    im = ImageEnhance.Contrast(im).enhance(1.08)
    # split-tone: shadows -> teal, highlights -> warm ivory
    lut_r, lut_g, lut_b = [], [], []
    sh, hi = _rgb(p['teal']), (255, 244, 224)
    for i in range(256):
        t = i / 255
        for lut, s, hcol in ((lut_r, sh[0], hi[0]), (lut_g, sh[1], hi[1]),
                             (lut_b, sh[2], hi[2])):
            lift = (s / 255) * 0.16 * (1 - t) ** 2
            warm = (hcol / 255 - 1) * 0.10 * t ** 2
            lut.append(max(0, min(255, round(255 * (t + lift + warm)))))
    im = im.point(lut_r + lut_g + lut_b)
    w, h = im.size
    # left gradient (typography zone) + vignette, at quarter res then upscale
    qw, qh = w // 4, h // 4
    mask = Image.new('L', (qw, qh), 0)
    px = mask.load()
    for yy in range(qh):
        for xx in range(qw):
            fx, fy = xx / qw, yy / qh
            left = max(0.0, 1 - fx / 0.62) ** 1.6 * left_darken
            dx, dy = fx - 0.58, fy - 0.46
            vig = min(1.0, (dx * dx + dy * dy) * 2.6) * vignette
            px[xx, yy] = int(255 * min(0.82, left + vig))
    mask = mask.resize((w, h), Image.BILINEAR).filter(
        ImageFilter.GaussianBlur(w // 160))
    dark = Image.new('RGB', (w, h), _rgb(p['obsidian']))
    return Image.composite(dark, im, mask)


def draw_type(im, lines, palette=None, anchor='left'):
    """Anton condensed, ivory/gold, subtle soft shadow, no outline.
    Text block left, vertically centred slightly above middle; bottom-right
    stays clear. lines: [{text, color}] 0-4 words total."""
    if not lines:
        return im
    p = {**PALETTE, **(palette or {})}
    w, h = im.size
    font_path = FONTS['anton'] if os.path.exists(FONTS['anton']) else None
    # fit: longest line <= 52% width, cap height ~19% of frame per line
    size = int(h * 0.26)
    while size > 40:
        font = ImageFont.truetype(font_path, size) if font_path else \
            ImageFont.load_default()
        widths = [ImageDraw.Draw(im).textlength(l['text'].upper(), font=font)
                  for l in lines]
        if max(widths) <= w * 0.54 and size * 1.04 * len(lines) <= h * 0.62:
            break
        size = int(size * 0.94)
    font = ImageFont.truetype(font_path, size)
    lh = int(size * 1.04)
    total = lh * len(lines)
    x = int(w * 0.045)
    y = int(h * 0.50 - total / 2)
    shadow = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    for i, l in enumerate(lines):
        sd.text((x + size * 0.018, y + i * lh + size * 0.022),
                l['text'].upper(), font=font, fill=(5, 10, 14, 165))
    shadow = shadow.filter(ImageFilter.GaussianBlur(max(2, size // 42)))
    im = Image.alpha_composite(im.convert('RGBA'), shadow).convert('RGB')
    d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        col = _rgb(p.get(l.get('color', 'ivory'), p['ivory']))
        d.text((x, y + i * lh), l['text'].upper(), font=font, fill=col)
    return im


def render_map_hero(map_spec, size=MASTER, palette=None):
    """Geopolitical intelligence map: obsidian sea, teal land, gold subject,
    crimson antagonist, fine ivory borders. map_spec: {xlim, ylim,
    highlight:[names], antagonist:[names], route:[[lon,lat],[lon,lat]]}"""
    p = {**PALETTE, **(palette or {})}
    w, h = size
    xlim = map_spec.get('xlim', (-14, 48)); ylim = map_spec.get('ylim', (34, 66))
    im = Image.new('RGB', size, _rgb(p['obsidian']))
    # subtle radial teal glow centre-right (depth, not artificial glow)
    glow = Image.new('L', (w // 4, h // 4), 0)
    gp = glow.load()
    for yy in range(h // 4):
        for xx in range(w // 4):
            dx, dy = xx / (w // 4) - 0.66, yy / (h // 4) - 0.45
            gp[xx, yy] = int(90 * max(0.0, 1 - (dx * dx + dy * dy) * 3.2))
    glow = glow.resize(size, Image.BILINEAR).filter(
        ImageFilter.GaussianBlur(w // 90))
    im = Image.composite(Image.new('RGB', size, _rgb(p['teal'])), im, glow)
    d = ImageDraw.Draw(im, 'RGBA')
    # graticule
    for lon in range(int(xlim[0]), int(xlim[1]) + 1, 10):
        x = (lon - xlim[0]) / (xlim[1] - xlim[0]) * w
        d.line([(x, 0), (x, h)], fill=(237, 229, 213, 26), width=2)
    for lat in range(int(ylim[0]), int(ylim[1]) + 1, 10):
        y = h - (lat - ylim[0]) / (ylim[1] - ylim[0]) * h
        d.line([(0, y), (w, y)], fill=(237, 229, 213, 26), width=2)
    with open(GEO) as fh:
        feats = json.load(fh)['features']
    hl = set(map_spec.get('highlight') or [])
    ant = set(map_spec.get('antagonist') or [])

    def proj(lon, lat):
        return ((lon - xlim[0]) / (xlim[1] - xlim[0]) * w,
                h - (lat - ylim[0]) / (ylim[1] - ylim[0]) * h)

    def rings(geom):
        if geom['type'] == 'Polygon':
            yield geom['coordinates'][0]
        elif geom['type'] == 'MultiPolygon':
            for poly in geom['coordinates']:
                yield poly[0]

    for f in feats:
        name = f['properties'].get('NAME')
        if name in hl:
            fill, edge, ew = _rgb(p['gold']), _rgb(p['ivory']), 5
        elif name in ant:
            fill, edge, ew = (74, 32, 36), _rgb(p['crimson']), 3
        else:
            fill, edge, ew = (30, 58, 66), (120, 150, 152), 2
        for ring in rings(f['geometry']):
            pts = [proj(lon, lat) for lon, lat in ring]
            if len(pts) > 2:
                d.polygon(pts, fill=fill + (255,), outline=edge + (200,),
                          width=ew)
    route = map_spec.get('route')
    if route and len(route) == 2:
        (x1, y1), (x2, y2) = proj(*route[0]), proj(*route[1])
        for t in [i / 90 for i in range(91)]:
            x = x1 + (x2 - x1) * t
            y = y1 + (y2 - y1) * t - math.sin(t * math.pi) * h * 0.13
            r = max(3, w // 640)
            d.ellipse([x - r, y - r, x + r, y + r],
                      fill=_rgb(p['gold_bright']) + (235,))
        for (x, y) in ((x1, y1), (x2, y2)):
            r = w // 130
            d.ellipse([x - r, y - r, x + r, y + r],
                      fill=_rgb(p['ivory']) + (255,),
                      outline=_rgb(p['gold']) + (255,), width=6)
    return im


def render_thumbnail_v2(thumb, master_path, upload_path=None):
    """thumb: spec thumbnail dict. Hero from hero_image file, or map spec,
    else obsidian/teal field (parent must supply hero_prompt generation)."""
    palette = thumb.get('palette')
    if thumb.get('map') or thumb.get('composition') == 'intelligence_map':
        im = render_map_hero(thumb.get('map') or {}, MASTER, palette)
        im = grade(im, palette, left_darken=0.42, vignette=0.30)
    elif thumb.get('hero_image') and os.path.exists(thumb['hero_image']):
        hero = Image.open(thumb['hero_image']).convert('RGB')
        im = cover(hero, MASTER, focus=tuple(thumb.get('focus', (0.5, 0.5))))
        # gentle sharpen after upscale (fal stills are 1024x576)
        im = im.filter(ImageFilter.UnsharpMask(radius=3, percent=68,
                                               threshold=2))
        im = grade(im, palette,
                   left_darken=thumb.get('left_darken', 0.55))
    else:
        raise ValueError('thumbnail needs hero_image file or map spec; '
                         'generate hero_prompt still first (fal/Coverr)')
    im = draw_type(im, thumb.get('lines') or [], palette)
    im.save(master_path, quality=92)
    if upload_path:
        im.resize(UPLOAD, Image.LANCZOS).save(upload_path, quality=92)
    return {'master': master_path, 'upload': upload_path,
            'composition': thumb.get('composition'),
            'words': sum(len(l['text'].split())
                         for l in thumb.get('lines') or [])}


def render_candidates(candidates, out_dir):
    """3 A/B candidates -> thumbnail-a/b/c master+1280."""
    out = []
    for i, thumb in enumerate(candidates[:3]):
        tag = 'abc'[i]
        out.append(render_thumbnail_v2(
            thumb, os.path.join(out_dir, f'thumbnail-{tag}-3840.jpg'),
            os.path.join(out_dir, f'thumbnail-{tag}-1280.jpg')))
    return out
