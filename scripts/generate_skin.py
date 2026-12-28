#!/usr/bin/env python3
"""Generate Bauhaus-01 geometric bento SVG profile skin for Lewis-Cheng.

Uses only Python 3 standard library so GitHub Actions requires zero pip installs.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
AVATAR_JSON = ROOT / "scripts" / "avatar_pixels.json"

GITHUB_USER = os.environ.get("GITHUB_USER", "Lewis-Cheng")
PORTFOLIO_URL = "lewis-cheng.github.io"

# Bauhaus-01 Design System Palette
INK = "#111827"
MUTED = "#64748B"
SUBTLE = "#475569"
BORDER_SOFT = "#CBD5E1"
BG_SOFT = "#F8FAFC"
SKY_BASE = "#63A4F4"
SKY_CROSS = "#4F8FE3"
SKY_DOT = "#82B8FA"

CYAN = "#0E94B8"
BLUE = "#2563EB"
EMERALD = "#16A34A"
GOLD = "#EAB308"

FONT_SANS = "'Segoe UI', Inter, -apple-system, Helvetica, Arial, sans-serif"
FONT_MONO = "Consolas, 'JetBrains Mono', 'SFMono-Regular', Menlo, monospace"

# 4 curated flagship repositories (replaces alphabetical defaults)
CURATED_REPOS = [
    {
        "name": "kaggle_UMUD",
        "index": "01",
        "badge": "(01) Python",
        "accent": CYAN,
        "accent_alt": "#67E8F9",
        "desc_lines": [
            "Biomedical ultrasound muscle architecture: ResNet34 U-Net",
            "+ classical geometry & leak-free LOOCV (S=0.1345, LB 0.29895)",
        ],
    },
    {
        "name": "finbert-lora-rag-sentiment",
        "index": "02",
        "badge": "(02) PEFT / RAG",
        "accent": BLUE,
        "accent_alt": "#93C5FD",
        "desc_lines": [
            "Production FinBERT LoRA (-97.85% trainable params), Optuna,",
            "Weaviate RAG, Flask REST API, Docker Compose & CI/CD",
        ],
    },
    {
        "name": "hk-border-traffic-analytics",
        "index": "03",
        "badge": "(03) Public Data",
        "accent": EMERALD,
        "accent_alt": "#86EFAC",
        "desc_lines": [
            "11,210 official Hong Kong land border daily records (2021-2024):",
            "post-reopening regression & decision-tree reporting",
        ],
    },
    {
        "name": "imbalanced-tabular-classification-pytorch",
        "index": "04",
        "badge": "(04) PyTorch ML",
        "accent": GOLD,
        "accent_alt": "#FEF08A",
        "desc_lines": [
            "Rare-event 17.1:1 imbalanced tabular PyTorch MLP with PCA,",
            "class-weighted BCE & 5-fold F1 calibration (0.8296 AUC)",
        ],
    },
]

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    login
    name
    followers { totalCount }
    pullRequests { totalCount }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
    repositories(first: 100, privacy: PUBLIC, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes {
        name
        description
        url
        stargazerCount
        forkCount
        primaryLanguage { name color }
        languages(first: 8, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
  }
}
"""


def xml_text(value: str) -> str:
    return escape(str(value), {'"': "&quot;", "'": "&apos;"})


def short_lang(name: str) -> str:
    if name == "Jupyter Notebook":
        return "Jupyter"
    if name == "JavaScript":
        return "JS"
    if name == "TypeScript":
        return "TS"
    return name


def fetch_graphql(login: str, token: str) -> dict:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": login}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "Lewis-Cheng-Bauhaus-Skin/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL errors: {data['errors']}")
    return data


def load_snapshot(snapshot_path: Path | None) -> dict:
    if snapshot_path:
        raw = snapshot_path.read_bytes()
        text = raw.decode("utf-16") if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else raw.decode("utf-8-sig")
        return json.loads(text)
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN is required when --snapshot is not provided.")
    return fetch_graphql(GITHUB_USER, token)


def compute_metrics(payload: dict) -> dict:
    user = payload["data"]["user"]
    login = user["login"]
    display_name = user.get("name") or "Cheng Cho Yu"
    followers = int(user["followers"]["totalCount"])
    prs = int(user["pullRequests"]["totalCount"])

    all_nodes = user["repositories"]["nodes"]
    # Exclude special profile README repo from stats/language breakdown
    repos = [r for r in all_nodes if r["name"].lower() != login.lower()]
    repo_map = {r["name"]: r for r in repos}
    public_repo_count = len(repos)
    total_stars = sum(int(r.get("stargazerCount") or 0) for r in repos)

    lang_bytes: dict[str, int] = {}
    for r in repos:
        edges = ((r.get("languages") or {}).get("edges")) or []
        for edge in edges:
            nm = edge["node"]["name"]
            lang_bytes[nm] = lang_bytes.get(nm, 0) + int(edge["size"])

    total_bytes = sum(lang_bytes.values()) or 1
    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    # Build top 4 languages cleanly; pick clean Python / code primary label for Hero
    top_langs = [
        {"raw": name, "label": short_lang(name), "pct": round((size / total_bytes) * 100.0, 1), "size": size}
        for name, size in sorted_langs[:4]
    ]
    hero_top_lang = short_lang(sorted_langs[0][0]) if sorted_langs else "Python"
    hero_top_pct = round((sorted_langs[0][1] / total_bytes) * 100.0, 1) if sorted_langs else 0.0

    # Contribution calendar & streaks
    cal = user["contributionsCollection"]["contributionCalendar"]
    total_contribs = int(cal["totalContributions"])
    weeks = cal["weeks"]
    days: list[dict] = []
    for w in weeks:
        for d in w["contributionDays"]:
            days.append({"date": d["date"], "count": int(d["contributionCount"])})

    longest = 0
    run = 0
    active_days = 0
    for d in days:
        if d["count"] > 0:
            active_days += 1
            run += 1
            if run > longest:
                longest = run
        else:
            run = 0

    # Current streak: walk backwards from most recent day (allow today == 0 if yesterday > 0)
    current = 0
    idx = len(days) - 1
    if idx >= 0 and days[idx]["count"] == 0:
        idx -= 1
    while idx >= 0 and days[idx]["count"] > 0:
        current += 1
        idx -= 1

    last_14 = days[-14:] if len(days) >= 14 else days

    return {
        "login": login,
        "display_name": display_name,
        "followers": followers,
        "prs": prs,
        "public_repos": public_repo_count,
        "total_stars": total_stars,
        "repo_map": repo_map,
        "top_langs": top_langs,
        "hero_top_lang": hero_top_lang,
        "hero_top_pct": hero_top_pct,
        "total_contribs": total_contribs,
        "weeks": weeks,
        "days": days,
        "active_days": active_days,
        "longest_streak": longest,
        "current_streak": current,
        "last_14": last_14,
    }


def cross_pattern_def(pat_id: str = "skyCross") -> str:
    return f"""
    <pattern id="{pat_id}" width="26" height="26" patternUnits="userSpaceOnUse">
      <rect width="26" height="26" fill="{SKY_BASE}"/>
      <path d="M13 6 V20 M6 13 H20" stroke="{SKY_CROSS}" stroke-width="4.2" stroke-linecap="square"/>
      <rect x="0" y="0" width="2" height="2" fill="{SKY_DOT}" opacity="0.55"/>
    </pattern>"""


def common_style() -> str:
    return f"""
    <style>
      .sans {{ font-family: {FONT_SANS}; }}
      .mono {{ font-family: {FONT_MONO}; }}
      @keyframes blinkCursor {{
        0%, 49% {{ opacity: 1; }}
        50%, 100% {{ opacity: 0.15; }}
      }}
      .cursor {{ animation: blinkCursor 1.1s steps(1) infinite; }}
      @keyframes laserUp {{
        0% {{ transform: translateY(0px); opacity: 0.95; }}
        82% {{ transform: translateY(-102px); opacity: 0.9; }}
        100% {{ transform: translateY(-112px); opacity: 0; }}
      }}
      .laser {{ animation: laserUp 1.85s ease-in infinite; }}
    </style>"""


def render_avatar_svg(pixels: list[list[str]], x0: float, y0: float, cell: float) -> str:
    rects: list[str] = []
    for r_idx, row in enumerate(pixels):
        for c_idx, hex_color in enumerate(row):
            px = x0 + c_idx * cell
            py = y0 + r_idx * cell
            rects.append(
                f'<rect x="{px:.1f}" y="{py:.1f}" width="{cell + 0.15:.2f}" height="{cell + 0.15:.2f}" fill="{hex_color}"/>'
            )
    return "\n    ".join(rects)


def build_hero_svg(m: dict, pixels: list[list[str]]) -> str:
    # Avatar frame inside right sky-blue panel (x=596..892, y=44..240)
    cell = 6.2
    grid_sz = len(pixels) * cell  # 22 * 6.2 = 136.4
    card_w = 160
    card_h = 168
    card_x = 664
    card_y = 58
    av_x = card_x + (card_w - grid_sz) / 2
    av_y = card_y + 11

    stack_line = '$ build --stack "PyTorch · Python · 3D Vision · Weaviate RAG · Docker"'
    # Clean subtitle
    bio = "CityU Data Science (Top 10% Capstone) · Health, 3D Vision & Applied AI"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 308" width="900" height="308" role="img" aria-label="Lewis Cheng GitHub Profile Hero">
  <defs>
    {common_style()}
    {cross_pattern_def("heroCross")}
    <clipPath id="heroCardClip">
      <rect x="4" y="4" width="890" height="296" rx="11"/>
    </clipPath>
  </defs>

  <!-- Hard Bauhaus bottom shadow -->
  <rect x="6" y="7" width="890" height="296" rx="11" fill="{INK}"/>
  <!-- Outer Card -->
  <rect x="4" y="4" width="890" height="296" rx="11" fill="#FFFFFF" stroke="{INK}" stroke-width="1.8"/>

  <g clip-path="url(#heroCardClip)">
    <!-- Top Header Strip (y=4..44) -->
    <rect x="4" y="4" width="890" height="40" fill="#FFFFFF"/>
    <rect x="24" y="18" width="12" height="12" rx="1.5" fill="{CYAN}"/>
    <text x="45" y="28.5" class="mono" font-size="11.5" font-weight="700" fill="{INK}">LEWIS-CHENG</text>
    <text x="152" y="28.5" class="mono" font-size="10.5" fill="{MUTED}">({xml_text(m["display_name"])})</text>
    <rect x="708" y="13" width="168" height="22" rx="4" fill="#FFFFFF" stroke="{INK}" stroke-width="1.2"/>
    <text x="792" y="27.5" text-anchor="middle" class="mono" font-size="10" font-weight="700" fill="{INK}">{PORTFOLIO_URL}</text>
    <line x1="4" y1="44" x2="894" y2="44" stroke="{INK}" stroke-width="1.4"/>

    <!-- Right Sky-Blue Cross Pattern Panel (x=596..894, y=44..240) -->
    <rect x="596" y="44" width="298" height="196" fill="url(#heroCross)"/>
    <line x1="596" y1="44" x2="596" y2="240" stroke="{INK}" stroke-width="1.4"/>

    <!-- Polaroid Avatar Frame -->
    <rect x="{card_x + 4}" y="{card_y + 4}" width="{card_w}" height="{card_h}" rx="3" fill="{INK}"/>
    <rect x="{card_x}" y="{card_y}" width="{card_w}" height="{card_h}" rx="3" fill="#FFFFFF" stroke="{INK}" stroke-width="1.5"/>
    <rect x="{av_x - 1:.1f}" y="{av_y - 1:.1f}" width="{grid_sz + 2:.1f}" height="{grid_sz + 2:.1f}" fill="#E2E8F0"/>
    <g shape-rendering="crispEdges">
    {render_avatar_svg(pixels, av_x, av_y, cell)}
    </g>
    <text x="{card_x + card_w / 2:.1f}" y="{card_y + card_h - 8}" text-anchor="middle" class="mono" font-size="9" font-weight="600" fill="{SUBTLE}">@{xml_text(m["login"].lower())}</text>

    <!-- Left Content Area -->
    <text x="26" y="74" class="mono" font-size="11" font-weight="700" fill="{CYAN}">(profile) · GitHub</text>
    <text x="24" y="128" class="sans" font-size="44" font-weight="800" letter-spacing="-1.2" fill="{INK}">LEWIS-CHENG</text>
    <text x="26" y="160" class="sans" font-size="14" font-weight="500" fill="{SUBTLE}">{xml_text(bio)}</text>

    <!-- Terminal Stack Box -->
    <rect x="26" y="186" width="546" height="34" rx="5" fill="{BG_SOFT}" stroke="{BORDER_SOFT}" stroke-width="1.2"/>
    <text x="40" y="207" class="mono" font-size="10.4" font-weight="600" fill="{INK}">{xml_text(stack_line)}</text>
    <rect x="550" y="196" width="7" height="14" rx="1" fill="{CYAN}" class="cursor"/>

    <!-- Bottom 4-Column KPI Strip (y=240..300) -->
    <line x1="4" y1="240" x2="894" y2="240" stroke="{INK}" stroke-width="1.4"/>
    <line x1="227" y1="240" x2="227" y2="300" stroke="{INK}" stroke-width="1.2"/>
    <line x1="450" y1="240" x2="450" y2="300" stroke="{INK}" stroke-width="1.2"/>
    <line x1="673" y1="240" x2="673" y2="300" stroke="{INK}" stroke-width="1.2"/>

    <!-- KPI 1: Public Repos -->
    <rect x="24" y="252" width="8" height="8" rx="1" fill="{CYAN}"/>
    <text x="24" y="286" class="mono" font-size="22" font-weight="700" fill="{INK}">{m["public_repos"]}</text>
    <text x="90" y="272" class="sans" font-size="11.5" font-weight="700" fill="{INK}">Public Repos</text>
    <text x="90" y="287" class="mono" font-size="9.2" fill="{MUTED}">Python · PyTorch · CV</text>

    <!-- KPI 2: Contributions -->
    <rect x="247" y="252" width="8" height="8" rx="1" fill="{BLUE}"/>
    <text x="247" y="286" class="mono" font-size="22" font-weight="700" fill="{INK}">{m["total_contribs"]}</text>
    <text x="313" y="272" class="sans" font-size="11.5" font-weight="700" fill="{INK}">Contributions</text>
    <text x="313" y="287" class="mono" font-size="9.2" fill="{MUTED}">Last 12 months</text>

    <!-- KPI 3: Followers -->
    <rect x="470" y="252" width="8" height="8" rx="1" fill="{EMERALD}"/>
    <text x="470" y="286" class="mono" font-size="22" font-weight="700" fill="{INK}">{m["followers"]}</text>
    <text x="536" y="272" class="sans" font-size="11.5" font-weight="700" fill="{INK}">Followers</text>
    <text x="536" y="287" class="mono" font-size="9.2" fill="{MUTED}">GitHub Profile</text>

    <!-- KPI 4: Top Language -->
    <rect x="693" y="252" width="8" height="8" rx="1" fill="{GOLD}"/>
    <text x="693" y="286" class="mono" font-size="19.5" font-weight="700" fill="{INK}">{xml_text(m["hero_top_lang"])}</text>
    <text x="790" y="272" class="sans" font-size="11.5" font-weight="700" fill="{INK}">Top Language</text>
    <text x="790" y="287" class="mono" font-size="9.2" fill="{MUTED}">{m["hero_top_pct"]:.1f}% of code</text>
  </g>
</svg>
"""


def build_pill_svg(width: int, label: str, fill: str, text_color: str, sq_color: str, aria: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 48" width="{width}" height="48" role="img" aria-label="{xml_text(aria)}">
  <defs>{common_style()}</defs>
  <rect x="5" y="6" width="{width - 10}" height="38" rx="19" fill="{INK}"/>
  <rect x="3" y="3" width="{width - 10}" height="38" rx="19" fill="{fill}" stroke="{INK}" stroke-width="1.6"/>
  <rect x="22" y="17.5" width="9" height="9" rx="1.5" fill="{sq_color}"/>
  <text x="40" y="26.5" class="mono" font-size="12.5" font-weight="700" fill="{text_color}">{xml_text(label)}</text>
</svg>
"""


def build_section_bar_svg(num: str, title: str, right_label: str) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 44" width="900" height="44" role="img" aria-label="{xml_text(num + ' ' + title)}">
  <defs>{common_style()}</defs>
  <rect x="5" y="6" width="890" height="34" rx="7" fill="{INK}"/>
  <rect x="3" y="3" width="890" height="34" rx="7" fill="#FFFFFF" stroke="{INK}" stroke-width="1.6"/>
  <rect x="14" y="10" width="24" height="20" rx="4" fill="{CYAN}"/>
  <text x="26" y="23.8" text-anchor="middle" class="mono" font-size="10.5" font-weight="700" fill="#FFFFFF">{xml_text(num)}</text>
  <text x="48" y="24.5" class="sans" font-size="13.5" font-weight="800" letter-spacing="0.4" fill="{INK}">{xml_text(title)}</text>
  <text x="876" y="24" text-anchor="end" class="mono" font-size="10" font-weight="600" fill="{MUTED}">{xml_text(right_label)}</text>
</svg>
"""


def build_repo_card_svg(cfg: dict, live_repo: dict | None) -> str:
    name = cfg["name"]
    stars = int(live_repo.get("stargazerCount") or 0) if live_repo else 0
    forks = int(live_repo.get("forkCount") or 0) if live_repo else 0
    prim_lang = ((live_repo or {}).get("primaryLanguage") or {}).get("name") or "Python"
    prim_short = short_lang(prim_lang)

    # Auto-scale title font so long repo names never truncate or collide with star/fork badge
    if len(name) >= 34:
        title_size = 13.6
    elif len(name) >= 26:
        title_size = 16.0
    else:
        title_size = 19.0

    pat_id = f"repoCross{cfg['index']}"
    clip_id = f"repoClip{cfg['index']}"
    badge_w = max(112, len(cfg["badge"]) * 7.6 + 22)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 442 206" width="442" height="206" role="img" aria-label="{xml_text(name)}">
  <defs>
    {common_style()}
    {cross_pattern_def(pat_id)}
    <clipPath id="{clip_id}">
      <rect x="3" y="3" width="434" height="196" rx="10"/>
    </clipPath>
  </defs>

  <!-- Hard shadow -->
  <rect x="5" y="6" width="434" height="196" rx="10" fill="{INK}"/>
  <!-- Card -->
  <rect x="3" y="3" width="434" height="196" rx="10" fill="#FFFFFF" stroke="{INK}" stroke-width="1.6"/>

  <g clip-path="url(#{clip_id})">
    <!-- Pattern Header Band -->
    <rect x="3" y="3" width="434" height="50" fill="url(#{pat_id})"/>
    <line x1="3" y1="53" x2="437" y2="53" stroke="{INK}" stroke-width="1.4"/>

    <!-- Badge pill -->
    <rect x="18" y="16" width="{badge_w:.0f}" height="24" rx="4" fill="{INK}"/>
    <text x="{18 + badge_w / 2:.1f}" y="31.8" text-anchor="middle" class="mono" font-size="10.2" font-weight="700" fill="#FFFFFF">{xml_text(cfg["badge"])}</text>

    <!-- Geometric 2-pixel square icon -->
    <rect x="390" y="12" width="32" height="32" rx="5" fill="{INK}"/>
    <rect x="397" y="19" width="10" height="10" fill="{cfg["accent"]}"/>
    <rect x="408" y="29" width="7" height="7" fill="{cfg["accent_alt"]}"/>

    <!-- Title + Stars/Forks -->
    <text x="18" y="90" class="sans" font-size="{title_size:.1f}" font-weight="800" fill="{INK}">{xml_text(name)}</text>
    <text x="422" y="88" text-anchor="end" class="mono" font-size="10.2" font-weight="600" fill="{MUTED}">★ {stars} · ⑂ {forks}</text>

    <!-- Clean 2-line wrapped description (zero truncation) -->
    <text x="18" y="120" class="sans" font-size="11.6" fill="{SUBTLE}">{xml_text(cfg["desc_lines"][0])}</text>
    <text x="18" y="138" class="sans" font-size="11.6" fill="{SUBTLE}">{xml_text(cfg["desc_lines"][1])}</text>

    <!-- Footer -->
    <line x1="18" y1="162" x2="422" y2="162" stroke="#E2E8F0" stroke-width="1.1"/>
    <rect x="18" y="175" width="7" height="7" rx="1" fill="{cfg["accent"]}"/>
    <text x="31" y="182" class="mono" font-size="10" font-weight="600" fill="{MUTED}">{xml_text(prim_short)} · ★ {stars} · Forks {forks} · OSS</text>
  </g>
</svg>
"""


def build_stats_svg(m: dict) -> str:
    tiles = [
        ("STARS", str(m["total_stars"]), CYAN),
        ("REPOS", str(m["public_repos"]), BLUE),
        ("FOLLOWERS", str(m["followers"]), EMERALD),
        ("PULL REQS", str(m["prs"]), GOLD),
    ]
    tile_svgs = []
    for i, (lbl, val, col) in enumerate(tiles):
        tx = 18 + i * 103
        tile_svgs.append(
            f"""<rect x="{tx}" y="54" width="95" height="66" rx="6" fill="#FFFFFF" stroke="{BORDER_SOFT}" stroke-width="1.2"/>
    <rect x="{tx + 11}" y="66" width="7" height="7" rx="1" fill="{col}"/>
    <text x="{tx + 23}" y="73" class="mono" font-size="9" font-weight="700" fill="{MUTED}">{lbl}</text>
    <text x="{tx + 12}" y="104" class="mono" font-size="22" font-weight="700" fill="{INK}">{val}</text>"""
        )

    lang_colors = [CYAN, BLUE, EMERALD, GOLD]
    langs = m["top_langs"]
    bar_x, bar_y, bar_w, bar_h = 18, 138, 404, 12
    total_pct = sum(l["pct"] for l in langs) or 100.0
    cur_x = float(bar_x)
    segments = []
    legend_items = []
    for i, lg in enumerate(langs):
        seg_w = max(4.0, (lg["pct"] / total_pct) * bar_w)
        if i == len(langs) - 1:
            seg_w = max(2.0, bar_x + bar_w - cur_x)
        col = lang_colors[i % len(lang_colors)]
        segments.append(
            f'<rect x="{cur_x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{col}"/>'
        )
        cur_x += seg_w
        lx = 18 + i * 102
        legend_items.append(
            f'<rect x="{lx}" y="164" width="7.5" height="7.5" rx="1" fill="{col}"/>'
            f'<text x="{lx + 11}" y="171.2" class="mono" font-size="9.2" font-weight="600" fill="{SUBTLE}">{xml_text(lg["label"])} {lg["pct"]:.0f}%</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 442 192" width="442" height="192" role="img" aria-label="GitHub Stats">
  <defs>
    {common_style()}
    <clipPath id="langBarClip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4"/>
    </clipPath>
  </defs>

  <rect x="5" y="6" width="434" height="182" rx="10" fill="{INK}"/>
  <rect x="3" y="3" width="434" height="182" rx="10" fill="#FFFFFF" stroke="{INK}" stroke-width="1.6"/>

  <!-- Header -->
  <rect x="18" y="16" width="9" height="9" rx="1.5" fill="{CYAN}"/>
  <text x="34" y="24.5" class="mono" font-size="11" font-weight="700" fill="{INK}">(github stats)</text>
  <text x="422" y="24.5" text-anchor="end" class="mono" font-size="9.6" fill="{MUTED}">@{xml_text(m["login"].lower())}</text>
  <line x1="3" y1="38" x2="437" y2="38" stroke="{INK}" stroke-width="1.2"/>

  <!-- 4 Stat Tiles -->
  {"".join(tile_svgs)}

  <!-- Language Progress Bar -->
  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4" fill="#E2E8F0"/>
  <g clip-path="url(#langBarClip)">
    {"".join(segments)}
  </g>
  {"".join(legend_items)}
</svg>
"""


def build_streak_svg(m: dict) -> str:
    cur = m["current_streak"]
    lng = m["longest_streak"]
    yr = m["total_contribs"]
    status = "ACTIVE" if cur > 0 else "READY"
    day_word = "DAY" if cur == 1 else "DAYS"

    # Last 14 days horizontal bar segments
    last_14 = m["last_14"]
    seg_w = 26.8
    seg_gap = 2.2
    seg_x0 = 18
    seg_palette = [EMERALD, EMERALD, CYAN, BLUE, BLUE, CYAN]
    day_rects = []
    for i, d in enumerate(last_14):
        sx = seg_x0 + i * (seg_w + seg_gap)
        if d["count"] <= 0:
            col = "#E2E8F0"
        elif d["count"] >= 4:
            col = BLUE
        elif d["count"] >= 2:
            col = EMERALD
        else:
            col = CYAN
        day_rects.append(f'<rect x="{sx:.1f}" y="162" width="{seg_w:.1f}" height="8" rx="2" fill="{col}"/>')

    # Pixel-art Bauhaus flame/rocket emblem (crisp homage to screenshot)
    flame = f"""<g shape-rendering="crispEdges">
      <rect x="44" y="64" width="12" height="10" fill="{BLUE}"/>
      <rect x="38" y="74" width="24" height="10" fill="{CYAN}"/>
      <rect x="32" y="84" width="36" height="12" fill="{BLUE}"/>
      <rect x="40" y="82" width="20" height="18" fill="{GOLD}"/>
      <rect x="44" y="92" width="12" height="10" fill="#FEF08A"/>
      <rect x="34" y="96" width="32" height="8" fill="{BLUE}"/>
      <rect x="40" y="104" width="20" height="6" fill="{CYAN}"/>
    </g>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 442 192" width="442" height="192" role="img" aria-label="Contribution Streak">
  <defs>{common_style()}</defs>

  <rect x="5" y="6" width="434" height="182" rx="10" fill="{INK}"/>
  <rect x="3" y="3" width="434" height="182" rx="10" fill="#FFFFFF" stroke="{INK}" stroke-width="1.6"/>

  <!-- Header -->
  <rect x="18" y="16" width="9" height="9" rx="1.5" fill="{BLUE}"/>
  <text x="34" y="24.5" class="mono" font-size="11" font-weight="700" fill="{INK}">(streak)</text>
  <text x="422" y="24.5" text-anchor="end" class="mono" font-size="9.6" fill="{MUTED}">@{xml_text(m["login"].lower())}</text>
  <line x1="3" y1="38" x2="437" y2="38" stroke="{INK}" stroke-width="1.2"/>

  <!-- Flame Icon + Current Streak -->
  {flame}
  <text x="86" y="92" class="sans" font-size="32" font-weight="800" fill="{INK}">{cur}</text>
  <text x="{86 + (22 if cur < 10 else 42)}" y="92" class="mono" font-size="12" font-weight="700" fill="{CYAN}">{day_word}</text>
  <text x="86" y="112" class="mono" font-size="9.2" font-weight="600" fill="{MUTED}">CURRENT STREAK · {status}</text>

  <!-- Vertical Divider -->
  <line x1="286" y1="54" x2="286" y2="124" stroke="#E2E8F0" stroke-width="1.4"/>

  <!-- Longest & Year -->
  <text x="308" y="72" class="mono" font-size="9" font-weight="700" fill="{MUTED}">LONGEST</text>
  <text x="308" y="96" class="sans" font-size="22" font-weight="800" fill="{INK}">{lng}d</text>
  <text x="308" y="115" class="mono" font-size="9.2" font-weight="600" fill="{MUTED}">YEAR <tspan font-weight="700" fill="{INK}">{yr}</tspan></text>

  <!-- Bottom 14-Day Strip -->
  <line x1="18" y1="140" x2="422" y2="140" stroke="#E2E8F0" stroke-width="1.1"/>
  <text x="18" y="154" class="mono" font-size="8.4" font-weight="700" fill="{MUTED}">LAST 14 DAYS</text>
  {"".join(day_rects)}
</svg>
"""


def contrib_color(count: int) -> str:
    if count <= 0:
        return "#F1F5F9"
    if count == 1:
        return "#BAE6FD"
    if count == 2:
        return "#60A5FA"
    if count <= 4:
        return "#2563EB"
    return "#111827"


def build_space_shooter_svg(m: dict) -> str:
    weeks = m["weeks"][-53:]
    cell = 11.2
    gap = 3.1
    step = cell + gap  # 14.3
    grid_w = len(weeks) * step - gap
    x0 = 78 + (790 - grid_w) / 2
    y0 = 56

    cells = []
    for wi, w in enumerate(weeks):
        cx = x0 + wi * step
        for di, d in enumerate(w["contributionDays"]):
            cy = y0 + di * step
            c = int(d["contributionCount"])
            col = contrib_color(c)
            if c <= 0:
                cells.append(f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="2" fill="{col}" stroke="#E2E8F0" stroke-width="0.5"/>')
            else:
                cells.append(f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{cell}" height="{cell}" rx="2" fill="{col}"/>')

    # Spacecraft positioned at bottom center
    ship_x = 450
    ship_y = 181

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 228" width="900" height="228" role="img" aria-label="GitHub Contribution Space Shooter">
  <defs>{common_style()}</defs>

  <rect x="5" y="6" width="890" height="218" rx="10" fill="{INK}"/>
  <rect x="3" y="3" width="890" height="218" rx="10" fill="#FFFFFF" stroke="{INK}" stroke-width="1.6"/>

  <!-- Header -->
  <rect x="18" y="16" width="9" height="9" rx="1.5" fill="{CYAN}"/>
  <text x="34" y="24.5" class="mono" font-size="11" font-weight="700" fill="{INK}">(space shooter)</text>
  <text x="876" y="24.5" text-anchor="end" class="mono" font-size="9.6" fill="{MUTED}">@{xml_text(m["login"].lower())} · LIVE SVG</text>
  <line x1="3" y1="38" x2="893" y2="38" stroke="{INK}" stroke-width="1.2"/>

  <!-- Day labels -->
  <text x="{x0 - 10:.1f}" y="{y0 + step * 1 + 8.5:.1f}" text-anchor="end" class="mono" font-size="8.2" fill="{MUTED}">MON</text>
  <text x="{x0 - 10:.1f}" y="{y0 + step * 3 + 8.5:.1f}" text-anchor="end" class="mono" font-size="8.2" fill="{MUTED}">WED</text>
  <text x="{x0 - 10:.1f}" y="{y0 + step * 5 + 8.5:.1f}" text-anchor="end" class="mono" font-size="8.2" fill="{MUTED}">FRI</text>

  <!-- 53x7 Contribution Matrix -->
  <g shape-rendering="crispEdges">
    {"".join(cells)}
  </g>

  <!-- Animated Laser Pulse -->
  <rect x="{ship_x - 2}" y="{ship_y - 18}" width="4" height="12" rx="1.5" fill="{CYAN}" class="laser"/>

  <!-- Bauhaus Pixel Spacecraft -->
  <polygon points="{ship_x},{ship_y - 12} {ship_x - 13},{ship_y + 12} {ship_x + 13},{ship_y + 12}" fill="{INK}"/>
  <rect x="{ship_x - 4}" y="{ship_y}" width="8" height="8" rx="1" fill="{CYAN}"/>
  <rect x="{ship_x - 23}" y="{ship_y + 4}" width="8" height="8" rx="1" fill="{BLUE}"/>
  <rect x="{ship_x + 15}" y="{ship_y + 4}" width="8" height="8" rx="1" fill="{EMERALD}"/>

  <!-- Footer -->
  <line x1="18" y1="201" x2="878" y2="201" stroke="#E2E8F0" stroke-width="1"/>
  <rect x="18" y="207" width="7" height="7" rx="1" fill="{CYAN}"/>
  <text x="31" y="213.5" class="mono" font-size="8.5" font-weight="700" fill="{SUBTLE}">BAUHAUS-01 · {m["active_days"]} TARGETS</text>

  <text x="772" y="213.5" text-anchor="end" class="mono" font-size="8.8" font-weight="700" fill="{INK}">SCORE {m["total_contribs"]}</text>
  <text x="808" y="213.5" text-anchor="end" class="mono" font-size="8.2" fill="{MUTED}">LESS</text>
  <rect x="814" y="206.5" width="8.5" height="8.5" rx="1.5" fill="#F1F5F9" stroke="#CBD5E1" stroke-width="0.6"/>
  <rect x="825" y="206.5" width="8.5" height="8.5" rx="1.5" fill="#BAE6FD"/>
  <rect x="836" y="206.5" width="8.5" height="8.5" rx="1.5" fill="#60A5FA"/>
  <rect x="847" y="206.5" width="8.5" height="8.5" rx="1.5" fill="#2563EB"/>
  <rect x="858" y="206.5" width="8.5" height="8.5" rx="1.5" fill="#111827"/>
  <text x="872" y="213.5" class="mono" font-size="8.2" fill="{MUTED}">MORE</text>
</svg>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Bauhaus-01 GitHub profile skin SVGs")
    parser.add_argument("--snapshot", type=Path, default=None, help="Optional local GraphQL JSON snapshot")
    args = parser.parse_args()

    payload = load_snapshot(args.snapshot)
    metrics = compute_metrics(payload)
    pixels = json.loads(AVATAR_JSON.read_text(encoding="utf-8"))

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    outputs = {
        "hero.svg": build_hero_svg(metrics, pixels),
        "pill-github.svg": build_pill_svg(250, f"@{metrics['login'].lower()}", CYAN, "#FFFFFF", "#FFFFFF", "GitHub profile"),
        "pill-portfolio.svg": build_pill_svg(360, f"{PORTFOLIO_URL} ↗", "#FFFFFF", INK, BLUE, "Personal portfolio"),
        "pill-repos.svg": build_pill_svg(260, f"{metrics['public_repos']} Public Repositories", "#FFFFFF", INK, CYAN, "Public repositories"),
        "section-repos.svg": build_section_bar_svg("01", "SELECTED REPOSITORIES", "04 CURATED REPOS"),
        "stats.svg": build_stats_svg(metrics),
        "streak.svg": build_streak_svg(metrics),
        "section-activity.svg": build_section_bar_svg("02", "CONTRIBUTION ACTIVITY", f"@{metrics['login'].lower()}"),
        "space-shooter.svg": build_space_shooter_svg(metrics),
    }

    for cfg in CURATED_REPOS:
        live = metrics["repo_map"].get(cfg["name"])
        outputs[f"repo-{cfg['index']}.svg"] = build_repo_card_svg(cfg, live)

    for filename, content in outputs.items():
        (ASSETS_DIR / filename).write_text(content, encoding="utf-8")
        print(f"Wrote assets/{filename} ({len(content.encode('utf-8'))} B)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
