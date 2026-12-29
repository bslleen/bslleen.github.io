#!/usr/bin/env python3
"""Draw the SVG figures in static/img/gen/: one visual identity for site, README and research docs.

Text is converted to paths (shaped with HarfBuzz), so figures look the same everywhere,
including in GitHub READMEs where web fonts do not load.

    pip install -r requirements-assets.txt
    python scripts/make_assets.py [--boundaries DZA-ADM1.geojson]

The output is committed; the site build does not need these packages.
"""
import argparse
import io
import json
import math
from pathlib import Path
from xml.sax.saxutils import escape

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "static" / "fonts"
OUT = ROOT / "static" / "img" / "gen"

THEMES = {
    "light": {"ink": "#262220", "muted": "#6a615a", "rule": "#cfc3ad", "accent": "#7b2d3b", "soft": "#ece3d1"},
    "dark": {"ink": "#ede5d6", "muted": "#ada397", "rule": "#4a423a", "accent": "#d2909a", "soft": "#2a2320"},
}


class Font:
    def __init__(self, filename, **axes):
        tt = TTFont(FONTS / filename)
        if axes:
            tt = instantiateVariableFont(tt, axes)
        tt.flavor = None
        buf = io.BytesIO()
        tt.save(buf)
        self.tt = TTFont(io.BytesIO(buf.getvalue()))
        self.upm = self.tt["head"].unitsPerEm
        self.glyphs = self.tt.getGlyphSet()
        self.order = self.tt.getGlyphOrder()
        self.hb = hb.Font(hb.Face(buf.getvalue()))

    def shape(self, text):
        b = hb.Buffer()
        b.add_str(text)
        b.guess_segment_properties()
        hb.shape(self.hb, b)
        return list(zip(b.glyph_infos, b.glyph_positions, strict=True))

    def width(self, text, size):
        return sum(p.x_advance for _, p in self.shape(text)) * size / self.upm

    def path(self, text, x, y, size, fill, anchor="start", colour_of=None):
        """SVG paths for `text`. `colour_of(char_index)` may recolour single letters."""
        x -= {"start": 0, "middle": 0.5, "end": 1}[anchor] * self.width(text, size)
        scale = size / self.upm
        out = []
        for info, pos in self.shape(text):
            pen = SVGPathPen(self.glyphs)
            self.glyphs[self.order[info.codepoint]].draw(pen)
            d = pen.getCommands()
            if d:
                colour = colour_of(info.cluster) if colour_of else fill
                out.append(f'<path fill="{colour}" transform="translate({x + pos.x_offset * scale:.2f} '
                           f'{y - pos.y_offset * scale:.2f}) scale({scale:.5f} {-scale:.5f})" d="{d}"/>')
            x += pos.x_advance * scale
        return "".join(out)


DISPLAY = Font("newsreader-latin-standard-normal.woff2", opsz=72, wght=330)
ITALIC = Font("newsreader-latin-standard-italic.woff2", opsz=24, wght=400)
TEXT = Font("newsreader-latin-standard-normal.woff2", opsz=16, wght=400)
ARABIC = Font("noto-naskh-arabic-arabic-400-normal.woff2")

SENTENCE = "اليوم ما نقدرش نحجز"
_M = SENTENCE.index("ما")
NEGATION_LETTERS = {_M, _M + 1, SENTENCE.index("ش")}


def svg(width, height, body, title, desc):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
            f'role="img" aria-labelledby="t d"><title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc>{body}</svg>\n')


def line(x1, y1, x2, y2, colour, w=1.0, dash=""):
    extra = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{colour}" stroke-width="{w}"{extra}/>'


def curve(d, colour, w=1.0):
    return f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{w}"/>'


def dot(x, y, colour, r=4.5):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{colour}"/>'


def sentence(c, x, y, size, anchor="middle"):
    return ARABIC.path(SENTENCE, x, y, size, c["ink"], anchor,
                       colour_of=lambda i: c["accent"] if i in NEGATION_LETTERS else c["ink"])


def banner(c):
    b = [DISPLAY.path("Lina", 2, 132, 132, c["ink"]), DISPLAY.path("Boussiala", 124, 248, 132, c["ink"]),
         ITALIC.path("What does a model actually read?", 122, 322, 34, c["accent"])]
    b += [line(760, 36, 760, 330, c["rule"]),
          sentence(c, 990, 176, min(62, 370 * 62 / ARABIC.width(SENTENCE, 62))),  # fit the column
          ITALIC.path("“Today I can’t book.”", 990, 232, 24, c["muted"], "middle"),
          ITALIC.path("Delete what is in burgundy.", 990, 292, 22, c["muted"], "middle"),
          ITALIC.path("Does the model notice?", 990, 322, 22, c["muted"], "middle")]
    return svg(1200, 350, "".join(b), "Lina Boussiala. What does a model actually read?",
               "A constructed Darija sentence, 'Today I can't book', with the two parts of its negation in burgundy.")


ROWS = [("as written", "the sentence unchanged"), ("negation removed", "the test"),
        ("other words removed", "the control: same count, similar length")]
ABLATION_DESC = ("Each review is classified three ways: as written, with its negation removed, and with other words removed "
                 "as a control. The study compares how often the negative label is lost. No results are shown.")


def ablation(c):
    b = [TEXT.path("A review with", 0, 184, 27, c["ink"]), TEXT.path("a negation", 0, 218, 27, c["ink"])]
    for (title, sub), y, col in zip(ROWS, (58, 200, 342), (c["muted"], c["accent"], c["muted"]), strict=True):
        w = 2.2 if col == c["accent"] else 1
        b += [curve(f"M185 200 C270 200 260 {y} 345 {y}", col, w), dot(345, y, col),
              TEXT.path(title, 366, y - 2, 29, c["accent"] if w > 1 else c["ink"]),
              ITALIC.path(sub, 366, y + 30, 21, c["muted"]),
              curve(f"M775 {y} C860 {y} 850 200 935 200", col, w)]
    b += [dot(935, 200, c["ink"]), TEXT.path("How often is", 958, 164, 27, c["ink"]),
          TEXT.path("“negative” lost?", 958, 198, 27, c["ink"]), ITALIC.path("test compared", 958, 240, 21, c["muted"]),
          ITALIC.path("with control", 958, 268, 21, c["muted"])]
    return svg(1200, 400, "".join(b), "Ablation design for negation reliance", ABLATION_DESC)


def ablation_narrow(c):
    b = [TEXT.path("A review with a negation", 8, 30, 27, c["ink"]), dot(14, 62, c["ink"])]
    for (title, sub), y, col in zip(ROWS, (122, 212, 302), (c["muted"], c["accent"], c["muted"]), strict=True):
        w = 2.2 if col == c["accent"] else 1
        b += [curve(f"M14 62 L14 {y - 24} Q14 {y} 40 {y}", col, w), dot(44, y, col),
              TEXT.path(title, 64, y + 6, 27, c["accent"] if w > 1 else c["ink"]),
              ITALIC.path(sub, 64, y + 34, 19, c["muted"])]
    b += [line(8, 366, 412, 366, c["rule"]), TEXT.path("How often is “negative” lost?", 8, 402, 27, c["ink"]),
          ITALIC.path("test compared with control", 8, 432, 19, c["muted"])]
    return svg(420, 444, "".join(b), "Ablation design for negation reliance", ABLATION_DESC)


STEPS = [("Google Play", "reviews, figures"), ("Collectors", "scheduled"), ("ETL", "clean and check"),
         ("Labelling", "model, hand-checked"), ("Warehouse", "by a teammate"), ("Dashboard", "Streamlit")]
MINE = {"Collectors", "ETL", "Labelling", "Dashboard"}
PULSE_DESC = ("Google Play data flows through collectors, ETL, LLM-assisted labelling, a warehouse and a dashboard. "
              "Filled points mark the author's own parts.")


def node(c, x, y, mine):
    fill = c["accent"] if mine else "none"
    return f'<circle cx="{x}" cy="{y}" r="7" fill="{fill}" stroke="{c["accent"]}" stroke-width="1.5"/>'


def pulse(c):
    b = []
    for i, (title, sub) in enumerate(STEPS):
        x = 80 + i * 208
        if i:
            b.append(line(x - 199, 40, x - 9, 40, c["rule"], 1.5))
        b += [node(c, x, 40, title in MINE), TEXT.path(title, x, 88, 27, c["ink"], "middle"),
              ITALIC.path(sub, x, 118, 19, c["muted"], "middle")]
    return svg(1200, 130, "".join(b), "DZ Digital Pulse data pipeline", PULSE_DESC)


def pulse_narrow(c):
    b = []
    for i, (title, sub) in enumerate(STEPS):
        y = 24 + i * 72
        if i:
            b.append(line(20, y - 63, 20, y - 9, c["rule"], 1.5))
        b += [node(c, 20, y, title in MINE), TEXT.path(title, 48, y + 7, 27, c["ink"]),
              ITALIC.path(sub, 48, y + 34, 19, c["muted"])]
    return svg(420, 430, "".join(b), "DZ Digital Pulse data pipeline", PULSE_DESC)


def nbr_plane(c, width=760, narrow=False):
    """Exact geometry: NBR = (n - s) / (n + s) = k is the ray s = n (1 - k) / (1 + k)."""
    x0, y0, size = 70, 530, 440
    b = [line(x0, y0, x0 + size + 20, y0, c["ink"]), line(x0, y0, x0, y0 - size - 20, c["ink"]),
         ITALIC.path("near-infrared reflectance", x0 + size, y0 + 40, 21, c["muted"], "end"),
         f'<g transform="rotate(-90 {x0 - 24} {y0 - size})">'
         + ITALIC.path("shortwave-infrared reflectance", x0 - 24, y0 - size, 21, c["muted"], "end") + "</g>"]
    for k in (-0.6, -0.3, 0.0, 0.3, 0.6):
        slope = (1 - k) / (1 + k)
        ex, ey = (size, size * slope) if slope <= 1 else (size / slope, size)
        col, w = (c["accent"], 2) if k == 0 else (c["muted"], 0.9)
        label = f"{k:+.1f}".replace("-", "−").replace("+0.0", "0")
        b.append(line(x0, y0, x0 + ex, y0 - ey, col, w))
        if slope <= 1:
            b.append(TEXT.path(label, x0 + ex + 14, y0 - ey + 7, 21, col))
        else:
            b.append(TEXT.path(label, x0 + ex, y0 - ey - 12, 21, col, "middle"))
    b.append(ITALIC.path("lines of equal NBR", x0 + size / 2, y0 - size - 48, 22, c["ink"], "middle"))
    r = 300
    (ax, ay), (bx, by) = [(x0 + r * math.cos(a), y0 - r * math.sin(a)) for a in (math.radians(33), math.radians(58))]
    b.append(curve(f"M{ax:.1f} {ay:.1f} A{r} {r} 0 0 0 {bx:.1f} {by:.1f}", c["accent"], 1.6))
    tx, ty = math.sin(math.radians(58)), math.cos(math.radians(58))  # unit tangent at the arrow tip
    head = [(bx, by), (bx + 13 * tx + 5 * ty, by + 13 * ty - 5 * tx), (bx + 13 * tx - 5 * ty, by + 13 * ty + 5 * tx)]
    b.append(f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in head)}" fill="{c["accent"]}"/>')
    b.append(ITALIC.path("fire", x0 + 250 * math.cos(math.radians(36.5)), y0 - 250 * math.sin(math.radians(36.5)) + 7, 24, c["accent"], "middle"))
    vb_w = 620 if narrow else width
    return svg(vb_w, 590, "".join(b), "Lines of equal Normalized Burn Ratio",
               "In the plane of near-infrared and shortwave-infrared reflectance, each value of NBR is a straight line "
               "through the origin. An arrow shows the direction fire tends to move a pixel: towards lower NBR.")


def skikda_map(c, geojson):
    """Locator map with a graticule. Not a study result."""
    feats = json.loads(Path(geojson).read_text())["features"]
    lon0, lon1, lat0, lat1 = 2.4, 8.8, 35.4, 37.6
    k = math.cos(math.radians((lat0 + lat1) / 2))
    w = 1200
    s = w / ((lon1 - lon0) * k)
    h = round((lat1 - lat0) * s)

    def proj(lon, lat):
        return (lon - lon0) * k * s, (lat1 - lat) * s

    grid = []
    for lon in range(3, 9):
        x = proj(lon, lat0)[0]
        grid += [line(x, 0, x, h, c["rule"], 0.8, "2 6"), ITALIC.path(f"{lon}° E", x + 6, h - 8, 17, c["muted"])]
    for lat in (36, 37):
        y = proj(lon0, lat)[1]
        grid += [line(0, y, w, y, c["rule"], 0.8, "2 6"), ITALIC.path(f"{lat}° N", 4, y - 8, 17, c["muted"])]
    shapes, target, box = [], "", [1e9, 1e9, -1e9, -1e9]
    for f in feats:
        g = f["geometry"]
        d = ""
        for poly in (g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]):
            for ring in poly:
                pts, last = [], None
                for p in ring:
                    q = proj(*p)
                    if last is None or math.dist(q, last) > 1.0:
                        pts.append(q)
                        last = q
                if len(pts) > 2:
                    d += "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts) + "Z"
                    if f["properties"]["shapeName"] == "Skikda":
                        for x, y in pts:
                            box = [min(box[0], x), min(box[1], y), max(box[2], x), max(box[3], y)]
        if f["properties"]["shapeName"] == "Skikda":
            target = d
        else:
            shapes.append(f'<path d="{d}" fill="none" stroke="{c["muted"]}" stroke-opacity="0.8" stroke-width="1"/>')
    if not target:
        raise SystemExit("Skikda not found in boundary file")
    cx, top = (box[0] + box[2]) / 2, box[1]
    b = grid + shapes + [f'<path d="{target}" fill="{c["accent"]}" fill-opacity="0.9" stroke="{c["accent"]}"/>',
                         line(cx, top + 30, cx - 120, 44, c["ink"]), DISPLAY.path("Skikda", cx - 132, 52, 50, c["ink"], "end"),
                         ITALIC.path("Mediterranean Sea", proj(3.6, 37.3)[0], proj(3.6, 37.3)[1], 26, c["muted"])]
    frame = f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" fill="none" stroke="{c["ink"]}" stroke-width="1"/>'
    credit = ITALIC.path("Boundaries © OpenStreetMap contributors (ODbL), via geoBoundaries", w, h + 26, 16, c["muted"], "end")
    return svg(w, h + 34, f'<clipPath id="c"><rect width="{w}" height="{h}"/></clipPath><g clip-path="url(#c)">{"".join(b)}</g>{frame}{credit}',
               "Location of Skikda province in north-eastern Algeria",
               "Map of north-eastern Algerian provinces with latitude and longitude lines; Skikda is highlighted on the coast.")


def header(c, title, state):
    """Masthead for research READMEs, so documentation shares the site's identity."""
    size = 54
    while DISPLAY.width(title, size) > 1180:
        size -= 2
    b = [line(0, 2, 120, 2, c["accent"], 4), DISPLAY.path(title, -2, 82, size, c["ink"]),
         ITALIC.path(state, 0, 128, 25, c["muted"]), line(0, 158, 1200, 158, c["rule"])]
    return svg(1200, 160, "".join(b), title, state)


HEADERS = {
    "darija": ("Negation reliance in Algerian Darija", "Analysis code for a group course paper in preparation"),
    "baggage": ("Airport baggage claim, simulated", "A discrete-event study for a university module"),
    "skikda": ("Forest recovery after fire in Skikda", "Planned study: a protocol and tested index code, no results yet"),
}


def mark():
    glyph = ARABIC.path("ش", 32, 42, 40, "#f5efe3", "middle")
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" fill="#7b2d3b"/>{glyph}</svg>\n'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--boundaries", help="geoBoundaries DZA ADM1 GeoJSON, to redraw the map")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    (ROOT / "static" / "img" / "favicon.svg").write_text(mark())
    for name, colours in THEMES.items():
        figures = {"banner": banner(colours), "ablation-pipeline": ablation(colours),
                   "ablation-pipeline-narrow": ablation_narrow(colours), "pulse-pipeline": pulse(colours),
                   "pulse-pipeline-narrow": pulse_narrow(colours), "nbr-plane": nbr_plane(colours),
                   "nbr-plane-narrow": nbr_plane(colours, narrow=True)}
        figures |= {f"header-{key}": header(colours, *value) for key, value in HEADERS.items()}
        if args.boundaries:
            figures["skikda-map"] = skikda_map(colours, args.boundaries)
        for stem, content in figures.items():
            (OUT / f"{stem}-{name}.svg").write_text(content)
    print(f"wrote figures to {OUT}")


if __name__ == "__main__":
    main()
