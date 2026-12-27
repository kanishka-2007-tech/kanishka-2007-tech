#!/usr/bin/env python3
"""Generate an animated 3D isometric contribution city SVG matching the ~/year-in-code layout,
styled in baby pink and neon cyberpunk pink.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import math
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


DEFAULT_USERNAME = "kanishka-2007-tech"
DEFAULT_OUTPUT = "assets/contribution-city-3d.svg"

WIDTH = 1200
HEIGHT = 720

# Isometric projection angled top-left (week 0) -> bottom-right (week max)
STEP_X = 11.4
STEP_Y = 5.4
CELL_FILL = 0.94
MAX_HEIGHT = 152.0
MIN_HEIGHT = 10.0

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}

# Baby pink / neon cyberpunk pink palette (matches all other profile cards)
THEME = {
    "bg_top": "#160824",
    "bg_mid": "#0e0517",
    "bg_bot": "#09040e",
    "card_bg": "#190a28",
    "card_border": "#3f1749",
    "dot": "#3a1746",
    "baby": "#ffb6d9",
    "soft": "#ffcce6",
    "neon": "#ff2e97",
    "hot": "#ff4da6",
    "orchid": "#d946ef",
    "text": "#fdf2f8",
    "muted": "#d8b4cc",
    "dim": "#b388a8",
    # Language donut colors kept harmonious in baby-pink / neon-cyberpunk / soft-lavender palette
    "lang_palette": [
        "#ffb6d9",  # baby pink
        "#ff4da6",  # neon pink
        "#ff2e97",  # cyberpunk magenta
        "#d946ef",  # orchid
        "#fb7185",  # rose blush
        "#7e4a7d",  # muted plum (Other)
    ],
}


@dataclass(frozen=True)
class DayContrib:
    date: dt.date
    count: int
    level: int
    week_idx: int
    day_idx: int  # 0 = Sun, 6 = Sat


@dataclass
class ProfileStats:
    commits_12m: int = 0
    prs_12m: int = 0
    stars: int = 0
    forks: int = 0
    public_repos: int = 0
    languages: list[tuple[str, int]] = field(default_factory=list)


def _seeded_rand(seed_str: str) -> float:
    digest = hashlib.blake2b(seed_str.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") / float(1 << 64)


def _http_json(url: str, headers: dict[str, str] | None = None, payload: bytes | None = None) -> object:
    hdrs = {"User-Agent": "contribution-city-3d-generator"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=payload, headers=hdrs, method="POST" if payload else "GET")
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_via_graphql(username: str, token: str) -> tuple[list[DayContrib], ProfileStats]:
    query = """
    query($login: String!) {
      user(login: $login) {
        repositories(ownerAffiliations: OWNER, isFork: false, first: 100, privacy: PUBLIC) {
          totalCount
          nodes {
            stargazerCount
            forkCount
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name }
              }
            }
          }
        }
        contributionsCollection {
          totalCommitContributions
          restrictedContributionsCount
          totalPullRequestContributions
          contributionCalendar {
            weeks {
              contributionDays {
                date
                contributionCount
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    data = _http_json(
        "https://api.github.com/graphql",
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
        payload=payload,
    )
    if isinstance(data, dict) and data.get("errors"):
        raise RuntimeError(f"GraphQL error: {data['errors']}")

    user = data["data"]["user"]
    cc = user["contributionsCollection"]
    weeks = cc["contributionCalendar"]["weeks"]

    days: list[DayContrib] = []
    for w_idx, week in enumerate(weeks):
        for day in week.get("contributionDays", []):
            d = dt.date.fromisoformat(day["date"])
            d_idx = (d.weekday() + 1) % 7
            count = int(day["contributionCount"])
            level = LEVEL_MAP.get(day.get("contributionLevel", "NONE"), 0)
            if count > 0 and level == 0:
                level = 1
            days.append(DayContrib(date=d, count=count, level=level, week_idx=w_idx, day_idx=d_idx))

    repos_info = user["repositories"]
    nodes = repos_info.get("nodes", [])
    stars = sum(int(n.get("stargazerCount", 0)) for n in nodes)
    forks = sum(int(n.get("forkCount", 0)) for n in nodes)
    lang_bytes: dict[str, int] = {}
    for n in nodes:
        for edge in n.get("languages", {}).get("edges", []):
            name = edge["node"]["name"]
            lang_bytes[name] = lang_bytes.get(name, 0) + int(edge["size"])

    langs_sorted = sorted(lang_bytes.items(), key=lambda x: -x[1])
    stats = ProfileStats(
        commits_12m=int(cc.get("totalCommitContributions", 0)) + int(cc.get("restrictedContributionsCount", 0)),
        prs_12m=int(cc.get("totalPullRequestContributions", 0)),
        stars=stars,
        forks=forks,
        public_repos=int(repos_info.get("totalCount", len(nodes))),
        languages=langs_sorted,
    )
    return days, stats


def fetch_via_public_html(username: str) -> list[DayContrib]:
    url = f"https://github.com/users/{urllib.parse.quote(username)}/contributions"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; contribution-city-3d-generator/1.0)",
            "Accept": "text/html",
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        body = resp.read().decode("utf-8", errors="replace")

    tooltip_counts: dict[str, int] = {}
    for m in re.finditer(
        r'<tool-tip[^>]*for="([^"]+)"[^>]*>(.*?)</tool-tip>',
        body,
        flags=re.DOTALL | re.IGNORECASE,
    ):
        for_id = m.group(1)
        text = re.sub(r"<[^>]+>", "", m.group(2)).strip()
        if text.lower().startswith("no contribution"):
            tooltip_counts[for_id] = 0
        else:
            cm = re.search(r"(\d[\d,]*)\s+contribution", text, flags=re.IGNORECASE)
            if cm:
                tooltip_counts[for_id] = int(cm.group(1).replace(",", ""))

    raw_days: list[tuple[dt.date, int, int]] = []
    for m in re.finditer(r"<td\b[^>]*data-date=\"(\d{4}-\d{2}-\d{2})\"[^>]*>", body):
        tag = m.group(0)
        date_str = m.group(1)
        level_m = re.search(r'data-level="(\d)"', tag)
        id_m = re.search(r'id="([^"]+)"', tag)
        level = int(level_m.group(1)) if level_m else 0
        count = tooltip_counts.get(id_m.group(1), 0) if id_m else 0
        if count == 0 and level > 0 and not (id_m and id_m.group(1) in tooltip_counts):
            count = {1: 1, 2: 3, 3: 6, 4: 10}.get(level, 0)
        raw_days.append((dt.date.fromisoformat(date_str), count, level))

    if not raw_days:
        raise RuntimeError(f"Could not parse public contribution calendar for '{username}'.")

    raw_days.sort(key=lambda item: item[0])
    start_sunday = raw_days[0][0] - dt.timedelta(days=(raw_days[0][0].weekday() + 1) % 7)
    return [
        DayContrib(
            date=d,
            count=c,
            level=lvl,
            week_idx=(d - start_sunday).days // 7,
            day_idx=(d.weekday() + 1) % 7,
        )
        for d, c, lvl in raw_days
    ]


def fetch_public_profile_stats(username: str, total_contribs: int) -> ProfileStats:
    stats = ProfileStats(commits_12m=total_contribs)
    try:
        user = _http_json(f"https://api.github.com/users/{urllib.parse.quote(username)}")
        stats.public_repos = int(user.get("public_repos", 0))
        repos = _http_json(f"https://api.github.com/users/{urllib.parse.quote(username)}/repos?per_page=100&type=owner")
        if isinstance(repos, list):
            stats.stars = sum(int(r.get("stargazers_count", 0)) for r in repos)
            stats.forks = sum(int(r.get("forks_count", 0)) for r in repos)
            lang_bytes: dict[str, int] = {}
            for r in repos:
                if r.get("fork"):
                    continue
                l_url = r.get("languages_url")
                if l_url:
                    try:
                        ldata = _http_json(l_url)
                        if isinstance(ldata, dict):
                            for k, v in ldata.items():
                                lang_bytes[k] = lang_bytes.get(k, 0) + int(v)
                    except Exception:
                        # Fallback to repo primary language size
                        l = r.get("language")
                        if l:
                            lang_bytes[l] = lang_bytes.get(l, 0) + max(1, int(r.get("size", 1))) * 100
                elif r.get("language"):
                    l = r["language"]
                    lang_bytes[l] = lang_bytes.get(l, 0) + max(1, int(r.get("size", 1))) * 100
            stats.languages = sorted(lang_bytes.items(), key=lambda x: -x[1])
    except Exception as exc:
        print(f"[warn] Could not fetch public repo stats: {exc}", file=sys.stderr)

    # Pull requests in the last 12 months
    try:
        since = (dt.date.today() - dt.timedelta(days=365)).isoformat()
        q = urllib.parse.quote(f"author:{username} type:pr created:>={since}")
        pr_data = _http_json(f"https://api.github.com/search/issues?q={q}&per_page=1")
        if isinstance(pr_data, dict):
            stats.prs_12m = int(pr_data.get("total_count", 0))
            stats.commits_12m = max(0, total_contribs - stats.prs_12m)
    except Exception as exc:
        print(f"[warn] Could not fetch PR count: {exc}", file=sys.stderr)

    return stats


def fetch_contributions(username: str) -> tuple[list[DayContrib], str]:
    days, _, source = fetch_all(username)
    return days, source


def fetch_all(username: str) -> tuple[list[DayContrib], ProfileStats, str]:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        try:
            days, stats = fetch_via_graphql(username, token)
            return days, stats, "graphql"
        except Exception as exc:
            print(f"[warn] GraphQL fetch failed ({exc}); falling back to public REST/HTML.", file=sys.stderr)
    days = fetch_via_public_html(username)
    total = sum(d.count for d in days)
    stats = fetch_public_profile_stats(username, total)
    return days, stats, "public-rest"


def load_contributions_from_json(path: Path) -> list[DayContrib]:
    data = json.loads(path.read_text(encoding="utf-8"))
    raw = [(dt.date.fromisoformat(item["date"]), int(item["count"]), int(item.get("level", 0))) for item in data]
    raw.sort(key=lambda x: x[0])
    start_sunday = raw[0][0] - dt.timedelta(days=(raw[0][0].weekday() + 1) % 7)
    return [
        DayContrib(
            date=d,
            count=c,
            level=lvl,
            week_idx=(d - start_sunday).days // 7,
            day_idx=(d.weekday() + 1) % 7,
        )
        for d, c, lvl in raw
    ]


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _rgb_to_hex(r: float, g: float, b: float) -> str:
    return f"#{max(0, min(255, int(round(r)))):02x}{max(0, min(255, int(round(g)))):02x}{max(0, min(255, int(round(b)))):02x}"


def _lerp_color(c1: str, c2: str, t: float) -> str:
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)
    return _rgb_to_hex(r1 + (r2 - r1) * t, g1 + (g2 - g1) * t, b1 + (b2 - b1) * t)


def _shade(hex_col: str, factor: float) -> str:
    r, g, b = _hex_to_rgb(hex_col)
    return _rgb_to_hex(r * factor, g * factor, b * factor)


def city_block_colors(week_idx: int, num_weeks: int, level: int, count: int) -> tuple[str, str, str]:
    """Smooth baby-pink -> neon cyberpunk pink -> orchid-pink shading across the skyline."""
    if count == 0:
        return "#260f30", "#1b0a24", "#12061a"

    t = week_idx / max(1, num_weeks - 1)
    # 3-stop sweep strictly inside baby pink / neon cyberpunk pink grading
    if t < 0.5:
        base = _lerp_color("#ff7ec4", "#ff2e97", t * 2.0)
    else:
        base = _lerp_color("#ff2e97", "#d946ef", (t - 0.5) * 2.0)

    # Boost brightness on higher contribution levels toward baby pink
    lift = {1: 0.72, 2: 0.88, 3: 1.0, 4: 1.0}.get(level, 0.85)
    if level == 4:
        base = _lerp_color(base, "#ffcce6", 0.58)
    elif level == 3:
        base = _lerp_color(base, "#ffb6d9", 0.25)
    else:
        base = _shade(base, lift)

    top_c = _lerp_color(base, "#ffe6f3", 0.34)
    left_c = base
    right_c = _shade(base, 0.58)
    return top_c, left_c, right_c


def iso_project(w: float, d: float, z: float, ox: float, oy: float) -> tuple[float, float]:
    """Angle top-left (w=0) -> bottom-right (w=max), matching the reference picture."""
    sx = ox + (w - d) * STEP_X
    sy = oy + (w + d) * STEP_Y - z
    return sx, sy


def pts(points: Iterable[tuple[float, float]]) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in points)


def calc_height(count: int, max_count: int) -> float:
    if count <= 0:
        return 0.0
    if max_count <= 1:
        return 42.0
    # Smooth power curve so mid-range days form a dense skyline while peak towers dramatically
    ratio = (count / float(max_count)) ** 0.58
    return MIN_HEIGHT + ratio * (MAX_HEIGHT - MIN_HEIGHT)


def build_donut_svg(languages: list[tuple[str, int]], cx: float, cy: float, r: float, stroke_w: float) -> tuple[str, str]:
    total = sum(v for _, v in languages)
    if total <= 0:
        ring = f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#3f1749" stroke-width="{stroke_w}"/>'
        center = (
            f'<text x="{cx}" y="{cy + 4}" class="sans" font-size="22" font-weight="800" fill="#fdf2f8" text-anchor="middle">0</text>'
            f'<text x="{cx}" y="{cy + 20}" class="mono" font-size="10.5" fill="#b388a8" text-anchor="middle">languages</text>'
        )
        return ring + center, ""

    total_langs = len(languages)
    top5 = languages[:5]
    other_val = sum(v for _, v in languages[5:])
    slices = list(top5)
    if other_val > 0:
        slices.append(("Other", other_val))

    circ = 2.0 * math.pi * r
    palette = THEME["lang_palette"]
    arcs: list[str] = []
    offset = 0.0
    legend_rows: list[str] = []
    leg_x = cx + r + 38
    leg_y_start = cy - ((len(slices) - 1) * 24) / 2.0 + 4

    for idx, (name, val) in enumerate(slices):
        pct = (val / total) * 100.0
        seg_len = max(2.0, (val / total) * circ - 1.5)
        col = palette[idx % len(palette)]
        arcs.append(
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{col}" stroke-width="{stroke_w}" '
            f'stroke-dasharray="{seg_len:.2f} {circ:.2f}" stroke-dashoffset="{-offset:.2f}" '
            f'transform="rotate(-90 {cx} {cy})"/>'
        )
        offset += (val / total) * circ

        ly = leg_y_start + idx * 24
        display_name = name if len(name) <= 16 else name[:15] + "…"
        legend_rows.append(
            f'<circle cx="{leg_x}" cy="{ly - 4}" r="4.5" fill="{col}"/>'
            f'<text x="{leg_x + 14}" y="{ly}" class="sans" font-size="13" fill="#e9d2e2">{html.escape(display_name)}</text>'
            f'<text x="1146" y="{ly}" class="mono" font-size="12.5" fill="#b388a8" text-anchor="end">{pct:.1f}%</text>'
        )

    center = (
        f'<text x="{cx}" y="{cy + 2}" class="sans" font-size="22" font-weight="800" fill="#fdf2f8" text-anchor="middle">{total_langs}</text>'
        f'<text x="{cx}" y="{cy + 19}" class="mono" font-size="10.5" fill="#b388a8" text-anchor="middle">languages</text>'
    )
    return "\n      ".join(arcs) + "\n      " + center, "\n      ".join(legend_rows)


def compute_streaks(days: list[DayContrib]) -> tuple[int, int]:
    ordered = sorted(days, key=lambda d: d.date)
    longest = 0
    running = 0
    for d in ordered:
        if d.count > 0:
            running += 1
            longest = max(longest, running)
        else:
            running = 0
    current = 0
    idx = len(ordered) - 1
    if idx >= 0 and ordered[idx].count == 0:
        idx -= 1
    while idx >= 0 and ordered[idx].count > 0:
        current += 1
        idx -= 1
    return longest, current


def generate_svg(days: list[DayContrib], profile: ProfileStats, username: str) -> str:
    ordered = sorted(days, key=lambda d: d.date)
    total_contribs = sum(d.count for d in ordered)
    active_days = sum(1 for d in ordered if d.count > 0)
    best_day = max(ordered, key=lambda d: (d.count, d.date))
    longest_streak, _ = compute_streaks(ordered)
    num_weeks = max(d.week_idx for d in ordered) + 1
    max_count = max(1, best_day.count)

    # Position the city cleanly from upper-left to bottom-center/right like the reference image
    ox = 212.0
    oy = 304.0

    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'width="{WIDTH}" height="{HEIGHT}" role="img" '
        f'aria-label="Animated 3D isometric city of {total_contribs} contributions in the last 12 months for {html.escape(username)}">'
    )

    parts.append(f"""  <defs>
    <linearGradient id="bgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{THEME['bg_top']}"/>
      <stop offset="55%" stop-color="{THEME['bg_mid']}"/>
      <stop offset="100%" stop-color="{THEME['bg_bot']}"/>
    </linearGradient>
    <radialGradient id="glowLeft" cx="22%" cy="18%" r="45%">
      <stop offset="0%" stop-color="#ff2e97" stop-opacity="0.22"/>
      <stop offset="100%" stop-color="#09040e" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glowCity" cx="44%" cy="62%" r="44%">
      <stop offset="0%" stop-color="#ff4da6" stop-opacity="0.20"/>
      <stop offset="55%" stop-color="#d946ef" stop-opacity="0.08"/>
      <stop offset="100%" stop-color="#09040e" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="bestGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffcce6" stop-opacity="0.88"/>
      <stop offset="45%" stop-color="#ff4da6" stop-opacity="0.48"/>
      <stop offset="100%" stop-color="#ff2e97" stop-opacity="0"/>
    </radialGradient>
    <pattern id="bgDots" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="12" cy="12" r="0.95" fill="{THEME['dot']}" opacity="0.34"/>
    </pattern>
    <clipPath id="cardClip">
      <rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="18"/>
    </clipPath>
    <style>
      .sans {{ font-family: "Segoe UI", "Inter", system-ui, -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif; }}
      .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace; }}
      @keyframes twinkle {{
        0%, 100% {{ opacity: 0.25; }}
        50% {{ opacity: 0.9; }}
      }}
      @keyframes beaconPulse {{
        0%, 100% {{ opacity: 0.55; transform: scale(0.85); }}
        50% {{ opacity: 1; transform: scale(1.22); }}
      }}
      @keyframes glowDrift {{
        0%, 100% {{ opacity: 0.8; }}
        50% {{ opacity: 1; }}
      }}
      @keyframes floatTag {{
        0%, 100% {{ transform: translateY(0px); }}
        50% {{ transform: translateY(-5px); }}
      }}
      @keyframes rippleRing {{
        0% {{ r: 5px; opacity: 0.95; stroke-width: 2.2px; }}
        100% {{ r: 30px; opacity: 0; stroke-width: 0.4px; }}
      }}
      @keyframes roofPulse {{
        0%, 100% {{ filter: brightness(1); }}
        50% {{ filter: brightness(1.32); }}
      }}
      .star {{ animation: twinkle 3.8s ease-in-out infinite; }}
      .beacon {{ animation: beaconPulse 2.2s ease-in-out infinite; transform-box: fill-box; transform-origin: center; }}
      .ripple {{ animation: rippleRing 2.2s ease-out infinite; }}
      .aurora {{ animation: glowDrift 7s ease-in-out infinite; }}
      .callout {{ animation: floatTag 3.8s ease-in-out infinite; }}
      .roof-hi {{ animation: roofPulse 3.6s ease-in-out infinite; }}
    </style>
  </defs>""")

    parts.append('  <g clip-path="url(#cardClip)">')
    parts.append(f'    <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#bgGrad)"/>')
    parts.append(f'    <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#glowLeft)" class="aurora"/>')
    parts.append(f'    <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#glowCity)" class="aurora"/>')
    parts.append(f'    <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#bgDots)"/>')

    # Subtle dotted star clusters scattered like in the reference image
    parts.append('    <g id="stars">')
    for i in range(18):
        cx = 90 + _seeded_rand(f"scx:{i}") * 1020
        cy = 30 + _seeded_rand(f"scy:{i}") * 380
        # Keep stars subtle outside main header text
        if cx < 420 and cy < 165:
            continue
        delay = _seeded_rand(f"sd:{i}") * 4.0
        for j in range(3):
            sx = cx + j * (9 + _seeded_rand(f"sj:{i}:{j}") * 6)
            sy = cy + (_seeded_rand(f"sy:{i}:{j}") - 0.5) * 4
            col = "#ffcce6" if (i + j) % 2 == 0 else "#d8b4cc"
            parts.append(
                f'      <circle cx="{sx:.1f}" cy="{sy:.1f}" r="1.25" fill="{col}" '
                f'class="star" style="animation-delay:{delay + j * 0.25:.2f}s"/>'
            )
    parts.append("    </g>")

    # Top-left header matching reference picture exactly
    parts.append(f"""    <g id="header">
      <text x="58" y="76" class="mono" font-size="16" font-weight="700" fill="{THEME['baby']}">~/year-in-code</text>
      <text x="58" y="132" class="sans" font-size="56" font-weight="800" fill="{THEME['text']}" letter-spacing="-1.2">{total_contribs:,}</text>
      <text x="58" y="160" class="sans" font-size="16" fill="{THEME['muted']}">contributions in the last 12 months · {active_days} active days</text>
    </g>""")

    # Dark base shadow beneath the 3D city strip
    s0 = iso_project(0, 0, -2, ox, oy)
    s1 = iso_project(num_weeks, 0, -2, ox, oy)
    s2 = iso_project(num_weeks, 7, -2, ox, oy)
    s3 = iso_project(0, 7, -2, ox, oy)
    parts.append(f'    <polygon points="{pts((s0, s1, s2, s3))}" fill="#050208" opacity="0.7"/>')

    # Solid monolithic isometric city buildings sorted back-to-front
    # Since sy increases with (w + d), render smallest (w + d) first!
    sorted_days = sorted(ordered, key=lambda day: (day.week_idx + day.day_idx, day.day_idx, day.week_idx))
    parts.append('    <g id="city-blocks">')
    hw = CELL_FILL / 2.0
    hd = CELL_FILL / 2.0
    best_top_pt = (0.0, 0.0)

    for d in sorted_days:
        wc = d.week_idx + 0.5
        dc = d.day_idx + 0.5
        w0, w1 = wc - hw, wc + hw
        d0, d1 = dc - hd, dc + hd
        top_c, left_c, right_c = city_block_colors(d.week_idx, num_weeks, d.level, d.count)

        if d.count == 0:
            # Flat subtle dark pad
            p0 = iso_project(w0, d0, 0, ox, oy)
            p1 = iso_project(w1, d0, 0, ox, oy)
            p2 = iso_project(w1, d1, 0, ox, oy)
            p3 = iso_project(w0, d1, 0, ox, oy)
            parts.append(
                f'      <polygon points="{pts((p0, p1, p2, p3))}" fill="{top_c}" '
                f'stroke="#13061a" stroke-width="0.35"/>'
            )
            continue

        h = calc_height(d.count, max_count)
        # Base corners
        b_fl = iso_project(w0, d1, 0, ox, oy)  # left-bottom corner
        b_fr = iso_project(w1, d1, 0, ox, oy)  # frontmost corner
        b_br = iso_project(w1, d0, 0, ox, oy)  # right-back corner
        # Top corners
        t_bl = iso_project(w0, d0, h, ox, oy)
        t_fl = iso_project(w0, d1, h, ox, oy)
        t_fr = iso_project(w1, d1, h, ox, oy)
        t_br = iso_project(w1, d0, h, ox, oy)

        if d.date == best_day.date:
            best_top_pt = iso_project(wc, dc, h, ox, oy)

        # Visible traveling wave animation across the entire skyline (SMIL)
        phase_delay = (d.week_idx / max(1, num_weeks)) * 3.8 + d.day_idx * 0.08
        amp = min(14.0, 4.0 + h * 0.075)
        roof_cls = ' class="roof-hi"' if d.level >= 3 else ""
        parts.append('      <g>')
        parts.append(
            f'        <animateTransform attributeName="transform" type="translate" '
            f'values="0,0; 0,{-amp:.1f}; 0,0; 0,0" keyTimes="0;0.28;0.56;1" '
            f'calcMode="spline" keySplines="0.4 0 0.2 1; 0.4 0 0.2 1; 0 0 1 1" '
            f'dur="4.2s" begin="{phase_delay:.2f}s" repeatCount="indefinite"/>'
        )
        parts.append(f'        <polygon points="{pts((b_fl, b_fr, t_fr, t_fl))}" fill="{left_c}"/>')
        parts.append(f'        <polygon points="{pts((b_fr, b_br, t_br, t_fr))}" fill="{right_c}"/>')
        parts.append(f'        <polygon points="{pts((t_bl, t_br, t_fr, t_fl))}" fill="{top_c}"{roof_cls}/>')
        parts.append('      </g>')

    parts.append("    </g>")

    # Best day glowing beacon & floating callout pill matching the reference picture
    bx, by = best_top_pt
    tag_x = min(710.0, bx + 42.0)
    tag_y = max(185.0, by - 58.0)
    best_date_str = best_day.date.strftime("%d %b %Y")
    parts.append('    <g id="best-day-callout">')
    parts.append(f'      <circle cx="{bx:.1f}" cy="{by:.1f}" r="22" fill="url(#bestGlow)" class="beacon"/>')
    parts.append(f'      <circle cx="{bx:.1f}" cy="{by:.1f}" r="6" fill="none" stroke="{THEME["baby"]}" class="ripple"/>')
    parts.append(f'      <circle cx="{bx:.1f}" cy="{by:.1f}" r="4.2" fill="#ffffff"/>')
    parts.append(
        f'      <line x1="{bx + 2:.1f}" y1="{by - 2:.1f}" x2="{tag_x - 2:.1f}" y2="{tag_y + 24:.1f}" '
        f'stroke="{THEME["baby"]}" stroke-width="1.3" stroke-dasharray="4 3" opacity="0.92"/>'
    )
    parts.append('      <g class="callout">')
    parts.append(
        f'        <rect x="{tag_x:.1f}" y="{tag_y:.1f}" width="188" height="52" rx="10" '
        f'fill="#1c0a2a" fill-opacity="0.94" stroke="{THEME["baby"]}" stroke-width="1.1"/>'
    )
    parts.append(
        f'        <text x="{tag_x + 14:.1f}" y="{tag_y + 21:.1f}" class="mono" font-size="11.5" '
        f'fill="{THEME["baby"]}">best day · {best_date_str}</text>'
    )
    parts.append(
        f'        <text x="{tag_x + 14:.1f}" y="{tag_y + 41:.1f}" class="sans" font-size="15.5" font-weight="800" '
        f'fill="{THEME["text"]}">{best_day.count} contributions</text>'
    )
    parts.append('      </g>')
    parts.append('    </g>')

    # Right column 2x3 stats grid matching reference picture
    cards = [
        ("commits", f"{profile.commits_12m:,}", "12 months", THEME["baby"]),
        ("pull requests", f"{profile.prs_12m:,}", "12 months", THEME["hot"]),
        ("stars earned", f"{profile.stars:,}", "all repos", THEME["text"]),
        ("forks", f"{profile.forks:,}", "all repos", THEME["text"]),
        ("public repos", f"{profile.public_repos:,}", "owned", THEME["text"]),
        ("best streak", f"{longest_streak}", "days in a row", THEME["text"]),
    ]
    grid_x = 858
    grid_y = 82
    cw = 140
    ch = 94
    cgap = 14
    parts.append('    <g id="stats-grid">')
    for idx, (label, val, sub, vcol) in enumerate(cards):
        col = idx % 2
        row = idx // 2
        cx = grid_x + col * (cw + cgap)
        cy = grid_y + row * (ch + cgap)
        parts.append(
            f'      <rect x="{cx}" y="{cy}" width="{cw}" height="{ch}" rx="14" '
            f'fill="{THEME["card_bg"]}" fill-opacity="0.9" stroke="{THEME["card_border"]}" stroke-width="1"/>'
        )
        parts.append(f'      <text x="{cx + 16}" y="{cy + 26}" class="sans" font-size="12.5" fill="{THEME["dim"]}">{label}</text>')
        parts.append(f'      <text x="{cx + 16}" y="{cy + 60}" class="sans" font-size="30" font-weight="800" fill="{vcol}">{val}</text>')
        parts.append(f'      <text x="{cx + 16}" y="{cy + 80}" class="mono" font-size="10.5" fill="{THEME["dim"]}">{sub}</text>')
    parts.append('    </g>')

    # Bottom-right Top languages donut chart
    donut_arcs, donut_legend = build_donut_svg(profile.languages, cx=918, cy=582, r=46, stroke_w=16)
    parts.append(f"""    <g id="top-languages">
      <text x="858" y="510" class="sans" font-size="16" font-weight="800" fill="{THEME['text']}">Top languages</text>
      <text x="1146" y="510" class="mono" font-size="11.5" fill="{THEME['dim']}" text-anchor="end">by code size</text>
      {donut_arcs}
      {donut_legend}
    </g>""")

    # Bottom-left subtle footer caption
    updated_str = ordered[-1].date.strftime("%d %b %Y")
    parts.append(
        f'    <text x="58" y="{HEIGHT - 28}" class="mono" font-size="11.5" fill="{THEME["dim"]}">'
        f'one building per day · taller = more contributions · updated {updated_str}</text>'
    )

    parts.append("  </g>")
    parts.append(
        f'  <rect x="0.75" y="0.75" width="{WIDTH - 1.5}" height="{HEIGHT - 1.5}" rx="18" '
        f'fill="none" stroke="{THEME["card_border"]}" stroke-width="1.2"/>'
    )
    parts.append("</svg>\n")
    return "\n".join(parts)


def main() -> int:
    username = os.environ.get("GITHUB_USERNAME") or os.environ.get("USERNAME_GH") or DEFAULT_USERNAME
    output_path = Path(os.environ.get("OUTPUT_PATH") or DEFAULT_OUTPUT)
    input_json = os.environ.get("INPUT_JSON")

    if input_json:
        days = load_contributions_from_json(Path(input_json))
        profile = ProfileStats(commits_12m=sum(d.count for d in days))
        source = "input-json"
    else:
        days, profile, source = fetch_all(username)

    svg = generate_svg(days, profile, username)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(svg, encoding="utf-8")

    total = sum(d.count for d in days)
    print(
        f"Generated {output_path} for '{username}' ({len(days)} days, {total} contributions, "
        f"{profile.prs_12m} PRs, {profile.stars} stars, {len(profile.languages)} langs, source={source})."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
