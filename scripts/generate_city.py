#!/usr/bin/env python3
"""Generate an isometric 3D night-city SVG of GitHub daily contributions."""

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
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


DEFAULT_USERNAME = "kanishka-2007-tech"
DEFAULT_OUTPUT = "assets/contribution-city-3d.svg"

# Canvas & isometric layout tuned for a 52-53 week x 7 day skyline
WIDTH = 1200
HEIGHT = 640
STEP_X = 15.6
STEP_Y = 4.6
BUILDING_FILL = 0.76  # Footprint ratio inside a cell (leaves visible streets)
MAX_BUILDING_HEIGHT = 118.0
MIN_BUILDING_HEIGHT = 9.0
BASE_THICKNESS = 22.0

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}

# Baby pink / neon cyberpunk pink palette matching profile cards
THEME = {
    "sky_top": "#160824",
    "sky_mid": "#0e0517",
    "sky_bottom": "#09040e",
    "card_border": "#3f1749",
    "grid_top": "#160822",
    "grid_left": "#1e0b2e",
    "grid_right": "#12061c",
    "road": "#311240",
    "road_avenue": "#5b1d5e",
    "lot_top": "#1c0a29",
    "lot_left": "#160820",
    "lot_right": "#100518",
    "text_primary": "#fdf2f8",
    "text_bright": "#ffb6d9",
    "text_accent": "#ff4da6",
    "text_muted": "#ff85c0",
    "text_dim": "#b388a8",
    # Per-level (top, left, right, edge, window_on, window_dim)
    "levels": {
        1: ("#9d1757", "#6f1140", "#490a2b", "#ff2e97", "#ff85c0", "#6c1644"),
        2: ("#e62987", "#be1868", "#80104a", "#ff5ca8", "#ffb6d9", "#8c1952"),
        3: ("#ff5ca8", "#e62987", "#9d1757", "#ffcce6", "#ffe4f2", "#a81d62"),
        4: ("#ffcce6", "#ff4da6", "#be1868", "#ffffff", "#ffffff", "#ff85c0"),
    },
}


@dataclass(frozen=True)
class DayContrib:
    date: dt.date
    count: int
    level: int
    week_idx: int
    day_idx: int  # 0 = Sun, 6 = Sat


def _seeded_rand(seed_str: str) -> float:
    digest = hashlib.blake2b(seed_str.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big") / float(1 << 64)


def fetch_via_graphql(username: str, token: str) -> list[DayContrib]:
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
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
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "contribution-city-3d-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if "errors" in data and data["errors"]:
        raise RuntimeError(f"GraphQL error: {data['errors']}")

    weeks = (
        data.get("data", {})
        .get("user", {})
        .get("contributionsCollection", {})
        .get("contributionCalendar", {})
        .get("weeks", [])
    )
    if not weeks:
        raise RuntimeError(f"No contribution weeks returned for user '{username}'.")

    days: list[DayContrib] = []
    for w_idx, week in enumerate(weeks):
        for day in week.get("contributionDays", []):
            d = dt.date.fromisoformat(day["date"])
            # GitHub weeks start on Sunday (Sunday=0 .. Saturday=6)
            d_idx = (d.weekday() + 1) % 7
            count = int(day["contributionCount"])
            level = LEVEL_MAP.get(day.get("contributionLevel", "NONE"), 0)
            if count > 0 and level == 0:
                level = 1
            days.append(DayContrib(date=d, count=count, level=level, week_idx=w_idx, day_idx=d_idx))
    return days


def fetch_via_public_html(username: str) -> list[DayContrib]:
    url = f"https://github.com/users/{urllib.request.quote(username)}/contributions"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; contribution-city-3d-generator/1.0)",
            "Accept": "text/html",
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        body = resp.read().decode("utf-8", errors="replace")

    # Map tooltip IDs ("contribution-day-component-...") -> exact count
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
            # Fallback if GitHub changes tooltip markup
            count = {1: 1, 2: 3, 3: 6, 4: 10}.get(level, 0)
        raw_days.append((dt.date.fromisoformat(date_str), count, level))

    if not raw_days:
        raise RuntimeError(f"Could not parse public contribution calendar for '{username}'.")

    raw_days.sort(key=lambda item: item[0])
    start_date = raw_days[0][0]
    # Align start to the Sunday of the first week
    start_sunday = start_date - dt.timedelta(days=(start_date.weekday() + 1) % 7)

    days: list[DayContrib] = []
    for d, count, level in raw_days:
        delta = (d - start_sunday).days
        w_idx = delta // 7
        d_idx = (d.weekday() + 1) % 7
        days.append(DayContrib(date=d, count=count, level=level, week_idx=w_idx, day_idx=d_idx))
    return days


def fetch_contributions(username: str) -> tuple[list[DayContrib], str]:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        try:
            return fetch_via_graphql(username, token), "graphql"
        except Exception as exc:
            print(f"[warn] GraphQL fetch failed ({exc}); falling back to public HTML.", file=sys.stderr)
    return fetch_via_public_html(username), "public-html"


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


def compute_stats(days: list[DayContrib]) -> dict[str, object]:
    ordered = sorted(days, key=lambda d: d.date)
    total = sum(d.count for d in ordered)
    active_days = sum(1 for d in ordered if d.count > 0)
    best_day = max(ordered, key=lambda d: (d.count, d.date))

    longest = 0
    running = 0
    for d in ordered:
        if d.count > 0:
            running += 1
            longest = max(longest, running)
        else:
            running = 0

    # Current streak: allow today to be 0 if yesterday was active
    current = 0
    idx = len(ordered) - 1
    if idx >= 0 and ordered[idx].count == 0:
        idx -= 1
    while idx >= 0 and ordered[idx].count > 0:
        current += 1
        idx -= 1

    return {
        "total": total,
        "active_days": active_days,
        "total_days": len(ordered),
        "best_count": best_day.count,
        "best_date": best_day.date.strftime("%b %d"),
        "longest_streak": longest,
        "current_streak": current,
        "start_date": ordered[0].date,
        "end_date": ordered[-1].date,
    }


def iso_project(w: float, d: float, z: float, ox: float, oy: float) -> tuple[float, float]:
    """Project city grid (week, day, elevation) to 2D SVG coordinates.

    Oldest week (w=0) is bottom-left; newest week (w=max) rises up-right.
    d=0 (Sun) is rear edge; d=6 (Sat) is unobstructed front-right avenue.
    """
    sx = ox + (w + d) * STEP_X
    sy = oy + (d - w) * STEP_Y - z
    return sx, sy


def pts(points: Iterable[tuple[float, float]]) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in points)


def calc_height(count: int, max_count: int) -> float:
    if count <= 0:
        return 0.0
    if max_count <= 1:
        return MIN_BUILDING_HEIGHT + 24.0
    # Sqrt scaling keeps mid-range commits clearly visible while peak days tower
    ratio = math.sqrt(count / float(max_count))
    return MIN_BUILDING_HEIGHT + ratio * (MAX_BUILDING_HEIGHT - MIN_BUILDING_HEIGHT)


def render_prism(
    w_center: float,
    d_center: float,
    half_w: float,
    half_d: float,
    z0: float,
    z1: float,
    ox: float,
    oy: float,
    top_fill: str,
    left_fill: str,
    right_fill: str,
    edge_stroke: str = "",
    edge_width: float = 0.0,
    opacity: float = 1.0,
) -> list[str]:
    """Render an axis-aligned isometric box with front-left, front-right, and top faces."""
    w0, w1 = w_center - half_w, w_center + half_w
    d0, d1 = d_center - half_d, d_center + half_d

    # Corners visible from front-left/bottom viewer:
    # (w0,d0) back-left, (w0,d1) front-left/bottom, (w1,d1) front-right, (w1,d0) back-right
    t_bl = iso_project(w0, d0, z1, ox, oy)
    t_fl = iso_project(w0, d1, z1, ox, oy)
    t_fr = iso_project(w1, d1, z1, ox, oy)
    t_br = iso_project(w1, d0, z1, ox, oy)

    b_bl = iso_project(w0, d0, z0, ox, oy)
    b_fl = iso_project(w0, d1, z0, ox, oy)
    b_fr = iso_project(w1, d1, z0, ox, oy)

    op_attr = f' opacity="{opacity:.2f}"' if opacity < 1.0 else ""
    stroke_attr = (
        f' stroke="{edge_stroke}" stroke-width="{edge_width:.2f}" stroke-linejoin="round"'
        if edge_stroke and edge_width > 0
        else ""
    )

    out = [
        # Left face: w = w0, d from d0 to d1
        f'<polygon points="{pts((b_bl, b_fl, t_fl, t_bl))}" fill="{left_fill}"{op_attr}{stroke_attr}/>',
        # Front-right face: d = d1, w from w0 to w1
        f'<polygon points="{pts((b_fl, b_fr, t_fr, t_fl))}" fill="{right_fill}"{op_attr}{stroke_attr}/>',
        # Top roof
        f'<polygon points="{pts((t_bl, t_br, t_fr, t_fl))}" fill="{top_fill}"{op_attr}{stroke_attr}/>',
    ]
    return out


def render_windows(
    w_center: float,
    d_center: float,
    half_w: float,
    half_d: float,
    z0: float,
    z1: float,
    ox: float,
    oy: float,
    seed: str,
    win_on: str,
    win_dim: str,
    density: float,
) -> list[str]:
    """Draw isometric glowing window panes along both visible faces of a building."""
    h = z1 - z0
    if h < 12.0:
        return []

    rows = max(1, min(14, int((h - 5.0) / 7.2)))
    cols = 2 if h < 34.0 else 3
    w0, w1 = w_center - half_w, w_center + half_w
    d0, d1 = d_center - half_d, d_center + half_d

    elems: list[str] = []
    usable_h = h - 6.0
    dz_step = usable_h / rows
    win_h = max(2.0, dz_step * 0.44)

    # Left face (w = w0, varying d)
    for r in range(rows):
        wz = z0 + 3.5 + r * dz_step
        for c in range(cols):
            rnd = _seeded_rand(f"{seed}:L:{r}:{c}")
            if rnd > density:
                continue
            t0 = 0.16 + (c / cols) * 0.72
            t1 = t0 + (0.48 / cols)
            da = d0 + (d1 - d0) * t0
            db = d0 + (d1 - d0) * t1
            p1 = iso_project(w0, da, wz, ox, oy)
            p2 = iso_project(w0, db, wz, ox, oy)
            p3 = iso_project(w0, db, wz + win_h, ox, oy)
            p4 = iso_project(w0, da, wz + win_h, ox, oy)
            color = win_on if rnd < density * 0.62 else win_dim
            op = 0.92 if color == win_on else 0.55
            elems.append(f'<polygon points="{pts((p1, p2, p3, p4))}" fill="{color}" opacity="{op:.2f}"/>')

    # Front-right face (d = d1, varying w)
    for r in range(rows):
        wz = z0 + 3.5 + r * dz_step
        for c in range(cols):
            rnd = _seeded_rand(f"{seed}:R:{r}:{c}")
            if rnd > density * 0.92:
                continue
            t0 = 0.16 + (c / cols) * 0.72
            t1 = t0 + (0.48 / cols)
            wa = w0 + (w1 - w0) * t0
            wb = w0 + (w1 - w0) * t1
            p1 = iso_project(wa, d1, wz, ox, oy)
            p2 = iso_project(wb, d1, wz, ox, oy)
            p3 = iso_project(wb, d1, wz + win_h, ox, oy)
            p4 = iso_project(wa, d1, wz + win_h, ox, oy)
            color = win_on if rnd < density * 0.45 else win_dim
            op = 0.78 if color == win_on else 0.42
            elems.append(f'<polygon points="{pts((p1, p2, p3, p4))}" fill="{color}" opacity="{op:.2f}"/>')

    return elems


def render_building(day: DayContrib, max_count: int, ox: float, oy: float) -> list[str]:
    wc = float(day.week_idx) + 0.5
    dc = float(day.day_idx) + 0.5
    hw = BUILDING_FILL / 2.0
    hd = BUILDING_FILL / 2.0
    seed = day.date.isoformat()

    if day.count == 0:
        # Flat city lot / occasional dark park plaza with tiny neon-pink trees
        elems = render_prism(
            wc, dc, hw, hd, 0.0, 1.3, ox, oy,
            THEME["lot_top"], THEME["lot_left"], THEME["lot_right"],
            edge_stroke="#3b1138", edge_width=0.35,
        )
        r = _seeded_rand(f"park:{seed}")
        if r > 0.78:
            # Tiny cherry-blossom / neon park tree dot
            tx, ty = iso_project(wc, dc, 2.6, ox, oy)
            elems.append(f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="2.1" fill="#831843" opacity="0.88"/>')
            elems.append(f'<circle cx="{tx - 0.5:.1f}" cy="{ty - 0.7:.1f}" r="1.1" fill="#f472b6" opacity="0.52"/>')
        return elems

    level = max(1, min(4, day.level))
    top_c, left_c, right_c, edge_c, win_on, win_dim = THEME["levels"][level]
    h = calc_height(day.count, max_count)

    # Ground contact shadow slightly offset right-down
    shadow_pts = [
        iso_project(wc - hw * 0.9, dc + hd * 0.95, 0.1, ox, oy),
        iso_project(wc + hw * 1.12, dc + hd * 1.08, 0.1, ox, oy),
        iso_project(wc + hw * 1.12, dc - hd * 0.75, 0.1, ox, oy),
        iso_project(wc - hw * 0.85, dc - hd * 0.85, 0.1, ox, oy),
    ]
    elems = [f'<polygon points="{pts(shadow_pts)}" fill="#010804" opacity="0.45"/>']

    # Main tower body
    main_h = h * (0.82 if level >= 3 and h >= 36 else 1.0)
    elems.extend(
        render_prism(
            wc, dc, hw, hd, 0.0, main_h, ox, oy,
            top_c, left_c, right_c,
            edge_stroke=edge_c, edge_width=0.28 if level < 4 else 0.42,
        )
    )

    # Windows on main tower
    win_density = {1: 0.42, 2: 0.62, 3: 0.74, 4: 0.84}[level]
    elems.extend(
        render_windows(wc, dc, hw, hd, 0.0, main_h, ox, oy, seed, win_on, win_dim, win_density)
    )

    # Stepped architectural setback / crown for high-rise & skyscraper tiers
    if level >= 3 and h >= 36:
        crown_hw = hw * (0.64 if level == 4 else 0.68)
        crown_hd = hd * (0.64 if level == 4 else 0.68)
        elems.extend(
            render_prism(
                wc, dc, crown_hw, crown_hd, main_h, h, ox, oy,
                top_c, left_c, right_c,
                edge_stroke=edge_c, edge_width=0.45,
            )
        )
        elems.extend(
            render_windows(wc, dc, crown_hw, crown_hd, main_h, h, ox, oy, f"{seed}:crown", win_on, win_dim, 0.78)
        )
    elif level == 2 and h >= 22 and _seeded_rand(f"hvac:{seed}") > 0.45:
        # Subtle rooftop penthouse / HVAC box
        elems.extend(
            render_prism(
                wc - 0.04, dc - 0.04, hw * 0.42, hd * 0.42, main_h, main_h + 3.6, ox, oy,
                "#f472b6", "#9d174d", "#641238",
                edge_stroke="#f9a8d4", edge_width=0.22,
            )
        )

    # Glowing rooftop beacon & spire for peak skyscrapers
    if level == 4:
        spire_h = 10.0 + _seeded_rand(f"spire:{seed}") * 10.0
        bx, by = iso_project(wc, dc, h, ox, oy)
        tx, ty = iso_project(wc, dc, h + spire_h, ox, oy)
        delay = _seeded_rand(f"pulse:{seed}") * 3.0
        elems.append(f'<line x1="{bx:.1f}" y1="{by:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="#fce7f3" stroke-width="0.9" opacity="0.92"/>')
        elems.append(
            f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="3.4" fill="#ff2e97" opacity="0.38" '
            f'class="beacon-glow" style="animation-delay:{delay:.2f}s"/>'
        )
        elems.append(
            f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="1.45" fill="#fdf2f8" '
            f'class="beacon-core" style="animation-delay:{delay:.2f}s"/>'
        )
    elif level == 3 and h >= 55 and _seeded_rand(f"ant:{seed}") > 0.55:
        bx, by = iso_project(wc, dc, h, ox, oy)
        tx, ty = iso_project(wc, dc, h + 7.5, ox, oy)
        elems.append(f'<line x1="{bx:.1f}" y1="{by:.1f}" x2="{tx:.1f}" y2="{ty:.1f}" stroke="#f9a8d4" stroke-width="0.7" opacity="0.75"/>')
        elems.append(f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="1.0" fill="#fbcfe8" opacity="0.88"/>')

    return elems


def generate_svg(days: list[DayContrib], username: str) -> str:
    stats = compute_stats(days)
    num_weeks = max(d.week_idx for d in days) + 1
    max_count = max((d.count for d in days), default=1)

    # Compute origin so the entire 52-53 x 7 isometric island is balanced in the frame
    grid_span_x = (num_weeks + 7) * STEP_X
    ox = (WIDTH - grid_span_x) / 2.0 + 4.0
    oy = 468.0

    # Group elements in layers
    parts: list[str] = []

    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'width="{WIDTH}" height="{HEIGHT}" role="img" '
        f'aria-label="3D isometric city of GitHub contributions for {html.escape(username)}">'
    )

    # Move moon coordinates definition above <defs> so moonMask references them cleanly
    mx, my = 1096, 86
    # Defs & CSS animations (100% safe for GitHub <img> rendering)
    parts.append(f"""  <defs>
    <linearGradient id="skyGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{THEME['sky_top']}"/>
      <stop offset="52%" stop-color="{THEME['sky_mid']}"/>
      <stop offset="100%" stop-color="{THEME['sky_bottom']}"/>
    </linearGradient>
    <radialGradient id="auroraGlow" cx="62%" cy="46%" r="52%">
      <stop offset="0%" stop-color="#ff2e97" stop-opacity="0.28"/>
      <stop offset="48%" stop-color="#d946ef" stop-opacity="0.14"/>
      <stop offset="100%" stop-color="#09040e" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="cityUnderGlow" cx="50%" cy="56%" r="48%">
      <stop offset="0%" stop-color="#ffb6d9" stop-opacity="0.20"/>
      <stop offset="100%" stop-color="#09040e" stop-opacity="0"/>
    </radialGradient>
    <pattern id="cityDots" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="11" cy="11" r="0.95" fill="#3a1746" opacity="0.42"/>
    </pattern>
    <linearGradient id="slabLeft" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#4a1238"/>
      <stop offset="100%" stop-color="#19061a"/>
    </linearGradient>
    <linearGradient id="slabRight" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#300a28"/>
      <stop offset="100%" stop-color="#0e0311"/>
    </linearGradient>
    <linearGradient id="rimGlow" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#db2777" stop-opacity="0.60"/>
      <stop offset="50%" stop-color="#f9a8d4" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="#ec4899" stop-opacity="0.50"/>
    </linearGradient>
    <linearGradient id="moonGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#fce7f3" stop-opacity="0.95"/>
      <stop offset="100%" stop-color="#ec4899" stop-opacity="0.45"/>
    </linearGradient>
    <radialGradient id="moonHalo" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ff2e97" stop-opacity="0.26"/>
      <stop offset="100%" stop-color="#07030f" stop-opacity="0"/>
    </radialGradient>
    <filter id="softGlow" x="-40%" y="-40%" width="180%" height="180%">
      <feGaussianBlur stdDeviation="2.5" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <mask id="moonMask">
      <rect x="{mx - 30}" y="{my - 30}" width="60" height="60" fill="white"/>
      <circle cx="{mx + 9}" cy="{my - 6}" r="18.5" fill="black"/>
    </mask>
    <clipPath id="cardClip">
      <rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="18"/>
    </clipPath>
    <style>
      .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace; }}
      .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }}
      @keyframes beaconPulse {{
        0%, 100% {{ opacity: 0.25; transform: scale(0.9); }}
        50% {{ opacity: 0.95; transform: scale(1.35); }}
      }}
      @keyframes starTwinkle {{
        0%, 100% {{ opacity: 0.20; }}
        50% {{ opacity: 0.85; }}
      }}
      .beacon-glow {{ animation: beaconPulse 2.8s ease-in-out infinite; transform-box: fill-box; transform-origin: center; }}
      .beacon-core {{ animation: beaconPulse 2.8s ease-in-out infinite; transform-box: fill-box; transform-origin: center; }}
      .star {{ animation: starTwinkle 4.2s ease-in-out infinite; }}
    </style>
  </defs>""")

    # Background clipped card
    parts.append('  <g clip-path="url(#cardClip)">')
    parts.append(f'    <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#skyGrad)"/>')
    parts.append(f'    <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#auroraGlow)"/>')
    parts.append(f'    <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#cityDots)"/>')
    parts.append(f'    <ellipse cx="620" cy="400" rx="520" ry="175" fill="url(#cityUnderGlow)"/>')

    # Subtle horizon blueprint scanlines in deep sky
    for y in range(28, 340, 28):
        parts.append(f'    <line x1="0" y1="{y}" x2="{WIDTH}" y2="{y}" stroke="#9d174d" stroke-width="0.5" opacity="0.09"/>')

    # Starfield (deterministic, avoiding header text area for crisp readability)
    parts.append('    <g id="stars">')
    for i in range(68):
        sx = 25 + _seeded_rand(f"sx:{i}") * (WIDTH - 50)
        sy = 20 + _seeded_rand(f"sy:{i}") * 365
        if sx < 580 and sy < 215:
            continue
        if (sx - mx) ** 2 + (sy - my) ** 2 < 42 ** 2:
            continue
        sr = 0.65 + _seeded_rand(f"sr:{i}") * 1.15
        delay = _seeded_rand(f"sd:{i}") * 5.0
        col = "#f9a8d4" if i % 4 == 0 else "#fce7f3"
        parts.append(
            f'      <circle cx="{sx:.1f}" cy="{sy:.1f}" r="{sr:.2f}" fill="{col}" '
            f'class="star" style="animation-delay:{delay:.2f}s"/>'
        )
    parts.append("    </g>")

    # Emerald crescent moon in upper-right open sky (masked so cutout is truly transparent)
    mx, my = 1096, 86
    parts.append(f'    <circle cx="{mx}" cy="{my}" r="58" fill="url(#moonHalo)"/>')
    parts.append(f'    <circle cx="{mx}" cy="{my}" r="22" fill="url(#moonGrad)" mask="url(#moonMask)"/>')

    # Isometric city foundation island slab
    c_bl = iso_project(0, 0, 0, ox, oy)
    c_fl = iso_project(0, 7, 0, ox, oy)
    c_fr = iso_project(num_weeks, 7, 0, ox, oy)
    c_br = iso_project(num_weeks, 0, 0, ox, oy)

    sb_bl = iso_project(0, 0, -BASE_THICKNESS, ox, oy)
    sb_fl = iso_project(0, 7, -BASE_THICKNESS, ox, oy)
    sb_fr = iso_project(num_weeks, 7, -BASE_THICKNESS, ox, oy)

    # Drop shadow beneath floating city island
    sh_pts = [
        iso_project(-0.4, -0.4, -BASE_THICKNESS - 14, ox, oy),
        iso_project(-0.4, 7.5, -BASE_THICKNESS - 14, ox, oy),
        iso_project(num_weeks + 0.4, 7.5, -BASE_THICKNESS - 14, ox, oy),
        iso_project(num_weeks + 0.4, -0.4, -BASE_THICKNESS - 14, ox, oy),
    ]
    parts.append(f'    <polygon points="{pts(sh_pts)}" fill="#000000" opacity="0.52"/>')

    # Island base faces
    parts.append('    <g id="foundation">')
    parts.append(f'      <polygon points="{pts((sb_bl, sb_fl, c_fl, c_bl))}" fill="url(#slabLeft)" stroke="#831843" stroke-width="0.6"/>')
    parts.append(f'      <polygon points="{pts((sb_fl, sb_fr, c_fr, c_fl))}" fill="url(#slabRight)" stroke="#831843" stroke-width="0.6"/>')
    parts.append(f'      <polygon points="{pts((c_bl, c_br, c_fr, c_fl))}" fill="{THEME["grid_top"]}" stroke="#9d174d" stroke-width="0.7"/>')

    # Neon circuit accent line along the lower edge of the floating island
    parts.append(f'      <polyline points="{pts((c_bl, c_fl, c_fr))}" fill="none" stroke="url(#rimGlow)" stroke-width="1.4" opacity="0.88"/>')
    mid_bl = iso_project(0, 0, -BASE_THICKNESS * 0.52, ox, oy)
    mid_fl = iso_project(0, 7, -BASE_THICKNESS * 0.52, ox, oy)
    mid_fr = iso_project(num_weeks, 7, -BASE_THICKNESS * 0.52, ox, oy)
    parts.append(f'      <polyline points="{pts((mid_bl, mid_fl, mid_fr))}" fill="none" stroke="#ec4899" stroke-width="0.7" opacity="0.45"/>')

    # Subtle street grid & brighter avenue lines at month boundaries
    week_first_month: dict[int, dt.date] = {}
    for d in days:
        if d.week_idx not in week_first_month or d.date < week_first_month[d.week_idx]:
            week_first_month[d.week_idx] = d.date

    for w in range(num_weeks + 1):
        p1 = iso_project(w, 0, 0.05, ox, oy)
        p2 = iso_project(w, 7, 0.05, ox, oy)
        is_avenue = w > 0 and w < num_weeks and week_first_month[w].month != week_first_month[w - 1].month
        stroke = THEME["road_avenue"] if is_avenue else THEME["road"]
        sw = 1.0 if is_avenue else 0.55
        parts.append(f'      <line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" stroke="{stroke}" stroke-width="{sw}"/>')

    for di in range(8):
        p1 = iso_project(0, di, 0.05, ox, oy)
        p2 = iso_project(num_weeks, di, 0.05, ox, oy)
        parts.append(f'      <line x1="{p1[0]:.1f}" y1="{p1[1]:.1f}" x2="{p2[0]:.1f}" y2="{p2[1]:.1f}" stroke="{THEME["road"]}" stroke-width="0.5"/>')

    parts.append("    </g>")

    # Buildings sorted strictly back-to-front for our projection (sy increases with d - w):
    # Back = low (d - w), i.e., high w & low d. Front = high (d - w), i.e., low w & high d.
    sorted_days = sorted(days, key=lambda day: (day.day_idx - day.week_idx, day.day_idx, -day.week_idx))
    parts.append('    <g id="city-buildings">')
    for day in sorted_days:
        for line in render_building(day, max_count, ox, oy):
            parts.append(f"      {line}")
    parts.append("    </g>")

    # Subtle avenue streetlights along the unobstructed front edge (d = 7)
    parts.append('    <g id="avenue-lights">')
    for w in range(1, num_weeks, 2):
        lx, ly = iso_project(w, 6.96, 0.8, ox, oy)
        parts.append(f'      <circle cx="{lx:.1f}" cy="{ly:.1f}" r="1.6" fill="#ff2e97" opacity="0.28"/>')
        parts.append(f'      <circle cx="{lx:.1f}" cy="{ly:.1f}" r="0.7" fill="#fce7f3" opacity="0.78"/>')
    parts.append("    </g>")

    # Month labels neatly spaced along the unobstructed front-right avenue (d = 7)
    parts.append('    <g id="month-labels" class="mono" font-size="10.5" font-weight="600" letter-spacing="0.8">')
    last_label_w = -99
    prev_month = None
    angle_deg = math.degrees(math.atan2(-STEP_Y, STEP_X))
    for w in range(num_weeks):
        first_d = week_first_month[w]
        # Skip a tiny partial opening month (e.g. final days of prior year) so Jan isn't crowded out
        if prev_month is None:
            # Count how many consecutive weeks share this opening month
            run = 0
            for ww in range(w, num_weeks):
                if week_first_month[ww].month == first_d.month:
                    run += 1
                else:
                    break
            prev_month = first_d.month
            if run >= 3:
                lx, ly = iso_project(w + 0.5, 7.6, -BASE_THICKNESS - 11.5, ox, oy)
                parts.append(
                    f'      <text x="{lx:.1f}" y="{ly:.1f}" fill="#f472b6" opacity="0.84" '
                    f'text-anchor="start" transform="rotate({angle_deg:.2f} {lx:.1f} {ly:.1f})">'
                    f'{first_d.strftime("%b").upper()}</text>'
                )
                last_label_w = w
            continue
        if first_d.month != prev_month and (w - last_label_w) >= 3:
            lx, ly = iso_project(w + 0.5, 7.6, -BASE_THICKNESS - 11.5, ox, oy)
            parts.append(
                f'      <text x="{lx:.1f}" y="{ly:.1f}" fill="#f472b6" opacity="0.84" '
                f'text-anchor="start" transform="rotate({angle_deg:.2f} {lx:.1f} {ly:.1f})">'
                f'{first_d.strftime("%b").upper()}</text>'
            )
            last_label_w = w
        prev_month = first_d.month
    parts.append("    </g>")

    # "TODAY" marker pin floating cleanly above the latest contribution day
    latest = max(days, key=lambda d: d.date)
    latest_h = calc_height(latest.count, max_count)
    pin_base_x, pin_base_y = iso_project(latest.week_idx + 0.5, latest.day_idx + 0.5, latest_h + (20 if latest.level == 4 else 6), ox, oy)
    tx, ty = pin_base_x, pin_base_y - 18
    parts.append('    <g id="today-marker" class="mono">')
    parts.append(f'      <line x1="{tx:.1f}" y1="{ty + 2:.1f}" x2="{pin_base_x:.1f}" y2="{pin_base_y - 2:.1f}" stroke="#f9a8d4" stroke-width="0.9" stroke-dasharray="2,2" opacity="0.82"/>')
    parts.append(f'      <circle cx="{pin_base_x:.1f}" cy="{pin_base_y - 2:.1f}" r="1.8" fill="#f9a8d4" opacity="0.92"/>')
    parts.append(f'      <rect x="{tx - 24:.1f}" y="{ty - 14:.1f}" width="48" height="15" rx="4" fill="#500724" stroke="#f472b6" stroke-width="0.85" opacity="0.96"/>')
    parts.append(f'      <text x="{tx:.1f}" y="{ty - 3.5:.1f}" fill="#fdf2f8" font-size="8.5" font-weight="700" text-anchor="middle" letter-spacing="0.8">TODAY</text>')
    parts.append("    </g>")

    # Top-left title matching reference ~/year-in-code card style
    start_lbl = stats["start_date"].strftime("%b %Y")
    end_lbl = stats["end_date"].strftime("%b %Y")
    parts.append(f"""    <g id="header">
      <text x="42" y="50" class="mono" font-size="15.5" font-weight="700" fill="#ffb6d9" letter-spacing="0.4">~/year-in-code</text>
      <text x="42" y="88" class="sans" font-size="29" font-weight="800" fill="#fdf2f8" letter-spacing="-0.4">3D Contribution City</text>
      <text x="42" y="112" class="mono" font-size="12" fill="#ff85c0" opacity="0.88">@{html.escape(username)}  ·  {start_lbl} — {end_lbl}</text>
      <rect x="42" y="124" width="66" height="3.5" rx="1.75" fill="#ff2e97"/>
    </g>""")

    # Stats HUD row right beneath the header (compact glass cards in open upper-left sky)
    stat_items = [
        ("TOTAL", f"{stats['total']:,}"),
        ("ACTIVE DAYS", f"{stats['active_days']}"),
        ("MAX / DAY", f"{stats['best_count']}"),
        ("LONGEST", f"{stats['longest_streak']}d"),
        ("STREAK", f"{stats['current_streak']}d"),
    ]
    parts.append('    <g id="stats-cards" class="mono">')
    card_x = 42
    card_y = 144
    card_w = 104
    card_gap = 10
    for label, value in stat_items:
        parts.append(
            f'      <rect x="{card_x}" y="{card_y}" width="{card_w}" height="52" rx="10" '
            f'fill="#190a28" fill-opacity="0.86" stroke="#3f1749" stroke-width="1"/>'
        )
        parts.append(f'      <text x="{card_x + 12}" y="{card_y + 19}" font-size="8.8" fill="#ffb6d9" letter-spacing="0.9" opacity="0.9">{label}</text>')
        parts.append(f'      <text x="{card_x + 12}" y="{card_y + 40}" font-size="18" font-weight="700" fill="#fdf2f8">{value}</text>')
        card_x += card_w + card_gap
    parts.append("    </g>")

    # Bottom-right legend card
    parts.append(f"""    <g id="legend" class="mono">
      <rect x="822" y="556" width="336" height="46" rx="10" fill="#190a28" fill-opacity="0.88" stroke="#3f1749" stroke-width="1"/>
      <text x="840" y="583" font-size="9.5" fill="#ffb6d9" letter-spacing="0.9" opacity="0.9">ELEVATION</text>
      <text x="920" y="583" font-size="9" fill="#d8b4cc" opacity="0.75">0</text>
      <rect x="935" y="572" width="14" height="14" rx="2.5" fill="#1c0a29" stroke="#5b1d5e" stroke-width="0.7"/>
      <rect x="955" y="570" width="14" height="16" rx="2.5" fill="#6f1140" stroke="#ff2e97" stroke-width="0.6"/>
      <rect x="975" y="567" width="14" height="19" rx="2.5" fill="#be1868" stroke="#ff5ca8" stroke-width="0.6"/>
      <rect x="995" y="564" width="14" height="22" rx="2.5" fill="#ff4da6" stroke="#ffb6d9" stroke-width="0.6"/>
      <rect x="1015" y="560" width="14" height="26" rx="2.5" fill="#ffcce6" stroke="#ffffff" stroke-width="0.6"/>
      <text x="1038" y="583" font-size="9" fill="#fdf2f8" opacity="0.9">{stats['best_count']} peak</text>
      <text x="1142" y="583" font-size="8.5" fill="#ffb6d9" text-anchor="end" opacity="0.8">({stats['best_date']})</text>
    </g>""")

    # Bottom-left subtle footer stamp matching reference caption style
    updated_str = stats["end_date"].strftime("%d %b %Y")
    parts.append(
        f'    <text x="42" y="584" class="mono" font-size="10.5" fill="#b388a8" opacity="0.82">'
        f'one building per day · taller = more contributions · updated {updated_str}</text>'
    )

    parts.append("  </g>")
    # Crisp outer rounded border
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
        source = "input-json"
    else:
        days, source = fetch_contributions(username)

    svg = generate_svg(days, username)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(svg, encoding="utf-8")

    total = sum(d.count for d in days)
    print(f"Generated {output_path} for '{username}' ({len(days)} days, {total} contributions, source={source}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
