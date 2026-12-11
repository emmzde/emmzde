#!/usr/bin/env python3
"""Render README.md from TEMPLATE.md with numbers pulled from the GitHub API.

{{ stats }}     one sentence: releases, projects, pull requests merged elsewhere
{{ projects }}  every public, non-fork repository with a release, newest release first,
                described by its About text, plus repositories that merged my PRs

Only public repositories ever reach the output, even with a personal token that can
see private ones. Standard library only.

usage: GITHUB_TOKEN=... python scripts/build.py
"""

from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OWNER = "emmzde"
API = "https://api.github.com"
MONTHS = ("January February March April May June July August "
          "September October November December").split()


def api(path: str):
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "profile-readme-builder",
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


def public_repo(full_name: str) -> dict | None:
    info = api(f"/repos/{full_name}")
    return info if info and not info.get("private") else None


def english(description: str | None) -> str:
    """About texts are often 'english · русский'; keep the English half."""
    for part in (description or "").replace(" / ", " · ").split(" · "):
        part = part.strip().rstrip(".")
        if part and not any("Ѐ" <= ch <= "ӿ" for ch in part):
            return part
    return ""


def plural(n: int, word: str) -> str:
    return f"**{n}** {word}{'' if n == 1 else 's'}"


def projects() -> list[dict]:
    out, page = [], 1
    while True:
        batch = api(f"/users/{OWNER}/repos?type=owner&per_page=100&page={page}") or []
        for r in batch:
            if r["fork"] or r["archived"] or r["private"] or r["name"] == OWNER:
                continue
            releases = api(f"/repos/{OWNER}/{r['name']}/releases?per_page=100") or []
            releases = [x for x in releases if not x["draft"]]
            if releases:
                latest = max(releases, key=lambda x: x["published_at"])
                out.append({"name": r["name"], "about": english(r["description"]),
                            "tag": latest["tag_name"], "at": latest["published_at"],
                            "releases": len(releases)})
        if len(batch) < 100:
            break
        page += 1
    return sorted(out, key=lambda p: p["at"], reverse=True)


def upstream() -> dict[str, int]:
    q = f"is:pr author:{OWNER} is:merged -user:{OWNER}".replace(" ", "+").replace(":", "%3A")
    found = api(f"/search/issues?q={q}&per_page=100")
    if not found or found.get("incomplete_results"):
        raise SystemExit("pull request search came back incomplete, try again later")
    counts: dict[str, int] = {}
    for item in found["items"]:
        repo = item["repository_url"].removeprefix(f"{API}/repos/")
        counts[repo] = counts.get(repo, 0) + 1
    # a personal token also sees private repositories; those never go public
    return {repo: n for repo, n in counts.items() if public_repo(repo)}


def main() -> None:
    user = api(f"/users/{OWNER}")
    joined = dt.date.fromisoformat(user["created_at"][:10])
    work, merged = projects(), upstream()

    sentence = (f"I joined GitHub in {MONTHS[joined.month - 1]} {joined.year}. Since then I've shipped "
                f"{plural(sum(p['releases'] for p in work), 'release')} across "
                f"{plural(len(work), 'project')}")
    total = sum(merged.values())
    if total:
        others = "another project" if len(merged) == 1 else f"{len(merged)} other projects"
        sentence += f" and had {plural(total, 'pull request')} merged into {others}"
    sentence += "."

    lines = []
    for p in work:
        about = f" · {p['about']}" if p["about"] else ""
        lines.append(f"- [{p['name']}](https://github.com/{OWNER}/{p['name']}){about} "
                     f"<samp>{p['tag']}</samp>")
    for repo, n in sorted(merged.items(), key=lambda kv: (-kv[1], kv[0])):
        prs = f"https://github.com/{repo}/pulls?q=is%3Apr+author%3A{OWNER}+is%3Amerged"
        lines.append(f"- [{repo}](https://github.com/{repo}) · "
                     f"[{n} merged pull request{'' if n == 1 else 's'}]({prs})")

    template = (ROOT / "TEMPLATE.md").read_text("utf-8")
    readme = template.replace("{{ stats }}", sentence).replace("{{ projects }}", "\n".join(lines))
    (ROOT / "README.md").write_text(readme, "utf-8", newline="\n")
    print(sentence)


if __name__ == "__main__":
    main()
