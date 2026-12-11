#!/usr/bin/env python3
"""Draw the small terminal tile that sits left of the profile intro, dark and light.

Text is IBM Plex Mono drawn as outlines (scripts/fonts, SIL OFL 1.1), so the SVG needs
no web fonts. Static: rerun by hand only when the tile changes.

usage: python scripts/tile.py   (needs fonttools)
"""

from __future__ import annotations

import pathlib

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"

THEMES = {
    "dark": {
        "bg": "#0b0b0a", "ink": "#ece8df", "sub": "#a29e96", "mute": "#6f6c66",
        "rule": "#2b2a28", "dot": "#232220", "accent": "#e3a042",
    },
    "light": {
        "bg": "#f4f1ea", "ink": "#161615", "sub": "#4d4a45", "mute": "#857f76",
        "rule": "#d3cec3", "dot": "#dcd7cc", "accent": "#b2611a",
    },
}

ADVANCE = 0.6  # IBM Plex Mono: 600 units per 1000 em, every glyph


def num(v: float, places: int = 2) -> str:
    return f"{v:.{places}f}".rstrip("0").rstrip(".") if v != int(v) else str(int(v))


class Face:
    def __init__(self, key: str, path: pathlib.Path):
        font = TTFont(path)
        self.key = key
        self.upm = font["head"].unitsPerEm
        self.cmap = font.getBestCmap()
        self.glyphs = font.getGlyphSet()
        self.paths: dict[str, str] = {}

    def path(self, ch: str) -> tuple[str, str]:
        if ch not in self.paths:
            name = self.cmap.get(ord(ch))
            if name is None:
                raise SystemExit(f"glyph {ch!r} missing from {self.key}")
            pen = SVGPathPen(self.glyphs, ntos=num)
            self.glyphs[name].draw(pen)
            self.paths[ch] = pen.getCommands()
        return f"{self.key}{ord(ch):x}", self.paths[ch]


FACES = {
    "r": Face("r", ROOT / "scripts/fonts/IBMPlexMono-Regular.ttf"),
    "m": Face("m", ROOT / "scripts/fonts/IBMPlexMono-Medium.ttf"),
}


def width(s: str, size: float, track: float = 0) -> float:
    return len(s) * (ADVANCE * size + track) - (track if s else 0)


class Plate:
    def __init__(self, w: int, h: int, theme: str, title: str, desc: str):
        self.w, self.h, self.c = w, h, THEMES[theme]
        self.title, self.desc = title, desc
        self.defs: dict[str, str] = {}
        self.body: list[str] = []

    def text(self, x, y, s, size, color, face="r", track=0.0, anchor="start"):
        f = FACES[face]
        w = width(s, size, track)
        if anchor == "end":
            x -= w
        elif anchor == "middle":
            x -= w / 2
        scale = size / f.upm
        step = (ADVANCE * size + track) / scale
        uses = []
        for i, ch in enumerate(s):
            if ch == " ":
                continue
            gid, d = f.path(ch)
            self.defs[gid] = d
            uses.append(f'<use href="#{gid}" x="{num(i * step)}"/>')
        self.body.append(
            f'<g fill="{self.c[color]}" transform="translate({num(x)} {num(y)}) '
            f'scale({num(scale, 6)} {num(-scale, 6)})">{"".join(uses)}</g>'
        )
        return x, w

    def hline(self, x1, x2, y, color="rule"):
        self.body.append(f'<path d="M{num(x1)} {num(y + .5)}H{num(x2)}" stroke="{self.c[color]}"/>')

    def rect(self, x, y, w, h, color):
        self.body.append(f'<rect x="{num(x)}" y="{num(y)}" width="{num(w)}" height="{num(h)}" fill="{self.c[color]}"/>')

    def crop_marks(self, inset=20, gap=4, length=9):
        # print-style marks: short strokes on the trim lines, pointing away from each corner
        d = []
        for cx, sx in ((inset, -1), (self.w - inset, 1)):
            for cy, sy in ((inset, -1), (self.h - inset, 1)):
                d.append(f"M{num(cx + sx * gap)} {num(cy + .5)}h{num(sx * length)}")
                d.append(f"M{num(cx + .5)} {num(cy + sy * gap)}v{num(sy * length)}")
        self.body.append(f'<path d="{"".join(d)}" stroke="{self.c["mute"]}"/>')

    def ruler(self, x1, x2, y, step=8, major=5):
        d, i, x = [], 0, x1
        while x <= x2 + .01:
            d.append(f"M{num(x + .5)} {y}v{7 if i % major == 0 else 3}")
            i, x = i + 1, x + step
        self.body.append(f'<path d="{"".join(d)}" stroke="{self.c["mute"]}" stroke-opacity=".55"/>')

    def dots(self, x, y, w, h, step=16):
        self.body.insert(0, f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="url(#dots)"/>')

    def svg(self) -> str:
        defs = "".join(f'<path id="{k}" d="{v}"/>' for k, v in sorted(self.defs.items()))
        pattern = (f'<pattern id="dots" width="16" height="16" patternUnits="userSpaceOnUse">'
                   f'<rect width="1" height="1" fill="{self.c["dot"]}"/></pattern>')
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}" role="img" aria-labelledby="t d">'
            f'<title id="t">{self.title}</title><desc id="d">{self.desc}</desc>'
            f"<defs>{pattern}{defs}</defs>"
            f'<rect width="{self.w}" height="{self.h}" fill="{self.c["bg"]}"/>'
            f'<g fill="none" stroke-width="1">{"".join(self.body)}</g></svg>\n'
        )



# one blinking cursor, nothing else moves; reduced-motion users get a steady block
BLINK = ("<style>@keyframes b{50%{opacity:0}}.c{animation:b 1.1s steps(1,end) infinite}"
         "@media (prefers-reduced-motion:reduce){.c{animation:none}}</style>")


def tile(theme: str) -> str:
    S, M = 176, 18
    p = Plate(S, S, theme, "emmzde", "terminal: whoami, emil")
    p.dots(M, 46, S - 2 * M, S - 46 - M)
    p.crop_marks(inset=10, gap=3, length=6)
    p.text(M, 32, "EMMZDE/TTY0", 9, "sub", track=1.6)
    p.hline(M, S - M, 40)
    p.ruler(M, S - M, 41, step=6, major=4)
    p.text(M, 78, "$ whoami", 15, "sub")
    p.text(M, 104, "emil", 15, "ink", face="m")
    p.text(M, 140, "$", 15, "sub")
    xh = 0.516 * 15
    cw = ADVANCE * 15
    p.body.append(f'<rect class="c" x="{num(M + 2 * cw)}" y="{num(140 - 11)}" width="{num(cw)}" '
                  f'height="{num(11 + 3)}" fill="{p.c["accent"]}"/>')
    svg = p.svg()
    return svg.replace("<defs>", BLINK + "<defs>", 1)


if __name__ == "__main__":
    for theme in THEMES:
        (ASSETS / f"tile-{theme}.svg").write_text(tile(theme), "utf-8", newline="\n")
    print("tile-dark.svg, tile-light.svg")
