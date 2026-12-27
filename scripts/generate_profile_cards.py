#!/usr/bin/env python3
"""Generate cohesive baby-pink / neon cyberpunk SVG profile cards for GitHub README."""

from __future__ import annotations

import html
import re
from pathlib import Path


OUT_DIR = Path("assets")
ICON_CACHE = Path(
    r"C:\Users\Kanishka\.gemini\antigravity\brain\7214c7b6-54bc-47bc-beb0-857f652b4474\scratch\icons"
)

# Shared baby pink / neon cyberpunk pink palette
P = {
    "bg_deep": "#09040e",       # Deep cyberpunk plum-black canvas
    "card": "#140821",          # Main card base
    "card_hi": "#1e0c30",       # Elevated card stop
    "dot": "#3a1746",           # Subtle dot-grid pattern
    "border": "#3f1749",        # Card outer border
    "border_glow": "#ff4da6",   # Highlight border
    "baby": "#ffb6d9",          # Baby pink (primary light accent)
    "soft": "#ffcce6",          # Extra soft baby pink
    "neon": "#ff2e97",          # Neon cyberpunk pink
    "hot": "#ff5ca8",           # Vibrant hot pink
    "orchid": "#d946ef",        # Subtle magenta-violet orb glow
    "rose": "#fb7185",          # Warm accent dot
    "text": "#fdf2f8",          # Crisp near-white blush text
    "muted": "#d8b4cc",         # Soft muted body text
    "dim": "#b388a8",           # Subtle secondary label
    "ink": "#1a0621",           # Dark text inside baby-pink pills
}

COMMON_STYLE = """
    .sans { font-family: "Segoe UI", "Inter", system-ui, -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif; }
    .mono { font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace; }
"""


def dot_pattern(pid: str, color: str = P["dot"], size: int = 22, r: float = 1.0, op: float = 0.55) -> str:
    return (
        f'<pattern id="{pid}" width="{size}" height="{size}" patternUnits="userSpaceOnUse">'
        f'<circle cx="{size / 2}" cy="{size / 2}" r="{r}" fill="{color}" opacity="{op}"/>'
        f"</pattern>"
    )


def card_frame(w: int, h: int, rx: int = 18) -> str:
    return (
        f'<rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="{rx}" '
        f'fill="none" stroke="{P["border"]}" stroke-width="1.2"/>'
    )


def build_hero() -> str:
    w, h = 1200, 400
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Kanishka Gupta. Software Engineer building full-stack systems and open source.">
  <defs>
    <linearGradient id="heroBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#170926"/>
      <stop offset="55%" stop-color="#11061c"/>
      <stop offset="100%" stop-color="#0b0413"/>
    </linearGradient>
    <radialGradient id="orbTop" cx="24%" cy="16%" r="48%">
      <stop offset="0%" stop-color="{P['neon']}" stop-opacity="0.46"/>
      <stop offset="52%" stop-color="{P['orchid']}" stop-opacity="0.20"/>
      <stop offset="100%" stop-color="#0b0413" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="orbBottom" cx="50%" cy="98%" r="36%">
      <stop offset="0%" stop-color="{P['baby']}" stop-opacity="0.38"/>
      <stop offset="55%" stop-color="{P['hot']}" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#0b0413" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="orbRight" cx="79%" cy="54%" r="38%">
      <stop offset="0%" stop-color="{P['hot']}" stop-opacity="0.34"/>
      <stop offset="52%" stop-color="{P['orchid']}" stop-opacity="0.15"/>
      <stop offset="100%" stop-color="#0b0413" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="centerGlow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{P['baby']}" stop-opacity="0.58"/>
      <stop offset="100%" stop-color="{P['neon']}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="pillGrad" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{P['baby']}"/>
      <stop offset="100%" stop-color="{P['hot']}"/>
    </linearGradient>
    {dot_pattern("heroDots", P["dot"], 20, 1.05, 0.5)}
    <clipPath id="heroClip">
      <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="20"/>
    </clipPath>
    <style>
      {COMMON_STYLE}
      @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0.15; }} }}
      @keyframes spinSlow {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
      @keyframes spinRev {{ from {{ transform: rotate(360deg); }} to {{ transform: rotate(0deg); }} }}
      @keyframes pulseSoft {{ 0%, 100% {{ opacity: 0.65; }} 50% {{ opacity: 1; }} }}
      .cursor {{ animation: blink 1.15s steps(1) infinite; }}
      .orbit1 {{ transform-origin: 940px 200px; animation: spinSlow 24s linear infinite; }}
      .orbit2 {{ transform-origin: 940px 200px; animation: spinRev 34s linear infinite; }}
      .pulse {{ animation: pulseSoft 3.2s ease-in-out infinite; }}
    </style>
  </defs>

  <g clip-path="url(#heroClip)">
    <rect width="{w}" height="{h}" fill="url(#heroBg)"/>
    <rect width="{w}" height="{h}" fill="url(#orbTop)"/>
    <rect width="{w}" height="{h}" fill="url(#orbBottom)"/>
    <rect width="{w}" height="{h}" fill="url(#orbRight)"/>
    <rect width="{w}" height="{h}" fill="url(#heroDots)"/>

    <!-- Concentric neon orbital graphic (matching reference right-side centerpiece) -->
    <g>
      <circle cx="940" cy="200" r="172" fill="none" stroke="{P['baby']}" stroke-width="0.9" opacity="0.16" stroke-dasharray="4 6"/>
      <circle cx="940" cy="200" r="132" fill="none" stroke="{P['hot']}" stroke-width="1.0" opacity="0.26"/>
      <circle cx="940" cy="200" r="92" fill="none" stroke="{P['baby']}" stroke-width="1.0" opacity="0.34"/>
      <circle cx="940" cy="200" r="56" fill="url(#centerGlow)" class="pulse"/>

      <g class="orbit1">
        <circle cx="940" cy="68" r="6.5" fill="{P['baby']}"/>
        <circle cx="940" cy="68" r="11" fill="{P['baby']}" opacity="0.22"/>
      </g>
      <g class="orbit2">
        <circle cx="1102" cy="144" r="5" fill="{P['neon']}"/>
        <circle cx="776" cy="250" r="4" fill="{P['soft']}"/>
        <circle cx="814" cy="96" r="4.5" fill="{P['rose']}"/>
      </g>

      <circle cx="940" cy="200" r="31" fill="url(#pillGrad)"/>
      <text x="940" y="207" class="mono" font-size="18" font-weight="800" fill="{P['ink']}" text-anchor="middle">&lt;/&gt;</text>
    </g>

    <!-- Left hero text -->
    <g transform="translate(64, 0)">
      <text x="0" y="106" class="mono" font-size="22" font-weight="700" fill="{P['baby']}">~ $</text>
      <rect x="56" y="85" width="13" height="25" rx="2" fill="{P['neon']}" class="cursor"/>

      <text x="0" y="198" class="sans" font-size="76" font-weight="800" fill="{P['text']}" letter-spacing="-1.6">Kanishka Gupta</text>

      <text x="0" y="246" class="sans" font-size="24" font-weight="500" fill="#f3dce9">
        Software engineer <tspan fill="{P['hot']}" font-weight="700">/</tspan> full-stack systems <tspan fill="{P['hot']}" font-weight="700">/</tspan> open source
      </text>

      <!-- Handle pill -->
      <rect x="0" y="278" width="242" height="44" rx="22" fill="url(#pillGrad)"/>
      <text x="121" y="306" class="mono" font-size="15.5" font-weight="700" fill="{P['ink']}" text-anchor="middle">@kanishka-2007-tech</text>

      <!-- Status pill -->
      <rect x="258" y="278" width="232" height="44" rx="22" fill="#180a26" fill-opacity="0.72" stroke="#5b2060" stroke-width="1.2"/>
      <circle cx="282" cy="300" r="5" fill="{P['baby']}"/>
      <text x="298" y="306" class="sans" font-size="15.5" font-weight="500" fill="{P['text']}">GSSoC'26 contributor</text>
    </g>
  </g>
  {card_frame(w, h, 20)}
</svg>
"""


def build_about() -> str:
    w, h = 1200, 326
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="About Kanishka Gupta">
  <defs>
    <linearGradient id="aboutBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#170926"/>
      <stop offset="100%" stop-color="#0c0514"/>
    </linearGradient>
    <radialGradient id="aboutOrb1" cx="88%" cy="18%" r="42%">
      <stop offset="0%" stop-color="{P['neon']}" stop-opacity="0.44"/>
      <stop offset="55%" stop-color="{P['orchid']}" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#0c0514" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="aboutOrb2" cx="88%" cy="94%" r="36%">
      <stop offset="0%" stop-color="{P['baby']}" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="#0c0514" stop-opacity="0"/>
    </radialGradient>
    {dot_pattern("aboutDots", P["dot"], 22, 1.0, 0.45)}
    <clipPath id="aboutClip">
      <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="18"/>
    </clipPath>
    <style>{COMMON_STYLE}</style>
  </defs>

  <g clip-path="url(#aboutClip)">
    <rect width="{w}" height="{h}" fill="url(#aboutBg)"/>
    <rect width="{w}" height="{h}" fill="url(#aboutOrb1)"/>
    <rect width="{w}" height="{h}" fill="url(#aboutOrb2)"/>
    <rect width="{w}" height="{h}" fill="url(#aboutDots)"/>

    <g transform="translate(56, 0)">
      <text x="0" y="54" class="mono" font-size="16" font-weight="600" fill="{P['baby']}" letter-spacing="0.4">~/about</text>

      <text x="0" y="106" class="sans" font-size="36" font-weight="800" fill="{P['text']}" letter-spacing="-0.6">I build dependable products with clean code.</text>
      <rect x="0" y="124" width="96" height="5" rx="2.5" fill="{P['baby']}"/>

      <text x="0" y="168" class="sans" font-size="19" fill="{P['muted']}">I'm a B.Tech Computer Science student focused on growing into a strong software engineer.</text>
      <text x="0" y="198" class="sans" font-size="19" fill="{P['muted']}">I like turning ideas into reliable products through thoughtful UI, solid backend logic,</text>
      <text x="0" y="228" class="sans" font-size="19" fill="{P['muted']}">data structures &amp; algorithms, and active open-source collaboration.</text>

      <circle cx="8" cy="272" r="6" fill="{P['hot']}"/>
      <text x="26" y="278" class="sans" font-size="18" font-weight="700" fill="{P['text']}">Right now: <tspan font-weight="500" fill="#f3dce9">building </tspan><tspan fill="{P['baby']}" font-weight="700">full-stack systems</tspan><tspan font-weight="500" fill="#f3dce9"> and contributing to open source.</tspan></text>
    </g>
  </g>
  {card_frame(w, h, 18)}
</svg>
"""


def build_link_card(label: str, handle: str, icon_svg: str, accent: str) -> str:
    w, h = 390, 84
    safe_label = html.escape(label)
    safe_handle = html.escape(handle)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{safe_label} {safe_handle}">
  <defs>
    <linearGradient id="lkBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#190a28"/>
      <stop offset="100%" stop-color="#0d0516"/>
    </linearGradient>
    <clipPath id="lkClip">
      <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="15"/>
    </clipPath>
    <style>{COMMON_STYLE}</style>
  </defs>
  <g clip-path="url(#lkClip)">
    <rect width="{w}" height="{h}" fill="url(#lkBg)"/>
    <rect x="20" y="18" width="48" height="48" rx="12" fill="{accent}" fill-opacity="0.14" stroke="{accent}" stroke-opacity="0.48" stroke-width="1.1"/>
    <g transform="translate(32, 30)">{icon_svg}</g>
    <text x="84" y="34" class="sans" font-size="13.5" font-weight="500" fill="{P['dim']}">{safe_label}</text>
    <text x="84" y="57" class="sans" font-size="19" font-weight="700" fill="{P['text']}">{safe_handle}</text>
    <text x="{w - 24}" y="48" class="mono" font-size="18" font-weight="700" fill="{accent}" text-anchor="end">-&gt;</text>
  </g>
  {card_frame(w, h, 15)}
</svg>
"""


def build_header_work() -> str:
    w, h = 1200, 64
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Featured work">
  <defs>
    <linearGradient id="hwBg" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#190a28"/>
      <stop offset="100%" stop-color="#0d0516"/>
    </linearGradient>
    <clipPath id="hwClip">
      <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="15"/>
    </clipPath>
    <style>{COMMON_STYLE}</style>
  </defs>
  <g clip-path="url(#hwClip)">
    <rect width="{w}" height="{h}" fill="url(#hwBg)"/>
    <text x="28" y="38" class="mono" font-size="16" font-weight="700" fill="{P['baby']}" letter-spacing="0.3">~/featured-work</text>
    <rect x="0" y="59" width="236" height="5" rx="2.5" fill="{P['neon']}"/>
    <text x="{w - 28}" y="38" class="sans" font-size="15" font-weight="500" fill="{P['dim']}" text-anchor="end">things I built and keep shipping</text>
  </g>
  {card_frame(w, h, 15)}
</svg>
"""


def build_project_card(title: str, line1: str, line2: str, lang: str, lang_color: str, corner_color: str) -> str:
    w, h = 580, 190
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{html.escape(title)}: {html.escape(line1)} {html.escape(line2)}">
  <defs>
    <linearGradient id="pjBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#1a0a2a"/>
      <stop offset="100%" stop-color="#0c0514"/>
    </linearGradient>
    {dot_pattern("pjDots", P["dot"], 22, 0.9, 0.35)}
    <clipPath id="pjClip">
      <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="16"/>
    </clipPath>
    <style>{COMMON_STYLE}</style>
  </defs>
  <g clip-path="url(#pjClip)">
    <rect width="{w}" height="{h}" fill="url(#pjBg)"/>
    <rect width="{w}" height="{h}" fill="url(#pjDots)"/>
    <!-- Subtle curved corner accent quadrant matching reference layout -->
    <circle cx="{w - 22}" cy="12" r="106" fill="{corner_color}" opacity="0.14"/>
    <circle cx="{w - 22}" cy="12" r="106" fill="none" stroke="{corner_color}" stroke-opacity="0.22" stroke-width="1"/>

    <text x="32" y="54" class="sans" font-size="28" font-weight="800" fill="{P['text']}" letter-spacing="-0.4">{html.escape(title)}</text>
    <text x="32" y="92" class="sans" font-size="16.5" fill="{P['muted']}">{html.escape(line1)}</text>
    <text x="32" y="116" class="sans" font-size="16.5" fill="{P['muted']}">{html.escape(line2)}</text>

    <circle cx="38" cy="156" r="6" fill="{lang_color}"/>
    <text x="54" y="162" class="sans" font-size="16" font-weight="600" fill="#f3dce9">{html.escape(lang)}</text>
    <text x="{w - 32}" y="162" class="mono" font-size="15.5" font-weight="700" fill="{P['baby']}" text-anchor="end">open repo -&gt;</text>
  </g>
  {card_frame(w, h, 16)}
</svg>
"""


def _extract_svg_inner(path: Path) -> tuple[str, str]:
    txt = path.read_text(encoding="utf-8")
    # Remove XML header/comments if any
    txt = re.sub(r"<\?xml[^>]*\?>", "", txt)
    txt = re.sub(r"<!--.*?-->", "", txt, flags=re.DOTALL)
    vb_m = re.search(r'viewBox="([^"]+)"', txt)
    vb = vb_m.group(1) if vb_m else "0 0 128 128"
    inner_m = re.search(r"<svg[^>]*>(.*)</svg>", txt, flags=re.DOTALL)
    inner = inner_m.group(1).strip() if inner_m else ""
    # Make internal IDs unique so multiple icons never clash
    prefix = path.stem.replace("-", "_") + "_"
    ids = set(re.findall(r'\bid="([^"]+)"', inner))
    for old_id in sorted(ids, key=len, reverse=True):
        new_id = prefix + old_id
        inner = inner.replace(f'id="{old_id}"', f'id="{new_id}"')
        inner = inner.replace(f"url(#{old_id})", f"url(#{new_id})")
        inner = inner.replace(f'href="#{old_id}"', f'href="#{new_id}"')
    return vb, inner


def build_tools() -> str:
    w, h = 1200, 174
    order = [
        ("typescript", False),
        ("javascript", False),
        ("python", False),
        ("cplusplus", False),
        ("java", False),
        ("react", False),
        ("nextjs", True),  # Needs light disc backing so dark mark stays crisp
        ("nodejs", False),
        ("mongodb", False),
        ("postgresql", False),
        ("firebase", False),
        ("docker", False),
    ]
    icon_size = 64
    gap = 24
    total_w = len(order) * icon_size + (len(order) - 1) * gap
    start_x = (w - total_w) / 2.0
    start_y = 74

    icon_nodes: list[str] = []
    for idx, (name, needs_bg) in enumerate(order):
        path = ICON_CACHE / f"{name}.svg"
        if not path.exists():
            continue
        vb, inner = _extract_svg_inner(path)
        x = start_x + idx * (icon_size + gap)
        if needs_bg:
            icon_nodes.append(
                f'      <circle cx="{x + icon_size / 2:.1f}" cy="{start_y + icon_size / 2:.1f}" '
                f'r="{icon_size / 2:.1f}" fill="#fdf2f8"/>'
            )
        icon_nodes.append(
            f'      <svg x="{x:.1f}" y="{start_y:.1f}" width="{icon_size}" height="{icon_size}" viewBox="{vb}">{inner}</svg>'
        )

    icons_block = "\n".join(icon_nodes)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Tools I use: TypeScript, JavaScript, Python, C++, Java, React, Next.js, Node.js, MongoDB, PostgreSQL, Firebase, Docker">
  <defs>
    <linearGradient id="tlBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#190a28"/>
      <stop offset="100%" stop-color="#0d0516"/>
    </linearGradient>
    <radialGradient id="tlGlow" cx="50%" cy="68%" r="45%">
      <stop offset="0%" stop-color="{P['neon']}" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#0d0516" stop-opacity="0"/>
    </radialGradient>
    {dot_pattern("tlDots", P["dot"], 22, 0.9, 0.36)}
    <clipPath id="tlClip">
      <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="16"/>
    </clipPath>
    <style>{COMMON_STYLE}</style>
  </defs>
  <g clip-path="url(#tlClip)">
    <rect width="{w}" height="{h}" fill="url(#tlBg)"/>
    <rect width="{w}" height="{h}" fill="url(#tlGlow)"/>
    <rect width="{w}" height="{h}" fill="url(#tlDots)"/>

    <text x="28" y="42" class="mono" font-size="16" font-weight="700" fill="{P['baby']}">~/tools</text>
    <text x="{w - 28}" y="42" class="sans" font-size="15" font-weight="500" fill="{P['dim']}" text-anchor="end">what I build with</text>

{icons_block}
  </g>
  {card_frame(w, h, 16)}
</svg>
"""


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    github_icon = (
        '<path fill="#ffb6d9" d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.57.1.78-.25.78-.55 '
        '0-.27-.01-1.17-.02-2.12-3.2.69-3.87-1.36-3.87-1.36-.52-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 '
        '1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.68 '
        '0-1.25.45-2.28 1.18-3.08-.12-.29-.51-1.46.11-3.04 0 0 .97-.31 3.16 1.18a11 11 0 0 1 5.76 0c2.19-1.49 '
        '3.16-1.18 3.16-1.18.62 1.58.23 2.75.11 3.04.74.8 1.18 1.83 1.18 3.08 0 4.41-2.69 5.39-5.25 5.67.41.36.78 '
        '1.06.78 2.13 0 1.54-.01 2.78-.01 3.16 0 .31.21.66.79.55A11.51 11.51 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5z"/>'
    )
    linkedin_icon = (
        '<path fill="#ff5ca8" d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5zM2.5 9.5h5v12h-5v-12zm7.5 0h4.79v1.64h.07c.67-1.26 '
        '2.3-2.59 4.74-2.59 5.07 0 6 3.33 6 7.66v5.29h-5v-4.69c0-1.12-.02-2.56-1.56-2.56-1.56 0-1.8 1.22-1.8 2.48v4.77h-5v-12z"/>'
    )
    email_icon = (
        '<rect x="2" y="4.5" width="20" height="15" rx="2.5" fill="none" stroke="#ff2e97" stroke-width="2"/>'
        '<path d="M3 6.5l9 6.5 9-6.5" fill="none" stroke="#ff2e97" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
    )
    portfolio_icon = (
        '<circle cx="12" cy="12" r="9.5" fill="none" stroke="#ffcce6" stroke-width="2"/>'
        '<ellipse cx="12" cy="12" rx="4.2" ry="9.5" fill="none" stroke="#ffcce6" stroke-width="1.8"/>'
        '<path d="M3 9h18M3 15h18" fill="none" stroke="#ffcce6" stroke-width="1.6"/>'
    )

    files = {
        "hero.svg": build_hero(),
        "about.svg": build_about(),
        "link-portfolio.svg": build_link_card("Portfolio", "live · vercel.app", portfolio_icon, P["soft"]),
        "link-github.svg": build_link_card("GitHub", "@kanishka-2007-tech", github_icon, P["baby"]),
        "link-linkedin.svg": build_link_card("LinkedIn", "kanishka-gupta", linkedin_icon, P["hot"]),
        "link-email.svg": build_link_card("Email", "kanishkagupta2607", email_icon, P["neon"]),
        "header-work.svg": build_header_work(),
        "project-iris.svg": build_project_card(
            "IRIS",
            "Intelligent Risk Identification System built for",
            "structured risk detection and real-time analysis.",
            "TypeScript",
            P["baby"],
            P["neon"],
        ),
        "project-pharmasense.svg": build_project_card(
            "PharmaSense",
            "Medicine-focused healthcare web experience",
            "designed for clean lookup and user clarity.",
            "JavaScript",
            P["hot"],
            P["baby"],
        ),
        "project-campusnexus.svg": build_project_card(
            "CampusNexus",
            "Central hub bringing together campus life,",
            "student information, and everyday resources.",
            "HTML",
            "#fb7185",
            P["orchid"],
        ),
        "project-gesturegame.svg": build_project_card(
            "GestureGame",
            "Interactive browser game controlled live",
            "with real-time hand gestures and fluid UI.",
            "JavaScript",
            P["soft"],
            P["hot"],
        ),
        "tools.svg": build_tools(),
    }

    for fname, content in files.items():
        (OUT_DIR / fname).write_text(content, encoding="utf-8")
        print(f"Wrote {OUT_DIR / fname} ({len(content):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
