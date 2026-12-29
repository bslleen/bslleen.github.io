#!/usr/bin/env python3
"""Draw the SVG figures in static/img/gen/.

All text is converted to paths (shaped with HarfBuzz), so the figures look the
same everywhere, including inside GitHub READMEs where web fonts do not load.
Run after changing a figure:  pip install -r requirements-assets.txt
                              python scripts/make_assets.py [--boundaries FILE.geojson]
The generated files are committed; the site build does not need these packages.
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

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "static" / "fonts"
OUT = ROOT / "static" / "img" / "gen"

THEMES = {
    "light": {"ink": "#16161a", "muted": "#55555e", "rule": "#c9c7bf", "accent": "#2f3fbf", "soft": "#e9e8f4"},
    "dark": {"ink": "#ecebe6", "muted": "#a9a9b2", "rule": "#3a3b44", "accent": "#9aa6ff", "soft": "#20223a"},
}


class Font:
    def __init__(self, filename):
        tt = TTFont(FONTS / filename)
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

    def width(self, text, size, tracking=0):
        run = self.shape(text)
        return sum(p.x_advance for _, p in run) * size / self.upm + tracking * max(len(run) - 1, 0)

    def path(self, text, x, y, size, fill, anchor="start", tracking=0, colour_of=None):
        """SVG paths for `text`. `colour_of(char_index)` may recolour single letters."""
        total = self.width(text, size, tracking)
        x -= {"start": 0, "middle": total / 2, "end": total}[anchor]
        scale = size / self.upm
        out, pen_x = [], x
        for info, pos in self.shape(text):
            pen = SVGPathPen(self.glyphs)
            self.glyphs[self.order[info.codepoint]].draw(pen)
            d = pen.getCommands()
            if d:
                colour = colour_of(info.cluster) if colour_of else fill
                gx = pen_x + pos.x_offset * scale
                gy = y - pos.y_offset * scale
                out.append(f'<path fill="{colour}" transform="translate({gx:.2f} {gy:.2f}) scale({scale:.5f} {-scale:.5f})" d="{d}"/>')
            pen_x += pos.x_advance * scale + tracking
        return "".join(out)


SERIF = Font("newsreader-latin-wght-normal.woff2")
ITALIC = Font("newsreader-latin-wght-italic.woff2")
MONO = Font("ibm-plex-mono-latin-400-normal.woff2")
ARABIC = Font("noto-naskh-arabic-arabic-400-normal.woff2")


def svg(width, height, body, title, desc):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'role="img" aria-labelledby="t d"><title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc>{body}</svg>\n'
    )


def line(x1, y1, x2, y2, colour, w=1.5):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{colour}" stroke-width="{w}"/>'


def arrow(x1, y1, x2, y2, colour):
    a = math.atan2(y2 - y1, x2 - x1)
    head = [(x2 - 11 * math.cos(a - s), y2 - 11 * math.sin(a - s)) for s in (0.42, -0.42)]
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in [(x2, y2), *head])
    return line(x1, y1, x2, y2, colour) + f'<polygon points="{pts}" fill="{colour}"/>'


def banner(c):
    neg = "ما نقدرش"
    neg_letters = {0, 1, len(neg) - 1}  # the two halves of the Darija negation: ma ... sh
    b = [line(0, 6, 1200, 6, c["ink"], 2), line(0, 334, 1200, 334, c["rule"], 1)]
    b.append(MONO.path("AI ENGINEERING  /  GUELMA, ALGERIA", 0, 62, 19, c["muted"], tracking=1.5))
    b.append(SERIF.path("Lina Boussiala", -5, 162, 100, c["ink"]))
    b.append(ITALIC.path("Language technology for Algerian Darija,", 0, 232, 34, c["ink"]))
    b.append(ITALIC.path("and the evidence behind it.", 0, 276, 34, c["ink"]))
    b.append(line(790, 40, 790, 300, c["rule"], 1))
    b.append(ARABIC.path(neg, 995, 128, 70, c["ink"], "middle",
                         colour_of=lambda i: c["accent"] if i in neg_letters else c["ink"]))
    b.append(MONO.path("“I can’t”", 995, 168, 17, c["muted"], "middle"))
    b.append(arrow(995, 182, 995, 212, c["accent"]))
    b.append(ARABIC.path("نقدر", 995, 262, 54, c["ink"], "middle"))
    b.append(MONO.path("“I can”", 995, 298, 17, c["muted"], "middle"))
    return svg(1200, 340, "".join(b), "Lina Boussiala. Language technology for Algerian Darija, and the evidence behind it.",
               "A constructed example: deleting the Darija negation ma ... sh turns 'I can't' into 'I can'.")


def box(c, x, y, w, h, title, sub=(), accent=False):
    stroke = c["accent"] if accent else c["rule"]
    fill = c["soft"] if accent else "none"
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="3" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>']
    block = 26 + 22 * len(sub)
    top = y + (h - block) / 2
    out.append(SERIF.path(title, x + w / 2, top + 21, 25, c["ink"], "middle"))
    for i, s in enumerate(sub):
        out.append(MONO.path(s, x + w / 2, top + 48 + 22 * i, 15, c["muted"], "middle"))
    return "".join(out)


def ablation_pipeline(c):
    b = [box(c, 0, 150, 230, 110, "Darija review", ["contains a", "negation marker"])]
    rows = [(20, "Original text", ["unchanged"], False),
            (158, "Negation removed", ["the test"], True),
            (296, "Random words removed", ["the control: same count,", "similar length"], False)]
    for y, title, sub, acc in rows:
        b.append(box(c, 320, y, 300, 94, title, sub, acc))
        b.append(arrow(230, 205, 318, y + 47, c["muted"]))
        b.append(arrow(620, y + 47, 708, 205, c["muted"]))
    b.append(box(c, 710, 150, 190, 110, "Classifier", ["same model,", "three inputs"]))
    b.append(arrow(900, 205, 948, 205, c["muted"]))
    b.append(box(c, 950, 130, 250, 150, "Compare", ["how often the label", "stops being negative:", "test vs control"], True))
    return svg(1200, 410, "".join(b), "Ablation design for negation reliance",
               "Each review is classified three ways: unchanged, with negation removed, and with random words removed "
               "as a control. The study compares how often the negative label changes. No results are shown.")


def pulse_pipeline(c):
    steps = [("Google Play", ["public reviews", "and figures"]), ("Collectors", ["scheduled,", "with backup"]),
             ("ETL", ["clean, check,", "pseudonymise"]), ("Labelling", ["LLM-assisted,", "hand-checked"]),
             ("Warehouse", ["teammate’s", "star schema"]), ("Dashboard", ["Streamlit"])]
    b, w, gap = [], 180, 24
    for i, (title, sub) in enumerate(steps):
        x = i * (w + gap)
        b.append(box(c, x, 1, w, 118, title, sub, title in ("Labelling", "Dashboard")))
        if i:
            b.append(arrow(x - gap, 60, x - 2, 60, c["muted"]))
    return svg(1200, 120, "".join(b), "DZ Digital Pulse data pipeline",
               "Google Play data flows through scheduled collectors, ETL, LLM-assisted labelling, a warehouse and a dashboard.")


def skikda_map(c, geojson):
    """Locator map: northern Algeria's provinces with Skikda highlighted. Not a study result."""
    feats = json.loads(Path(geojson).read_text())["features"]
    lon0, lon1, lat0, lat1 = -2.3, 8.8, 33.8, 37.25
    k = math.cos(math.radians((lat0 + lat1) / 2))
    w = 1200
    s = w / ((lon1 - lon0) * k)
    h = round((lat1 - lat0) * s)

    def proj(p):
        return (p[0] - lon0) * k * s, (lat1 - p[1]) * s

    shapes, target = [], None
    for f in feats:
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        d = ""
        for poly in polys:
            for ring in poly:
                pts, last = [], None
                for p in ring:
                    q = proj(p)
                    if last is None or math.dist(q, last) > 1.2:
                        pts.append(f"{q[0]:.1f} {q[1]:.1f}")
                        last = q
                if len(pts) > 2:
                    d += "M" + "L".join(pts) + "Z"
        if f["properties"]["shapeName"] == "Skikda":
            target = d
            shapes.append(f'<path d="{d}" fill="{c["accent"]}" stroke="{c["accent"]}"/>')
        else:
            shapes.append(f'<path d="{d}" fill="none" stroke="{c["rule"]}" stroke-width="1.2"/>')
    if target is None:
        raise SystemExit("Skikda not found in boundary file")
    sx, sy = proj((6.9, 36.85))
    b = shapes + [line(sx, sy, sx - 90, 22, c["ink"], 1),
                  SERIF.path("Skikda", sx - 98, 30, 34, c["ink"], "end"),
                  MONO.path("Boundaries © OpenStreetMap contributors (ODbL), via geoBoundaries", w - 8, h - 8, 15, c["muted"], "end")]
    return svg(w, h, f'<clipPath id="c"><rect width="{w}" height="{h}"/></clipPath><g clip-path="url(#c)">{"".join(b)}</g>',
               "Location of Skikda province in northern Algeria",
               "Map of northern Algerian provinces with Skikda highlighted, on the Mediterranean coast in the east.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--boundaries", help="geoBoundaries DZA ADM1 GeoJSON, to redraw the map")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, colours in THEMES.items():
        figures = {"banner": banner(colours), "ablation-pipeline": ablation_pipeline(colours),
                   "pulse-pipeline": pulse_pipeline(colours)}
        if args.boundaries:
            figures["skikda-map"] = skikda_map(colours, args.boundaries)
        for stem, content in figures.items():
            (OUT / f"{stem}-{name}.svg").write_text(content)
            print(f"wrote {stem}-{name}.svg ({len(content) // 1024} kB)")


if __name__ == "__main__":
    main()
