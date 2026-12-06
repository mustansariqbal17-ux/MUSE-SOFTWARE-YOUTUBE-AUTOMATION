"""Signature graphics: navy/gold Natural Earth maps, charts, document
highlight card, thumbnail. Same visual system as Days 36-41.
Rendered at output resolution (scale factor s = width/1920).
"""
import json
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.font_manager as fm
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.collections import PatchCollection
from matplotlib.patches import Polygon as MplPolygon
from PIL import Image, ImageDraw, ImageFont

GEO = os.environ.get('NE_GEOJSON') or os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), 'assets', 'geo',
    'ne_110m_countries.geojson')
NAVY = '#0D1F2D'; LAND = '#24384A'; EDGE = '#46617A'; GOLD = '#E8B33D'
DIM = '#8FA3B0'; WHITE = '#F0F4F7'; TEAL = '#5EB4BE'; RED = '#C65B4E'
COLORS = {'gold': GOLD, 'dim': DIM, 'red': RED, 'teal': TEAL, 'white': WHITE,
          'land': LAND}
FONT_B = os.environ.get('FONT_BOLD', '/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf')
FONT_R = os.environ.get('FONT_REGULAR', '/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf')
FONT_SB = os.environ.get('FONT_SEMIBOLD', '/usr/share/fonts/truetype/noto/NotoSans-SemiBold.ttf')
STROKE = [pe.withStroke(linewidth=4, foreground='#0a1622')]

for _f in (FONT_B, FONT_R, FONT_SB):
    if os.path.exists(_f):
        fm.fontManager.addfont(_f)
plt.rcParams['font.family'] = 'Noto Sans'

with open(GEO) as _fh:
    WORLD = json.load(_fh)['features']
COUNTRY_NAMES = {f['properties'].get('NAME') for f in WORLD}

VIEWS = {  # name: (xlim, ylim, aspect)
    'world': ((-168, 192), (-58, 84), 1.25),
    'europe': ((-14, 48), (34, 66), 1.35),
    'asia': ((55, 150), (-5, 60), 1.3),
    'middle_east': ((14, 74), (4, 60), 1.3),
    'americas': ((-170, -30), (-58, 75), 1.25),
    'africa': ((-20, 55), (-38, 40), 1.3),
    'oceania': ((95, 180), (-50, 15), 1.3),
}


def render_map(map_spec, out_path, width=1920, height=1080):
    """map_spec: {view|xlim+ylim, highlights[], dim[], labels[{lon,lat,
    text,sub,gold,dx,dy,ha}]}. One state per call; states are separate
    scenes/segments in the pipeline."""
    view = map_spec.get('view', 'world')
    if view == 'custom':
        xlim, ylim = map_spec['xlim'], map_spec['ylim']
        aspect = map_spec.get('aspect', 1.3)
    else:
        xlim, ylim, aspect = VIEWS[view]
    highlights = set(map_spec.get('highlights') or [])
    dim = set(map_spec.get('dim') or [])
    unknown = (highlights | dim) - COUNTRY_NAMES
    if unknown:
        raise ValueError(f"map: unknown Natural Earth country names: {sorted(unknown)}")

    s = width / 1920
    fig = plt.figure(figsize=(19.2, 10.8), dpi=int(100 * s))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor(NAVY); fig.patch.set_facecolor(NAVY)
    patches, colors = [], []
    for feat in WORLD:
        name = feat['properties'].get('NAME')
        geom = feat['geometry']
        polys = ([geom['coordinates'][0]] if geom['type'] == 'Polygon'
                 else [p[0] for p in geom['coordinates']])
        for ring in polys:
            patches.append(MplPolygon(ring, closed=True))
            colors.append(GOLD if name in highlights
                          else '#7A6A3A' if name in dim else LAND)
    ax.add_collection(PatchCollection(patches, facecolor=colors,
                                      edgecolor=EDGE, linewidths=0.4))
    for lab in map_spec.get('labels') or []:
        lon, lat = lab['lon'], lab['lat']
        gold = lab.get('gold', True)
        c = GOLD if gold else DIM
        dx, dy, ha = lab.get('dx', 16), lab.get('dy', 6), lab.get('ha', 'left')
        ax.plot([lon], [lat], marker='o', markersize=11, color=c,
                markeredgecolor=NAVY, markeredgewidth=2, zorder=5)
        if lab.get('text'):
            ax.annotate(lab['text'], (lon, lat), xytext=(dx, 16 + dy),
                        textcoords='offset points', ha=ha, fontsize=21,
                        fontweight='bold', color=WHITE, zorder=6,
                        path_effects=STROKE)
        if lab.get('sub'):
            ax.annotate(lab['sub'], (lon, lat), xytext=(dx, -30 + dy),
                        textcoords='offset points', ha=ha, fontsize=17,
                        fontweight='bold', color=c, zorder=6,
                        path_effects=STROKE)
    ax.set_xlim(*xlim); ax.set_ylim(*ylim)
    ax.set_aspect(aspect)
    ax.axis('off')
    fig.savefig(out_path, facecolor=NAVY)
    plt.close(fig)
    return out_path


def _chart_base(title, subtitle, width):
    s = width / 1920
    fig = plt.figure(figsize=(19.2, 10.8), dpi=int(100 * s))
    ax = fig.add_axes([0.09, 0.16, 0.84, 0.64])
    fig.patch.set_facecolor(NAVY); ax.set_facecolor(NAVY)
    fig.text(0.09, 0.92, title, fontsize=34, fontweight='bold', color=WHITE)
    if subtitle:
        fig.text(0.09, 0.865, subtitle, fontsize=20, color=DIM)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(colors=DIM, labelsize=19, length=0)
    return fig, ax


def render_chart(chart, out_path, width=1920, height=1080):
    ctype = chart['type']
    if ctype == 'fork':
        return _render_fork(chart, out_path, width, height)
    fig, ax = _chart_base(chart.get('title', ''), chart.get('subtitle'), width)
    if ctype == 'bar':
        cats, vals = chart['categories'], chart['values']
        colors = [COLORS.get(c, GOLD) for c in
                  (chart.get('colors') or ['gold'] * len(vals))]
        bars = ax.bar(cats, vals, width=0.5, color=colors)
        labels = chart.get('value_labels') or [str(v) for v in vals]
        top = chart.get('ylim', [None, max(vals) * 1.25 if max(vals) else 1])[1]
        for bar, v, lab in zip(bars, vals, labels):
            ax.text(bar.get_x() + bar.get_width() / 2, v + top * 0.03, lab,
                    ha='center', fontsize=28, fontweight='bold',
                    color=WHITE if v else RED)
        ax.set_ylim(chart.get('ylim', [0, top])[0], top)
        if chart.get('yticks'):
            ax.set_yticks(chart['yticks'])
        if chart.get('ytick_labels'):
            ax.set_yticklabels(chart['ytick_labels'])
        ax.tick_params(axis='x', labelsize=21)
        for lbl in ax.get_xticklabels():
            lbl.set_color(WHITE)
    elif ctype == 'line':
        pts = chart['points']
        xs = list(range(len(pts)))
        ys = [p['value'] for p in pts]
        ax.plot(xs, ys, color=GOLD, linewidth=3.5, marker='o',
                markersize=9, markerfacecolor=GOLD, markeredgecolor=NAVY)
        for x, p in zip(xs, pts):
            if p.get('label'):
                ax.annotate(p['label'], (x, p['value']),
                            xytext=(0, 22), textcoords='offset points',
                            ha='center', fontsize=24, fontweight='bold',
                            color=WHITE, path_effects=STROKE)
            if p.get('note'):
                ax.annotate(p['note'], (x, p['value']),
                            xytext=(0, -52), textcoords='offset points',
                            ha='center', fontsize=21, fontweight='bold',
                            color=RED, path_effects=STROKE)
        ax.set_xticks(xs)
        ax.set_xticklabels([p.get('x', '') for p in pts], fontsize=20)
        for lbl in ax.get_xticklabels():
            lbl.set_color(WHITE)
        if chart.get('ylim'):
            ax.set_ylim(*chart['ylim'])
    if chart.get('target_line') is not None:
        ax.axhline(chart['target_line'], color=DIM, linestyle='--', linewidth=1.5)
        if chart.get('target_label'):
            ax.text(0.99, chart['target_line'], chart['target_label'],
                    transform=ax.get_yaxis_transform(), ha='right', va='bottom',
                    fontsize=19, color=DIM)
    ax.grid(axis='y', color=EDGE, linewidth=0.6, alpha=0.5)
    ax.set_axisbelow(True)
    fig.savefig(out_path, facecolor=NAVY)
    plt.close(fig)
    return out_path


def _render_fork(chart, out_path, width, height):
    s = width / 1920
    img = Image.new('RGB', (width, height), (13, 31, 45))
    d = ImageDraw.Draw(img)
    d.text((int(170 * s), int(90 * s)), chart.get('title', ''),
           font=ImageFont.truetype(FONT_B, int(52 * s)), fill=(240, 244, 247))
    if chart.get('subtitle'):
        d.text((int(170 * s), int(165 * s)), chart['subtitle'],
               font=ImageFont.truetype(FONT_R, int(32 * s)), fill=(143, 163, 176))
    rgb = {'gold': (232, 179, 61), 'red': (198, 91, 78), 'teal': (94, 180, 190),
           'dim': (143, 163, 176), 'white': (240, 244, 247)}
    boxes = [(200, chart['left']), (1000, chart['right'])]
    for x0, side in boxes:
        color = rgb.get(side.get('color', 'gold'), rgb['gold'])
        box = [int(x0 * s), int(320 * s), int((x0 + 720) * s), int(840 * s)]
        d.rectangle(box, outline=color, width=max(2, int(4 * s)))
        cx = (box[0] + box[2]) // 2
        for text, font, size, col, y in [
                (side.get('head', ''), FONT_B, 64, color, 370),
                (side.get('body', ''), FONT_B, 44, (240, 244, 247), 480),
                (side.get('sub', ''), FONT_R, 32, (143, 163, 176), 720)]:
            if not text:
                continue
            f = ImageFont.truetype(font, int(size * s))
            for i, line in enumerate(text.split('\n')):
                tw = d.textlength(line, font=f)
                d.text((cx - tw / 2, int((y + i * size * 1.35) * s)), line,
                       font=f, fill=col)
    img.save(out_path)
    return out_path


def render_document(doc, highlight, out_path, width=1920, height=1080):
    """Typeset document card; highlight = list of line indices lit gold."""
    s = width / 1920
    img = Image.new('RGB', (width, height), (13, 31, 45))
    d = ImageDraw.Draw(img)
    card = tuple(int(v * s) for v in (260, 90, 1660, 990))
    d.rounded_rectangle(card, radius=int(18 * s), fill=(238, 240, 242))
    d.rectangle([card[0], card[1], card[2], card[1] + int(14 * s)],
                fill=(232, 179, 61))
    d.text((int(340 * s), int(150 * s)), doc['title'],
           font=ImageFont.truetype(FONT_B, int(40 * s)), fill=(20, 34, 48))
    if doc.get('subtitle'):
        d.text((int(340 * s), int(212 * s)), doc['subtitle'],
               font=ImageFont.truetype(FONT_R, int(32 * s)), fill=(90, 105, 118))
    d.line([int(340 * s), int(282 * s), int(1580 * s), int(282 * s)],
           fill=(180, 190, 198), width=max(1, int(2 * s)))
    y = 330
    for li, line in enumerate(doc['lines']):
        fnt = ImageFont.truetype(FONT_R, int(44 * s))
        if li in (highlight or []):
            tw = d.textlength(line, font=fnt)
            d.rounded_rectangle(
                [int(328 * s), int((y - 6) * s), int(340 * s) + tw + int(14 * s),
                 int((y + 62) * s)], radius=int(8 * s), fill=(245, 214, 130))
        d.text((int(340 * s), int(y * s)), line, font=fnt, fill=(20, 34, 48))
        y += 76
    if doc.get('footer'):
        d.text((int(340 * s), int(920 * s)), doc['footer'],
               font=ImageFont.truetype(FONT_R, int(30 * s)), fill=(90, 105, 118))
    img.save(out_path)
    return out_path


def render_thumbnail(thumb, out_path):
    """1280x720, max 3 words, typeset motif right, text left."""
    img = Image.new('RGB', (1280, 720), (13, 31, 45))
    d = ImageDraw.Draw(img)
    motif = thumb.get('motif', 'document')
    if motif == 'document':
        d.rounded_rectangle([820, 110, 1170, 610], radius=14, fill=(238, 240, 242))
        d.rectangle([820, 110, 1170, 126], fill=(232, 179, 61))
        for i in range(7):
            y = 180 + i * 56
            w = 280 if i % 3 else 200
            d.rounded_rectangle([860, y, 860 + w, y + 20], radius=8,
                                fill=(150, 165, 178))
        d.rounded_rectangle([860, 180, 1140, 200], radius=8, fill=(245, 214, 130))
    elif motif == 'coin':
        d.ellipse([800, 150, 1180, 530], fill=(232, 179, 61))
        d.ellipse([835, 185, 1145, 495], outline=(180, 135, 35), width=6)
        f = ImageFont.truetype(FONT_B, 240)
        sym = thumb.get('symbol', '€')
        tw = d.textlength(sym, font=f)
        d.text((990 - tw / 2, 215), sym, font=f, fill=(13, 31, 45))
    elif motif == 'dots':
        for col in range(8):
            for row in range(6 - col // 2):
                x, y = 760 + col * 58, 520 - row * 58 - col * 22
                d.ellipse([x, y, x + 26, y + 26], fill=(90, 120, 145))
        d.ellipse([1150, 60, 1240, 150], fill=(232, 179, 61))
    elif motif == 'bars':
        for i, h in enumerate([140, 220, 320, 460]):
            x = 800 + i * 105
            d.rectangle([x, 600 - h, x + 72, 600],
                        fill=(232, 179, 61) if i == 3 else (90, 120, 145))
    rgb = {'gold': (232, 179, 61), 'white': (240, 244, 247),
           'red': (198, 91, 78), 'teal': (94, 180, 190)}
    lines = thumb['lines']
    size = 150 if len(lines) == 1 else 118 if len(lines) == 2 else 96
    y = 360 - (len(lines) * size * 1.25) / 2
    for line in lines:
        f = ImageFont.truetype(FONT_B, size)
        # shrink to fit left half
        while d.textlength(line['text'], font=f) > 720 and size > 48:
            size -= 8
            f = ImageFont.truetype(FONT_B, size)
        d.text((52, y), line['text'], font=f,
               fill=rgb.get(line.get('color', 'white'), rgb['white']))
        y += size * 1.25
    img.save(out_path, quality=92)
    return out_path
