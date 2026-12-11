#!/usr/bin/env python3
"""Render the profile plates: hero and archive index, dark/light, wide/narrow.

Text is drawn from IBM Plex Mono outlines (scripts/fonts, SIL OFL 1.1), so the SVGs
need no web fonts and render the same in every browser. Release tags and upstream PR
counts come from the GitHub API. The "indexed" date moves only when that data
changes, so a rerun with nothing new rewrites nothing.

usage: python scripts/build.py [--offline]
  --offline  reuse assets/index.state.json instead of calling the API
"""

from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
STATE = ASSETS / "index.state.json"
CONFIG = ROOT / "scripts" / "index.json"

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


# ---------------------------------------------------------------- hero

SPEC = [
    ("OPERATOR", "emil"),
    ("FOCUS", "native · local-first"),
    ("WORKING IN", "rust · kotlin · python"),
    ("CONTACT", "t.me/hiraethsry"),
]
HERO_DESC = ("emmzde: personal software archive. software / systems / internals. "
             "Operator emil; focus native, local-first; working in Rust, Kotlin, Python; "
             "contact t.me/hiraethsry.")


def hero_wide(theme: str, state: dict) -> str:
    W, H, M = 960, 392, 40
    p = Plate(W, H, theme, "emmzde", HERO_DESC)
    p.dots(M, 80, W - 2 * M, 216)
    p.crop_marks()
    p.text(M, 48, "EMMZDE / PERSONAL SOFTWARE ARCHIVE", 11, "sub", track=2.2)
    p.text(W - M, 48, f"REV {state['rev']} · ENTRIES 001—{len(state['entries']):03d}",
           11, "mute", track=2.2, anchor="end")
    p.hline(M, W - M, 62)
    p.ruler(M, W - M, 63)
    size, base = 148, 232
    x, w = p.text(M - 7, base, "emmzde", size, "ink", face="m")
    xh = 0.516 * size
    p.rect(x + w + 14, base - xh, 42, xh, "accent")
    p.text(M, 280, "software / systems / internals", 19, "sub")
    p.hline(M, W - M, 306)
    col = (W - 2 * M) / 4
    for i, (label, value) in enumerate(SPEC):
        cx = M + i * col
        p.text(cx, 334, label, 10.5, "mute", track=1.8)
        p.text(cx, 358, value, 14, "ink")
    return p.svg()


def hero_narrow(theme: str, state: dict) -> str:
    W, H, M = 520, 384, 32
    p = Plate(W, H, theme, "emmzde", HERO_DESC)
    p.dots(M, 74, W - 2 * M, 150)
    p.crop_marks(inset=16)
    p.text(M, 44, "EMMZDE / SOFTWARE ARCHIVE", 10.5, "sub", track=1.6)
    p.text(W - M, 44, f"REV {state['rev']}", 10.5, "mute", track=1.6, anchor="end")
    p.hline(M, W - M, 58)
    p.ruler(M, W - M, 59)
    size, base = 108, 186
    x, w = p.text(M - 5, base, "emmzde", size, "ink", face="m")
    xh = 0.516 * size
    p.rect(x + w + 10, base - xh, 30, xh, "accent")
    p.text(M, 228, "software / systems / internals", 17, "sub")
    p.hline(M, W - M, 252)
    half = (W - 2 * M) / 2
    for i, (label, value) in enumerate(SPEC):
        cx = M + (i % 2) * half
        top = 280 + (i // 2) * 56
        p.text(cx, top, label, 10.5, "mute", track=1.6)
        p.text(cx, top + 22, value, 14.5, "ink")
    return p.svg()


# ---------------------------------------------------------------- index

INDEX_DESC = "Archive index: {items}."


def release_label(e: dict) -> tuple[str, str]:
    if "merged" in e:
        tail = f" · {e['open']} open" if e.get("open") else ""
        return f"{e['merged']} merged", tail
    if not e.get("tag"):
        return "unreleased", ""
    return e["tag"], f"  {e['date']}"


def describe(state: dict) -> str:
    items = []
    for e in state["entries"] + state["upstream"]:
        a, b = release_label(e)
        items.append(f"{e['no']} {e['name']}, {e['kind']}, {e['stack']}, {a}{b}")
    return INDEX_DESC.format(items="; ".join(items))


def index_wide(theme: str, state: dict) -> str:
    W, M, ROW = 960, 40, 42
    ent, up = state["entries"], state["upstream"]
    H = 116 + ROW * (len(ent) + len(up)) + 44 + 62
    p = Plate(W, H, theme, "emmzde archive index", describe(state))
    p.crop_marks()
    p.text(M, 48, "INDEX / SELECTED WORK", 11, "sub", track=2.2)
    p.text(W - M, 48, f"{len(ent)} ENTRIES · {len(up)} UPSTREAM", 11, "mute", track=2.2, anchor="end")
    p.hline(M, W - M, 62)
    p.ruler(M, W - M, 63)

    name_w = max(width(e["name"], 16) for e in ent + up)
    c1 = M + 54
    c2 = c1 + name_w + 24
    c3 = c2 + max(width(e["kind"], 13) for e in ent + up) + 24
    stack_end = c3 + max(width(e["stack"], 13) for e in ent + up)
    rel_start = W - M - max(width("".join(release_label(e)), 13) for e in ent + up)
    if stack_end + 16 > rel_start:
        raise SystemExit(f"index columns overlap: stack ends {stack_end:.0f}, release starts {rel_start:.0f}")

    y = 100
    for label, x in (("NO.", M), ("ENTRY", c1), ("KIND", c2), ("STACK", c3)):
        p.text(x, y, label, 10, "mute", track=1.6)
    p.text(W - M, y, "RELEASE", 10, "mute", track=1.6, anchor="end")
    p.hline(M, W - M, 112)

    def row(top, e, accent):
        b = top + 27
        p.text(M, b, e["no"], 13, "accent" if accent else "mute")
        p.text(c1, b, e["name"], 16, "ink", face="m")
        p.text(c2, b, e["kind"], 13, "sub")
        p.text(c3, b, e["stack"], 13, "sub")
        a, tail = release_label(e)
        x, _ = p.text(W - M, b, tail, 13, "mute", anchor="end") if tail else (W - M, 0)
        p.text(x, b, a, 13, "ink", anchor="end")
        p.hline(M, W - M, top + ROW, "rule")

    top = 112
    for e in ent:
        row(top, e, True)
        top += ROW
    p.text(M, top + 30, "UPSTREAM / MERGED PULL REQUESTS", 10, "mute", track=1.6)
    top += 44
    p.hline(M, W - M, top)
    for e in up:
        row(top, e, False)
        top += ROW
    p.text(M, H - 30, f"indexed {state['indexed']}", 10.5, "mute", track=.6)
    p.text(W - M, H - 30, "rebuilt weekly from github release data", 10.5, "mute", track=.6, anchor="end")
    return p.svg()


def index_narrow(theme: str, state: dict) -> str:
    W, M, ROW = 520, 32, 60
    ent, up = state["entries"], state["upstream"]
    H = 82 + ROW * (len(ent) + len(up)) + 46 + 60
    p = Plate(W, H, theme, "emmzde archive index", describe(state))
    p.crop_marks(inset=16)
    p.text(M, 44, "INDEX / SELECTED WORK", 10.5, "sub", track=1.6)
    p.text(W - M, 44, f"{len(ent)} + {len(up)}", 10.5, "mute", track=1.6, anchor="end")
    p.hline(M, W - M, 58)
    p.ruler(M, W - M, 59)
    c1 = M + 46

    def row(top, e, accent):
        p.text(M, top + 27, e["no"], 12.5, "accent" if accent else "mute")
        p.text(c1, top + 27, e["name"], 16, "ink", face="m")
        a, tail = release_label(e)
        p.text(W - M, top + 27, a, 13, "ink", anchor="end")
        p.text(c1, top + 48, f"{e['kind']} · {e['stack']}", 12.5, "sub")
        if tail.strip():
            p.text(W - M, top + 48, tail.strip(" ·"), 12.5, "mute", anchor="end")
        p.hline(M, W - M, top + ROW)

    top = 76
    for e in ent:
        row(top, e, True)
        top += ROW
    p.text(M, top + 30, "UPSTREAM / MERGED PRS", 10, "mute", track=1.6)
    top += 46
    p.hline(M, W - M, top)
    for e in up:
        row(top, e, False)
        top += ROW
    p.text(M, H - 28, f"indexed {state['indexed']}", 10.5, "mute", track=.5)
    p.text(W - M, H - 28, "weekly rebuild", 10.5, "mute", track=.5, anchor="end")
    return p.svg()


# ---------------------------------------------------------------- data

def api(path: str, auth: bool = True) -> dict | None:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "profile-index-builder",
    }
    if auth and (token := os.environ.get("GITHUB_TOKEN")):
        headers["Authorization"] = f"Bearer {token}"
    last: Exception | None = None
    for attempt in range(4):
        try:
            req = urllib.request.Request("https://api.github.com" + path, headers=headers)
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            last = e
        except urllib.error.URLError as e:
            last = e
        time.sleep(3 * 2 ** attempt)
    raise SystemExit(f"github api {path}: {last}")


def collect(cfg: dict) -> dict:
    owner = cfg["owner"]
    entries = []
    for e in cfg["entries"]:
        rel = api(f"/repos/{owner}/{e['repo']}/releases/latest")
        entries.append({
            **e,
            "tag": rel["tag_name"] if rel else None,
            "date": rel["published_at"][:7] if rel else None,
        })
    # Upstream data is public. The workflow token gets 422 from search and 404 from
    # some orgs' endpoints, so these calls go out anonymously (60 req/h is plenty)
    # and a missing repository is an error, not zero pull requests.
    upstream = []
    for e in cfg["upstream"]:
        merged = opened = 0
        for page in range(1, 51):
            pulls = api(f"/repos/{e['repo']}/pulls?state=all&per_page=100&page={page}", auth=False)
            if pulls is None:
                raise SystemExit(f"{e['repo']}: pull request list not found")
            for pr in pulls:
                if (pr.get("user") or {}).get("login", "").lower() != owner.lower():
                    continue
                merged += pr.get("merged_at") is not None
                opened += pr.get("state") == "open"
            if len(pulls) < 100:
                break
        else:
            raise SystemExit(f"{e['repo']}: more than 5000 pull requests, raise the page limit")
        upstream.append({**e, "name": e["repo"], "merged": merged, "open": opened})
    return {"entries": entries, "upstream": upstream}


def main() -> None:
    old = json.loads(STATE.read_text("utf-8")) if STATE.exists() else None
    if "--offline" in sys.argv:
        if not old:
            raise SystemExit("--offline needs assets/index.state.json")
        data = {"entries": old["entries"], "upstream": old["upstream"]}
    else:
        data = collect(json.loads(CONFIG.read_text("utf-8")))
        if old:
            before = {u["repo"]: u["merged"] for u in old["upstream"]}
            for u in data["upstream"]:
                if u["merged"] < before.get(u["repo"], 0):
                    raise SystemExit(f"{u['repo']}: merged count fell from {before[u['repo']]} "
                                     f"to {u['merged']}, refusing to publish it")
    same = old and {"entries": old["entries"], "upstream": old["upstream"]} == data
    indexed = old["indexed"] if same else dt.datetime.now(dt.timezone.utc).date().isoformat()
    state = {"indexed": indexed, "rev": indexed[:7].replace("-", "."), **data}

    ASSETS.mkdir(exist_ok=True)
    outputs = {
        "hero-{t}-wide.svg": hero_wide,
        "hero-{t}-narrow.svg": hero_narrow,
        "index-{t}-wide.svg": index_wide,
        "index-{t}-narrow.svg": index_narrow,
    }
    for pattern, render in outputs.items():
        for theme in THEMES:
            out = ASSETS / pattern.format(t=theme)
            out.write_text(render(theme, state), "utf-8", newline="\n")
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", "utf-8", newline="\n")
    print(f"indexed {indexed} ({'unchanged' if same else 'updated'})")


if __name__ == "__main__":
    main()
