#!/usr/bin/env python3
"""Build the whole profile: README.md plus the hero and index plates.

Nothing here needs editing on a release. Every public, non-fork repository of the
owner that has at least one release becomes an archive entry; entries get an
accession number in creation order and keep it. Merged pull requests to other
people's public repositories show up as upstream. Hand-written copy (intro, pitches
for the featured projects, labels) lives in scripts/profile.json.

SVG text is drawn from IBM Plex Mono outlines (scripts/fonts, SIL OFL 1.1), so the
plates need no web fonts. The "indexed" date moves only when the data changes, so a
rerun with nothing new rewrites nothing.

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
CONFIG = ROOT / "scripts" / "profile.json"
README = ROOT / "README.md"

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
    p.text(W - M, H - 30, "rebuilt daily from github data", 10.5, "mute", track=.6, anchor="end")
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
    p.text(W - M, H - 28, "daily rebuild", 10.5, "mute", track=.5, anchor="end")
    return p.svg()


# ---------------------------------------------------------------- data

API = "https://api.github.com"


def api(path: str) -> dict | list | None:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "profile-index-builder",
    }
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    last: Exception | None = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(API + path, headers=headers)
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


def english(description: str | None) -> str:
    """Repo descriptions are often 'english · русский'; keep the English half."""
    text = (description or "").replace(" / ", " · ")
    for part in text.split(" · "):
        part = part.strip().rstrip(".")
        if part and not any("Ѐ" <= ch <= "ӿ" for ch in part):
            return part
    return ""


def public_repo(full_name: str) -> dict | None:
    """Repository metadata, or None if it is gone or private: only public work reaches the profile."""
    info = api(f"/repos/{full_name}")
    return info if info and not info.get("private") else None


def owned_repos(owner: str) -> list[dict]:
    # /users/:user/repos lists public repositories only; collect() filters "private" again anyway
    repos, page = [], 1
    while True:
        batch = api(f"/users/{owner}/repos?type=owner&per_page=100&page={page}")
        if batch is None:
            raise SystemExit(f"user {owner} not found")
        repos += batch
        if len(batch) < 100:
            return repos
        page += 1


def upstream_counts(owner: str) -> dict[str, dict]:
    # a personal token also finds pull requests in private repositories,
    # so every repository is checked with public_repo() before it counts
    counts: dict[str, dict] = {}
    for key, state in (("merged", "is:merged"), ("open", "is:open")):
        q = f"is:pr author:{owner} {state} -user:{owner}".replace(" ", "+").replace(":", "%3A")
        found = api(f"/search/issues?q={q}&per_page=100")
        if found is None or found.get("incomplete_results"):
            raise SystemExit("pull request search came back incomplete, try again later")
        for item in found["items"]:
            repo = item["repository_url"].removeprefix(f"{API}/repos/")
            counts.setdefault(repo, {"merged": 0, "open": 0})[key] += 1
    return {repo: c for repo, c in counts.items() if public_repo(repo)}


def collect(cfg: dict, old: dict | None) -> dict:
    owner = cfg["owner"]
    skip = {owner, *cfg.get("exclude", [])}
    numbers = dict((old or {}).get("numbers", {}))

    entries = []
    repos = [r for r in owned_repos(owner)
             if not (r["fork"] or r["archived"] or r["private"] or r["name"] in skip)]
    for r in sorted(repos, key=lambda r: r["created_at"]):
        rel = api(f"/repos/{owner}/{r['name']}/releases/latest")
        if not rel:
            continue  # unreleased work stays out of the archive until it ships
        if r["name"] not in numbers:
            numbers[r["name"]] = f"{1 + max([int(n) for k, n in numbers.items() if '/' not in k] or [0]):03d}"
        meta = cfg.get("labels", {}).get(r["name"], {})
        entries.append({
            "no": numbers[r["name"]],
            "repo": r["name"],
            "name": meta.get("name", r["name"]),
            "kind": meta.get("kind", "project"),
            "stack": meta.get("stack", (r.get("language") or "—").lower()),
            "about": english(r.get("description")),
            "tag": rel["tag_name"],
            "date": rel["published_at"][:7],
        })

    counts = upstream_counts(owner)
    if old:
        for u in old.get("upstream", []):
            now = counts.get(u["repo"], {}).get("merged", 0)
            if now < u["merged"] and public_repo(u["repo"]):
                raise SystemExit(f"{u['repo']}: merged pull requests fell from {u['merged']} to {now}, "
                                 "refusing to publish that")
    upstream = []
    for repo in sorted(counts, key=lambda k: (-counts[k]["merged"], k)):
        if not counts[repo]["merged"]:
            continue
        if repo not in numbers:
            numbers[repo] = f"u{1 + sum('/' in k for k in numbers):02d}"
        meta = cfg.get("labels", {}).get(repo)
        if meta is None:
            info = public_repo(repo) or {}
            meta = {"kind": "contribution", "stack": (info.get("language") or "—").lower()}
        upstream.append({"no": numbers[repo], "repo": repo, "name": repo,
                         "kind": meta["kind"], "stack": meta["stack"], **counts[repo]})
    return {"numbers": numbers, "entries": entries, "upstream": upstream}


# ---------------------------------------------------------------- readme

MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def when(date: str) -> str:
    year, month = date.split("-")
    return f"{MONTHS[int(month) - 1]} {year}"


def picture(name: str, alt: str) -> str:
    return (
        "<picture>\n"
        f'  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="assets/{name}-dark-narrow.svg">\n'
        f'  <source media="(max-width: 600px)" srcset="assets/{name}-light-narrow.svg">\n'
        f'  <source media="(prefers-color-scheme: dark)" srcset="assets/{name}-dark-wide.svg">\n'
        f'  <source media="(prefers-color-scheme: light)" srcset="assets/{name}-light-wide.svg">\n'
        f'  <img alt="{alt}" src="assets/{name}-dark-narrow.svg">\n'
        "</picture>"
    )


def readme(cfg: dict, state: dict) -> str:
    owner = cfg["owner"]
    gh = f"https://github.com/{owner}"
    by_repo = {e["repo"]: e for e in state["entries"]}
    featured = [f["repo"] for f in cfg["featured"]]
    index_alt = "Archive index: " + "; ".join(
        f"{e['no']} {e['name']}" for e in state["entries"] + state["upstream"])

    out = [
        "<!-- generated by scripts/build.py from scripts/profile.json and GitHub data; edit those, not this file -->",
        "<p>", picture("hero", "emmzde — personal software archive. software / systems / internals"), "</p>",
        "",
        cfg["intro"],
        "",
        '<samp><a href="#selected">selected</a> · <a href="#also">also</a> · '
        f'<a href="{gh}">github</a> · <a href="{cfg["telegram"]}">telegram</a></samp>',
        "",
        picture("index", index_alt),
        "",
        "## selected",
    ]
    for f in cfg["featured"]:
        e = by_repo.get(f["repo"])
        url = f"{gh}/{f['repo']}"
        title = f"{e['no']} · [{e['name']}]({url})" if e else f"[{f['repo']}]({url})"
        out += ["", f"### {title}", "", f["pitch"], "", f'<img src="{f["image"]}" alt="{f["alt"]}">', ""]
        if e:
            out.append(f"<samp>{e['stack']} — {e['tag']}, {when(e['date'])} — "
                       f'<a href="{url}/releases/latest">download</a></samp>')
        else:
            out.append(f'<samp><a href="{url}">source</a></samp>')

    rest = [e for e in state["entries"] if e["repo"] not in featured]
    if rest or state["upstream"]:
        out += ["", "## also", ""]
        for e in rest:
            about = f" — {e['about']}" if e["about"] else ""
            out.append(f"- **[{e['name']}]({gh}/{e['repo']})**{about} <samp>{e['tag']}</samp>")
        for u in state["upstream"]:
            prs = f"https://github.com/{u['repo']}/pulls?q=is%3Apr+author%3A{owner}+is%3Amerged"
            n = u["merged"]
            out.append(f"- **[{u['repo']}](https://github.com/{u['repo']})** — "
                       f"[{n} merged pull request{'s' if n != 1 else ''}]({prs}) upstream")

    width_ = max(len(label) for label, _ in cfg["toolbox"])
    lines = [f"<samp>{(label + ' ' * (width_ - len(label))).replace(' ', '&nbsp;')}&nbsp;</samp> {tools}"
             for label, tools in cfg["toolbox"]]
    out += ["", "## toolbox", "", "<br>\n".join(lines), "",
            "<br>", "",
            f'<sub>This page rebuilds itself daily from GitHub data '
            f'(<a href="{gh}/{owner}/blob/main/scripts/build.py">scripts/build.py</a>). '
            "Type: IBM Plex Mono.</sub>", ""]
    return "\n".join(out)


# ---------------------------------------------------------------- main

def main() -> None:
    cfg = json.loads(CONFIG.read_text("utf-8"))
    old = json.loads(STATE.read_text("utf-8")) if STATE.exists() else None
    if "--offline" in sys.argv:
        if not old:
            raise SystemExit("--offline needs assets/index.state.json")
        data = {k: old[k] for k in ("numbers", "entries", "upstream")}
    else:
        data = collect(cfg, old)
    same = bool(old) and {k: old.get(k) for k in data} == data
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
            (ASSETS / pattern.format(t=theme)).write_text(render(theme, state), "utf-8", newline="\n")
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", "utf-8", newline="\n")
    README.write_text(readme(cfg, state), "utf-8", newline="\n")
    print(f"indexed {indexed} ({'unchanged' if same else 'updated'}), "
          f"{len(state['entries'])} entries, {len(state['upstream'])} upstream")


if __name__ == "__main__":
    main()
