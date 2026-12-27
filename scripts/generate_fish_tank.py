#!/usr/bin/env python3
"""Generate an animated baby-pink / neon cyberpunk fish-tank SVG of GitHub contributions.

The fish swims through empty (0-contribution) days and eats the food pellets in them,
while every day with contributions stays lit.
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

# Reuse contribution fetching & types from generate_city.py
sys.path.insert(0, str(Path(__file__).resolve().parent))
from generate_city import DayContrib, DEFAULT_USERNAME, fetch_contributions, load_contributions_from_json  # noqa: E402

DEFAULT_OUTPUT = "assets/fish.svg"

WIDTH = 1200
HEIGHT = 296

# Grid layout (53 weeks x 7 days centered inside 1200px card)
CELL = 16.5
GAP = 4.5
STEP = CELL + GAP  # 21.0px

# Baby pink / neon cyberpunk pink palette
COLORS = {
    "bg_top": "#160824",
    "bg_bot": "#09040e",
    "border": "#3f1749",
    "dot": "#3a1746",
    "title": "#ffb6d9",
    "muted": "#b388a8",
    "empty_cell": "#1a0a27",
    "empty_stroke": "#331445",
    "food_core": "#ffcce6",
    "food_glow": "#ff4da6",
    "levels": {
        1: "#701140",
        2: "#be1868",
        3: "#ff4da6",
        4: "#ffb6d9",
    },
    "fish_body": "#ff4da6",
    "fish_belly": "#ffcce6",
    "fish_fin": "#ff2e97",
    "fish_eye": "#09040e",
}


def build_fish_svg(days: list[DayContrib], username: str) -> str:
    num_weeks = max((d.week_idx for d in days), default=52) + 1
    grid_w = num_weeks * STEP - GAP
    grid_x = (WIDTH - grid_w) / 2.0
    grid_y = 78.0

    ordered = sorted(days, key=lambda d: (d.week_idx, d.day_idx))
    active_days = sum(1 for d in ordered if d.count > 0)
    total_contribs = sum(d.count for d in ordered)
    empty_days = [d for d in ordered if d.count == 0]

    # Build a smooth serpentine path through all empty cells (top-to-bottom on even weeks, bottom-to-top on odd)
    serpentine_empty: list[DayContrib] = []
    by_week: dict[int, list[DayContrib]] = {}
    for d in empty_days:
        by_week.setdefault(d.week_idx, []).append(d)
    for w in sorted(by_week):
        col = sorted(by_week[w], key=lambda x: x.day_idx, reverse=(w % 2 == 1))
        serpentine_empty.extend(col)

    # Animation duration scales gently with number of empty days
    dur = max(24.0, min(46.0, len(serpentine_empty) * 0.14))

    # Build path points & keyTimes for fish movement + flip direction
    path_coords: list[tuple[float, float]] = []
    eat_fraction: dict[tuple[int, int], float] = {}

    if serpentine_empty:
        n = len(serpentine_empty)
        for idx, d in enumerate(serpentine_empty):
            cx = grid_x + d.week_idx * STEP + CELL / 2.0
            cy = grid_y + d.day_idx * STEP + CELL / 2.0
            path_coords.append((cx, cy))
            eat_fraction[(d.week_idx, d.day_idx)] = idx / max(1, n - 1)
    else:
        # Fallback: swim across the center if all 365 days are active
        path_coords = [(grid_x + 10, grid_y + 3.5 * STEP), (grid_x + grid_w - 10, grid_y + 3.5 * STEP)]

    # SVG path string for animateMotion
    motion_d = "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in path_coords)
    # Close loop smoothly back to start
    if len(path_coords) > 2:
        motion_d += f" L {path_coords[0][0]:.1f},{path_coords[0][1]:.1f}"

    parts: list[str] = []
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {HEIGHT}" '
        f'width="{WIDTH}" height="{HEIGHT}" role="img" '
        f'aria-label="Fish tank: a neon-pink fish swims through empty days of {username}\'s contribution graph and eats the food in them, while every commit day stays.">'
    )

    parts.append(f"""  <defs>
    <linearGradient id="tankBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{COLORS['bg_top']}"/>
      <stop offset="100%" stop-color="{COLORS['bg_bot']}"/>
    </linearGradient>
    <linearGradient id="rayGrad" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#ff4da6" stop-opacity="0.11"/>
      <stop offset="100%" stop-color="#09040e" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="fishGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ff4da6" stop-opacity="0.38"/>
      <stop offset="100%" stop-color="#ff4da6" stop-opacity="0"/>
    </radialGradient>
    <pattern id="tankDots" width="22" height="22" patternUnits="userSpaceOnUse">
      <circle cx="11" cy="11" r="0.95" fill="{COLORS['dot']}" opacity="0.4"/>
    </pattern>
    <clipPath id="tankClip">
      <rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="18"/>
    </clipPath>
    <style>
      .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace; }}
      .sans {{ font-family: "Segoe UI", "Inter", system-ui, -apple-system, sans-serif; }}
    </style>
  </defs>""")

    parts.append('  <g clip-path="url(#tankClip)">')
    parts.append(f'    <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#tankBg)"/>')
    parts.append(f'    <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#tankDots)"/>')

    # Subtle diagonal underwater light rays
    parts.append('    <g id="light-rays">')
    parts.append('      <polygon points="160,0 280,0 380,296 220,296" fill="url(#rayGrad)"/>')
    parts.append('      <polygon points="500,0 640,0 760,296 580,296" fill="url(#rayGrad)"/>')
    parts.append('      <polygon points="880,0 1000,0 1120,296 960,296" fill="url(#rayGrad)"/>')
    parts.append('    </g>')

    # Header
    parts.append(f'    <text x="38" y="44" class="mono" font-size="16" font-weight="700" fill="{COLORS["title"]}">~/fish-tank</text>')
    parts.append(
        f'    <text x="{WIDTH - 38}" y="44" class="mono" font-size="13.5" fill="{COLORS["muted"]}" text-anchor="end">'
        f'the fish only eats empty days. the commits stay.</text>'
    )

    # Grid of contribution cells + food pellets on empty days
    parts.append('    <g id="contrib-grid">')
    for d in ordered:
        x = grid_x + d.week_idx * STEP
        y = grid_y + d.day_idx * STEP
        if d.count > 0:
            lvl = max(1, min(4, d.level))
            fill = COLORS["levels"][lvl]
            parts.append(f'      <rect x="{x:.1f}" y="{y:.1f}" width="{CELL}" height="{CELL}" rx="3.5" fill="{fill}"/>')
        else:
            cx = x + CELL / 2.0
            cy = y + CELL / 2.0
            parts.append(
                f'      <rect x="{x:.1f}" y="{y:.1f}" width="{CELL}" height="{CELL}" rx="3.5" '
                f'fill="{COLORS["empty_cell"]}" stroke="{COLORS["empty_stroke"]}" stroke-width="0.6"/>'
            )
            frac = eat_fraction.get((d.week_idx, d.day_idx), 0.5)
            # Keep food visible until fish reaches frac, then fade out, then reappear at end of cycle
            t_eat = max(0.01, min(0.96, frac * 0.94))
            t_after = min(0.975, t_eat + 0.012)
            parts.append(
                f'      <circle cx="{cx:.1f}" cy="{cy:.1f}" r="2.7" fill="{COLORS["food_core"]}">'
                f'<animate attributeName="opacity" values="0.92;0.92;0;0;0.92" '
                f'keyTimes="0;{t_eat:.4f};{t_after:.4f};0.985;1" dur="{dur:.1f}s" repeatCount="indefinite"/>'
                f'<animate attributeName="r" values="2.7;2.7;0.2;0.2;2.7" '
                f'keyTimes="0;{t_eat:.4f};{t_after:.4f};0.985;1" dur="{dur:.1f}s" repeatCount="indefinite"/>'
                f'</circle>'
            )
    parts.append('    </g>')

    # Ambient rising bubbles
    parts.append('    <g id="bubbles">')
    for bx, delay, b_dur, br in [(140, 0.0, 6.2, 2.5), (420, 1.8, 7.4, 2.0), (760, 0.9, 5.8, 3.0), (1040, 2.7, 6.8, 2.2)]:
        parts.append(
            f'      <circle cx="{bx}" cy="240" r="{br}" fill="none" stroke="#ffb6d9" stroke-width="0.9" opacity="0.45">'
            f'<animate attributeName="cy" values="248;58" dur="{b_dur}s" begin="{delay}s" repeatCount="indefinite"/>'
            f'<animate attributeName="opacity" values="0;0.5;0.45;0" keyTimes="0;0.15;0.85;1" dur="{b_dur}s" begin="{delay}s" repeatCount="indefinite"/>'
            f'</circle>'
        )
    parts.append('    </g>')

    # Animated swimming fish (auto-rotates along its path)
    parts.append('    <g id="fish">')
    parts.append('      <g>')
    parts.append(
        f'        <animateMotion path="{motion_d}" dur="{dur:.1f}s" rotate="auto" repeatCount="indefinite"/>'
    )
    parts.append('        <circle cx="0" cy="0" r="18" fill="url(#fishGlow)"/>')
    # Tail fin (wagging via animateTransform)
    parts.append(
        f'        <polygon points="-9,0 -18,-7 -16,0 -18,7" fill="{COLORS["fish_fin"]}">'
        f'<animateTransform attributeName="transform" type="rotate" values="-14 -9 0;14 -9 0;-14 -9 0" dur="0.45s" repeatCount="indefinite"/>'
        f'</polygon>'
    )
    # Dorsal & pectoral fins
    parts.append(f'        <path d="M -3,-6 Q 1,-12 5,-5 Z" fill="{COLORS["fish_fin"]}"/>')
    parts.append(f'        <path d="M -2,5 Q 1,10 5,4 Z" fill="{COLORS["fish_fin"]}" opacity="0.85"/>')
    # Fish body
    parts.append(f'        <ellipse cx="1" cy="0" rx="11" ry="6.8" fill="{COLORS["fish_body"]}" stroke="#ffcce6" stroke-width="0.8"/>')
    parts.append(f'        <ellipse cx="2.5" cy="1.8" rx="6.5" ry="3.2" fill="{COLORS["fish_belly"]}" opacity="0.55"/>')
    # Eye
    parts.append('        <circle cx="7.2" cy="-1.6" r="2.1" fill="#ffffff"/>')
    parts.append(f'        <circle cx="7.8" cy="-1.6" r="1.1" fill="{COLORS["fish_eye"]}"/>')
    parts.append('      </g>')
    parts.append('    </g>')

    # Bottom stats bar
    parts.append(
        f'    <text x="38" y="{HEIGHT - 24}" class="mono" font-size="13" fill="{COLORS["muted"]}">'
        f'{active_days} active days · {total_contribs:,} contributions · {len(empty_days)} empty days of fish food</text>'
    )
    parts.append(
        f'    <text x="{WIDTH - 38}" y="{HEIGHT - 24}" class="mono" font-size="13" fill="{COLORS["muted"]}" text-anchor="end">'
        f'refilled daily</text>'
    )

    parts.append('  </g>')
    parts.append(
        f'  <rect x="0.75" y="0.75" width="{WIDTH - 1.5}" height="{HEIGHT - 1.5}" rx="18" '
        f'fill="none" stroke="{COLORS["border"]}" stroke-width="1.2"/>'
    )
    parts.append('</svg>\n')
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

    svg = build_fish_svg(days, username)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(svg, encoding="utf-8")
    empty_count = sum(1 for d in days if d.count == 0)
    print(f"Generated {output_path} for '{username}' ({len(days)} days, {empty_count} empty days, source={source}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
