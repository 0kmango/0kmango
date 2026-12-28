#!/usr/bin/env python3
"""Generate a self-hosted "Top Languages" SVG card from GitHub's API.

Replaces the public github-readme-stats.vercel.app card, which is currently
paused (HTTP 503 DEPLOYMENT_PAUSED). Output: assets/top-langs.svg
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from collections import Counter
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "0kmango")
DISPLAY_NAME = os.environ.get("DISPLAY_NAME", "0kMango")
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
API = "https://api.github.com"
OUT = os.environ.get("OUT_FILE", "assets/top-langs.svg")

MAX_LANGS = 4
EXCLUDED_LANGS: set[str] = set()
EXCLUDED_REPOS: set[str] = set()

# Death Note palette (matches the rest of the profile)
BG = "#0d0d10"
BORDER = "#3d1016"
TITLE = "#d7263d"
TEXT = "#b8b8c2"
MUTED = "#6f6f7a"
BAR_BG = "#1a1a1f"
BAR_COLORS = [
    "#d7263d",
    "#b31b30",
    "#8b0000",
    "#7a0d14",
    "#6e0d14",
    "#5c1018",
    "#4b1a2a",
    "#3b1b2e",
]


def gh_get(url: str):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USER}-profile-card",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fetch_languages() -> Counter[str]:
    totals: Counter[str] = Counter()
    page = 1
    while True:
        repos = gh_get(
            f"{API}/users/{USER}/repos?per_page=100&type=owner&page={page}"
        )
        if not repos:
            break
        for repo in repos:
            name = repo["name"]
            if repo.get("fork") or name in EXCLUDED_REPOS:
                continue
            langs = gh_get(repo["languages_url"])
            for lang, size in langs.items():
                if lang in EXCLUDED_LANGS:
                    continue
                totals[lang] += int(size)
        if len(repos) < 100:
            break
        page += 1
    return totals


def fmt_int(n: int) -> str:
    return f"{n:,}"


def render(totals: Counter[str]) -> str:
    total = sum(totals.values())
    langs = totals.most_common(MAX_LANGS)
    width = 495
    pad = 25
    header = 64
    row_h = 38
    footer = 22
    height = header + max(len(langs), 1) * row_h + footer
    bar_w = width - pad * 2

    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{escape(DISPLAY_NAME)} Top Languages">'
    )
    parts.append(
        "  <style>\n"
        "    .title { font: 700 18px 'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif; fill: %s; letter-spacing: 1.2px; }\n"
        "    .name { font: 600 13px 'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif; fill: %s; }\n"
        "    .pct { font: 600 13px 'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif; fill: %s; }\n"
        "    .sub { font: 500 10px 'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif; fill: %s; letter-spacing: 0.6px; }\n"
        "  </style>"
        % (TITLE, TEXT, TEXT, MUTED)
    )
    # Card background + border
    parts.append(
        f'  <rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" '
        f'fill="{BG}" stroke="{BORDER}" stroke-width="1"/>'
    )
    # Subtle top accent line
    parts.append(
        f'  <line x1="14" y1="1.25" x2="{width - 14}" y2="1" stroke="{TITLE}" '
        f'stroke-opacity="0.55" stroke-width="1.5"/>'
    )
    parts.append(
        f'  <text x="{width / 2}" y="30" text-anchor="middle" class="title">'
        f"† {escape(USER)} · TOP LANGUAGES †</text>"
    )
    parts.append(
        f'  <text x="{pad}" y="49" class="sub">BYTES PER LANGUAGE // PUBLIC REPOS</text>'
    )
    parts.append(
        f'  <line x1="{pad}" y1="56" x2="{width - pad}" y2="56" stroke="{BORDER}" '
        f'stroke-width="1"/>'
    )

    if not langs:
        parts.append(
            f'  <text x="{width / 2}" y="{header + 30}" text-anchor="middle" class="name">'
            "No language data available</text>"
        )
    else:
        y = header + 12
        for i, (lang, size) in enumerate(langs):
            pct = size / total * 100 if total else 0.0
            color = BAR_COLORS[i % len(BAR_COLORS)]
            bar_len = max(bar_w * pct / 100, 2)
            parts.append(
                f'  <text x="{pad}" y="{y + 9}" class="name">{escape(lang)}</text>'
            )
            parts.append(
                f'  <text x="{width - pad}" y="{y + 9}" text-anchor="end" class="pct">'
                f"{pct:.2f}%</text>"
            )
            # track
            parts.append(
                f'  <rect x="{pad}" y="{y + 16}" width="{bar_w}" height="7" rx="3.5" '
                f'fill="{BAR_BG}"/>'
            )
            # fill
            parts.append(
                f'  <rect x="{pad}" y="{y + 16}" width="{bar_len:.2f}" height="7" rx="3.5" '
                f'fill="{color}"/>'
            )
            y += row_h

    parts.append(
        f'  <text x="{width - pad}" y="{height - 9}" text-anchor="end" class="sub">'
        f"TOTAL {fmt_int(total)} BYTES</text>"
    )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> int:
    totals = fetch_languages()
    svg = render(totals)
    os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(svg)
    total = sum(totals.values())
    print(f"Wrote {OUT} — {len(totals)} languages, {total} bytes")
    for lang, size in totals.most_common(MAX_LANGS):
        print(f"  {lang:<14} {size / total * 100 if total else 0:6.2f}%  ({size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
