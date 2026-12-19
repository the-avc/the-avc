"""Generates the animated SVGs for the profile README from live GitHub data.

    python scripts/build_svgs.py            # fetch fresh data (uses ~20 API calls)
    python scripts/build_svgs.py --cached   # reuse cached API responses

Edit the settings below (taglines, featured projects, display names) and rerun.
Without a GITHUB_TOKEN GitHub allows 60 API calls an hour; set one to raise it.

Style inspired by morgan-mordata/morgan-mordata (MIT) and gitskins cards.
"""

import base64
import io
import json
import math
import os
import random
import re
import sys
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
OUT.mkdir(exist_ok=True)
USER = "the-avc"
TOKEN = os.environ.get("GITHUB_TOKEN")

# ---- settings ------------------------------------------------------------------
LOCATION = "India"
TAGLINES = [
    "Running to stay a hero...",
    "Building full-stack apps with MERN & TypeScript.",
    "Grinding DSA on LeetCode & Codeforces.",
    "Shipping AI agents that actually do things.",
]
# short names used on the galaxy map and project list
DISPLAY = {
    "Chatspace-mern-website-avc": "Chatspace",
    "Blogspace-mern-website-avc": "Blogspace",
    "Content-Intelligence-Agent": "Content-Intel",
    "mern-blogging-website-avc": "mern-blogging",
    "OneStopMovie_avc": "OneStopMovie",
    "GPT3-react-frontend-": "GPT3-frontend",
}
# (repo, description, live url or None) in display order
PROJECTS = [
    ("ThreatScope", "3D globe of Cloudflare Radar's DDoS attack data, tracing origin → target across L3 & L7.",
     "https://threat-scope-seven.vercel.app"),
    ("Chatspace-mern-website-avc", "Real-time MERN chat with image messages, profiles, admin uploads and built-in AI.",
     "https://chatspace-avc.vercel.app"),
    ("Blogspace-mern-website-avc", "Modern MERN blogging platform with a rich editor, auth and theme support.",
     "https://blogspace-mern-website-frontend.onrender.com"),
    ("RevRecovery-AI", "Agent that detects revenue at risk and runs bounded recovery workflows.", None),
    ("Content-Intelligence-Agent", "Multi-agent pipeline that researches, drafts and fact-checks its own output.", None),
    ("Panacea", "Security-first, multi-tenant platform for secured-creditor enforcement.", None),
]
GALAXY_LABELS = ["ThreatScope", "Chatspace-mern-website-avc", "Blogspace-mern-website-avc",
                 "RevRecovery-AI", "Panacea", "Content-Intelligence-Agent"]

LANG_COLORS = {  # GitHub linguist colours, brightened slightly for dark backgrounds
    "Jupyter Notebook": "#f37726", "TypeScript": "#4f8fe6", "JavaScript": "#f1e05a", "HTML": "#e34c26",
    "CSS": "#8a63d2", "Python": "#4b8bbe", "C++": "#f34b7d", "SCSS": "#c6538c", "PLpgSQL": "#5fa8d3",
}

VOID, STRUCT, PERI, ORANGE = "#05070D", "#334480", "#8DA2FF", "#ff7a3d"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "'Fira Code', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"
PIXEL = "'Courier New', Consolas, 'Liberation Mono', monospace"


# ----------------------------------------------------------------------------- data
CACHE_FILE = Path(__file__).parent / ".cache.json"
CACHE = {}
if "--cached" in sys.argv:
    for f in (CACHE_FILE, ROOT / "newspaper" / ".cache.json"):
        if f.exists():
            CACHE = {**json.loads(f.read_text(encoding="utf-8")), **CACHE}


def fetch(url, binary=False):
    headers = {"User-Agent": "the-avc-readme"}
    if TOKEN and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {TOKEN}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return r.read() if binary else r.read().decode("utf-8")


def get(url, raw=False):
    if url not in CACHE:
        CACHE[url] = fetch(url)
        CACHE_FILE.write_text(json.dumps(CACHE), encoding="utf-8")
    return CACHE[url] if raw else json.loads(CACHE[url])


def collect():
    user = get(f"https://api.github.com/users/{USER}")
    repos = [r for r in get(f"https://api.github.com/users/{USER}/repos?per_page=100") if not r["fork"]]
    langs, exact = Counter(), True
    per_repo = {}
    for r in repos:
        try:
            per_repo[r["name"]] = get(r["languages_url"])
        except urllib.error.HTTPError as err:
            if err.code not in (403, 429):
                raise
            exact = False
            per_repo[r["name"]] = {r["language"]: r["size"] * 1000} if r["language"] else {}
        langs.update(per_repo[r["name"]])
    if not exact:
        print("! API limit reached: some language shares are ESTIMATED. Rerun with --cached later.")
    page = get(f"https://github.com/users/{USER}/contributions", raw=True)
    total = sum(int(n) for n in re.findall(r">(\d+) contributions? on ", page))
    avatar = fetch(user["avatar_url"] + "&s=460", binary=True)
    return dict(user=user, repos=repos, langs=langs, contributions=total, avatar=avatar)


def write(name, svg):
    (OUT / name).write_text(svg, encoding="utf-8")
    print(f"wrote assets/{name} ({len(svg.encode()) // 1024} KB)")


def stars_bg(rng, w, h, n, y0=0):
    return "".join(
        f'<circle cx="{rng.uniform(4, w - 4):.0f}" cy="{rng.uniform(y0 + 4, h - 4):.0f}" r="{rng.choice([0.5, 0.8, 1.1])}" '
        f'fill="#fff" opacity="{rng.uniform(.15, .7):.2f}">'
        + (f'<animate attributeName="opacity" values="0.7;0.1;0.7" dur="{rng.uniform(3, 7):.1f}s" '
           f'begin="{rng.uniform(0, 5):.1f}s" repeatCount="indefinite"/>' if rng.random() < .45 else "")
        + "</circle>" for _ in range(n))


def short(name):
    return DISPLAY.get(name, name)


# ----------------------------------------------------------------------------- identity header
def dot_matrix(avatar_bytes, cx, cy, radius, cells=80):
    """Avatar as a halftone grid of squares, grouped into brightness levels."""
    from PIL import Image, ImageOps, ImageEnhance

    img = Image.open(io.BytesIO(avatar_bytes)).convert("L")
    img = ImageOps.fit(img, (cells, cells))
    img = ImageEnhance.Contrast(img).enhance(1.35)
    cell = 2 * radius / cells
    levels = {i: [] for i in range(1, 7)}
    for gy in range(cells):
        for gx in range(cells):
            x = cx - radius + (gx + .5) * cell
            y = cy - radius + (gy + .5) * cell
            if (x - cx) ** 2 + (y - cy) ** 2 > (radius - cell) ** 2:
                continue
            v = (img.getpixel((gx, gy)) / 255) ** 1.7
            lvl = min(6, int(v * 6.99))
            if lvl:
                levels[lvl].append((x, y))
    colors = {1: "#2b3470", 2: "#3e4a96", 3: "#6574c4", 4: "#97a4ec", 5: "#c9d1ff", 6: "#f4f6ff"}
    paths = []
    for lvl, pts in levels.items():
        s = cell * (0.38 + 0.09 * lvl)
        d = "".join(f"M{x - s / 2:.1f} {y - s / 2:.1f}h{s:.1f}v{s:.1f}h-{s:.1f}z" for x, y in pts)
        paths.append(f'<path d="{d}" fill="{colors[lvl]}"/>')
    return "".join(paths)


def header(data):
    W, H = 1200, 560
    cx, cy, R = 900, 248, 186
    user, repos, langs = data["user"], data["repos"], data["langs"]
    top3 = " / ".join(n for n, _ in langs.most_common(3))
    stats = [("REPOSITORIES", len(repos)), ("STARS", sum(r["stargazers_count"] for r in repos)),
             ("CONTRIBUTIONS", data["contributions"]), ("FOLLOWERS", user["followers"])]
    grid = "".join(f'<path d="M{x} 0V{H}" />' for x in range(0, W, 40)) + \
           "".join(f'<path d="M0 {y}H{W}" />' for y in range(0, H, 40))
    stat_svg = ""
    for i, (label, val) in enumerate(stats):
        x = 70 + i * 270
        stat_svg += (f'<g class="fade" style="animation-delay:{2.4 + i * .15:.2f}s">'
                     f'<text x="{x}" y="478" class="lab">{label}</text>'
                     f'<text x="{x}" y="518" class="val">{val:,}</text>'
                     f'<circle cx="{x + 228}" cy="474" r="3" fill="{ORANGE}"/></g>')
    name_parts = (user["name"] or USER).rsplit(" ", 1)
    rng = random.Random(9)

    write("header-identity.svg", f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0a0d22"/><stop offset="1" stop-color="#0c1030"/></linearGradient>
    <radialGradient id="halo" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{ORANGE}" stop-opacity="0.16"/><stop offset="70%" stop-color="#3b2a6e" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="#0a0d22" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="ring" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{ORANGE}"/><stop offset="1" stop-color="#7c5cff"/></linearGradient>
    <linearGradient id="scan" x1="0" x2="1"><stop offset="0" stop-color="{ORANGE}" stop-opacity="0"/>
      <stop offset=".5" stop-color="{ORANGE}"/><stop offset="1" stop-color="{ORANGE}" stop-opacity="0"/></linearGradient>
    <pattern id="px" width="3.4" height="3.4" patternUnits="userSpaceOnUse"><rect width="2.6" height="2.6" fill="#e9edff"/></pattern>
    <pattern id="px2" width="3.4" height="3.4" patternUnits="userSpaceOnUse"><rect width="2.6" height="2.6" fill="{ORANGE}"/></pattern>
    <clipPath id="disc"><circle cx="{cx}" cy="{cy}" r="{R - 6}"/></clipPath>
    <clipPath id="reveal"><rect class="unveil" x="{cx - R}" y="{cy - R}" width="{2 * R}" height="{2 * R}"/></clipPath>
    <clipPath id="card"><rect width="{W}" height="{H}" rx="20"/></clipPath>
    <filter id="glow" x="-50%" y="-200%" width="200%" height="500%"><feGaussianBlur stdDeviation="3"/></filter>
  </defs>
  <style>
    .mono {{ font-family: {MONO}; }}
    .tag {{ font-family: {MONO}; font-size: 11px; letter-spacing: 3px; fill: #5f6a9a; }}
    .hello {{ font-family: {MONO}; font-size: 13px; font-weight: 700; letter-spacing: 4px; fill: {ORANGE}; }}
    .name {{ font-family: {PIXEL}; font-size: 60px; font-weight: 700; }}
    .langs {{ font-family: {MONO}; font-size: 15px; font-weight: 700; fill: #e9edff; }}
    .loc {{ font-family: {MONO}; font-size: 12px; fill: #8a94c4; letter-spacing: 1px; }}
    .lab {{ font-family: {MONO}; font-size: 10px; letter-spacing: 3px; fill: #6f79a8; }}
    .val {{ font-family: {SANS}; font-size: 30px; font-weight: 700; fill: #fff; }}
    .fade {{ opacity: 0; animation: fade .9s ease-out forwards; }}
    @keyframes fade {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
    .spin {{ transform-origin: {cx}px {cy}px; animation: spin 30s linear infinite; }}
    .spinr {{ transform-origin: {cx}px {cy}px; animation: spin 50s linear infinite reverse; }}
    @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
    .unveil {{ transform-box: fill-box; transform-origin: top; animation: unveil 2.2s .2s cubic-bezier(.4,0,.2,1) both; }}
    @keyframes unveil {{ from {{ transform: scaleY(0); }} to {{ transform: scaleY(1); }} }}
    .scan {{ animation: scan 7s .2s cubic-bezier(.4,0,.2,1) infinite; }}
    @keyframes scan {{ 0% {{ transform: translateY(0); opacity: 1; }} 31% {{ transform: translateY({2 * R}px); opacity: 1; }}
      36% {{ transform: translateY({2 * R}px); opacity: 0; }} 60% {{ transform: translateY(0); opacity: 0; }}
      66% {{ transform: translateY(0); opacity: 1; }} 100% {{ transform: translateY({2 * R}px); opacity: 1; }} }}
    .flick {{ animation: flick 6s steps(1) infinite; }}
    @keyframes flick {{ 0%, 92%, 96%, 100% {{ opacity: 1; }} 94% {{ opacity: .45; }} }}
  </style>
  <g clip-path="url(#card)">
    <rect width="{W}" height="{H}" fill="url(#bg)"/>
    <g stroke="#1a2050" stroke-width="1" opacity="0.55">{grid}</g>
    {stars_bg(rng, W, H, 50)}
    <text x="70" y="52" class="tag">THE-AVC / LIVING IDENTITY</text>
    <text x="{W - 70}" y="52" class="tag" text-anchor="end">@{USER}</text>

    <!-- avatar disc -->
    <circle cx="{cx}" cy="{cy}" r="{R + 60}" fill="url(#halo)"/>
    <g clip-path="url(#reveal)"><g clip-path="url(#disc)" class="flick">{dot_matrix(data["avatar"], cx, cy, R - 6)}</g></g>
    <circle cx="{cx}" cy="{cy}" r="{R}" fill="none" stroke="url(#ring)" stroke-opacity="0.55" stroke-width="1.2"/>
    <circle class="spin" cx="{cx}" cy="{cy}" r="{R + 14}" fill="none" stroke="{ORANGE}" stroke-opacity="0.6" stroke-width="1.5" stroke-dasharray="70 520"/>
    <circle class="spinr" cx="{cx}" cy="{cy}" r="{R + 24}" fill="none" stroke="#7c5cff" stroke-opacity="0.5" stroke-dasharray="2 8"/>
    <g class="scan">
      <rect x="{cx - R}" y="{cy - R}" width="{2 * R}" height="2" fill="url(#scan)" filter="url(#glow)"/>
      <rect x="{cx - R}" y="{cy - R}" width="{2 * R}" height="1.2" fill="url(#scan)"/>
    </g>

    <!-- identity text -->
    <text x="70" y="150" class="hello fade" style="animation-delay:.6s">HELLO, WORLD. I'M</text>
    <g class="fade" style="animation-delay:1.1s">
      <text x="72" y="232" class="name" fill="url(#px2)" opacity="0.35">{escape(name_parts[0])}</text>
      <text x="70" y="230" class="name" fill="url(#px)">{escape(name_parts[0])}</text>
      <text x="72" y="304" class="name" fill="url(#px2)" opacity="0.35">{escape(name_parts[-1])}</text>
      <text x="70" y="302" class="name" fill="url(#px)">{escape(name_parts[-1])}</text>
    </g>
    <text x="70" y="352" class="langs fade" style="animation-delay:1.7s">{escape(top3)}</text>
    <text x="70" y="378" class="loc fade" style="animation-delay:1.9s">{escape(LOCATION)} · Aspiring Software Developer</text>

    <path d="M70 440H{W - 70}" stroke="#232a55"/>
    {stat_svg}
  </g>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="20" fill="none" stroke="#2a3366"/>
</svg>
''')


# ----------------------------------------------------------------------------- repo galaxy
def galaxy(data):
    W, H = 1000, 440
    cx, cy = 640, 220
    repos, langs = data["repos"], data["langs"]
    total = sum(langs.values()) or 1
    arms = [(n, b / total) for n, b in langs.most_common() if b / total >= 0.01][:5]
    rng = random.Random(7)
    tilt, squash, turns, R = -0.35, 0.46, 2.6, 310

    def project(r, th):
        x, y = r * math.cos(th), r * math.sin(th)
        x, y = x * math.cos(tilt) - y * math.sin(tilt), x * math.sin(tilt) + y * math.cos(tilt)
        return cx + x, cy + y * squash

    def arm_point(k, t, jitter=0.0):
        base = 2 * math.pi * k / len(arms)
        r = 26 + t * R
        th = base + t * turns + rng.uniform(-jitter, jitter)
        return project(r + rng.uniform(-jitter, jitter) * 40, th)

    dust = []
    for k, (lang, share) in enumerate(arms):
        col = LANG_COLORS.get(lang, PERI)
        n = int(60 + 340 * share ** 0.6)
        for _ in range(n):
            t = rng.random() ** 0.85
            x, y = arm_point(k, t, 0.10 + 0.08 * t)
            r = rng.choice([0.7, 0.9, 1.1, 1.4, 1.8])
            tw = (f'<animate attributeName="opacity" values="{.9};.15;{.9}" dur="{rng.uniform(2.5, 6):.1f}s" '
                  f'begin="{rng.uniform(0, 5):.1f}s" repeatCount="indefinite"/>') if rng.random() < .18 else ""
            dust.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{col}" opacity="{rng.uniform(.35, .95):.2f}">{tw}</circle>')

    # every repository is a star on its language's arm, sized by stargazers
    arm_of = {lang: k for k, (lang, _) in enumerate(arms)}
    by_arm = {}
    for r in sorted(repos, key=lambda r: (-r["stargazers_count"], r["name"])):
        by_arm.setdefault(arm_of.get(r["language"], len(arms) - 1), []).append(r)
    repo_stars, labels = [], []
    for k, rs in by_arm.items():
        for i, r in enumerate(rs):
            t = 0.22 + 0.7 * (i + 0.5) / len(rs)
            base = 2 * math.pi * k / len(arms)
            x, y = project(26 + t * R, base + t * turns)
            col = LANG_COLORS.get(r["language"], PERI)
            size = 3.2 + 3.2 * math.sqrt(r["stargazers_count"])
            repo_stars.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size * 2.6:.1f}" fill="{col}" opacity="0.16">'
                f'<animate attributeName="r" values="{size * 2.2:.1f};{size * 3.2:.1f};{size * 2.2:.1f}" dur="{3 + i % 3}s" repeatCount="indefinite"/></circle>'
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{size:.1f}" fill="{col}" stroke="#fff" stroke-opacity=".6" stroke-width=".8"/>')
            if r["name"] in GALAXY_LABELS:
                left = x < cx
                tx = x - size - 8 if left else x + size + 8
                labels.append(
                    f'<text x="{tx:.1f}" y="{y + 4:.1f}" text-anchor="{"end" if left else "start"}" class="lbl">'
                    f'{escape(short(r["name"]))} <tspan class="st">★ {r["stargazers_count"]}</tspan></text>')

    stars_total = sum(r["stargazers_count"] for r in repos)
    legend = "".join(
        f'<circle cx="40" cy="{290 + i * 24}" r="5" fill="{LANG_COLORS.get(n, PERI)}"/>'
        f'<text x="56" y="{294 + i * 24}" class="leg">{escape(n)}</text>'
        f'<text x="290" y="{294 + i * 24}" text-anchor="end" class="pct">{max(1, round(s * 100))}%</text>'
        for i, (n, s) in enumerate(arms))

    write("galaxy.svg", f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b1026"/><stop offset="1" stop-color="#05071a"/></linearGradient>
    <radialGradient id="core" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#fff"/><stop offset="20%" stop-color="#c7d2ff" stop-opacity=".9"/>
      <stop offset="55%" stop-color="#4b55a8" stop-opacity=".35"/><stop offset="100%" stop-color="#1b2150" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="neb" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#3a3f9a" stop-opacity=".35"/><stop offset="100%" stop-color="#0b1026" stop-opacity="0"/>
    </radialGradient>
    <clipPath id="card"><rect width="{W}" height="{H}" rx="18"/></clipPath>
  </defs>
  <style>
    .k {{ font-family: {MONO}; font-size: 11px; font-weight: 700; letter-spacing: 3px; fill: {PERI}; }}
    .h {{ font-family: {SANS}; font-size: 28px; font-weight: 800; fill: #fff; }}
    .sub {{ font-family: {SANS}; font-size: 13px; font-weight: 600; fill: #a9b6ff; }}
    .note {{ font-family: {SANS}; font-size: 11.5px; fill: #8a94c4; }}
    .leg {{ font-family: {SANS}; font-size: 13px; font-weight: 600; fill: #e8ecff; }}
    .pct {{ font-family: {MONO}; font-size: 11px; fill: #a9b6ff; }}
    .lbl {{ font-family: {SANS}; font-size: 12px; font-weight: 700; fill: #f1f4ff; paint-order: stroke; stroke: #05071a; stroke-width: 3px; }}
    .st {{ fill: #a9b6ff; font-weight: 500; }}
    .breath {{ transform-origin: {cx}px {cy}px; animation: b 6s ease-in-out infinite; }}
    @keyframes b {{ 50% {{ transform: scale(1.08); opacity: .8; }} }}
    .drift {{ transform-origin: {cx}px {cy}px; animation: d 18s ease-in-out infinite; }}
    @keyframes d {{ 50% {{ transform: rotate(2.5deg) scale(1.015); }} }}
  </style>
  <g clip-path="url(#card)">
    <rect width="{W}" height="{H}" fill="url(#bg)"/>
    {stars_bg(rng, W, H, 80)}
    <ellipse cx="{cx}" cy="{cy}" rx="330" ry="170" fill="url(#neb)" transform="rotate({math.degrees(tilt):.1f} {cx} {cy})"/>
    <g class="drift">{"".join(dust)}</g>
    <g class="breath"><ellipse cx="{cx}" cy="{cy}" rx="58" ry="30" fill="url(#core)" transform="rotate({math.degrees(tilt):.1f} {cx} {cy})"/>
      <circle cx="{cx}" cy="{cy}" r="5" fill="#fff"/></g>
    {"".join(repo_stars)}
    {"".join(labels)}

    <text x="34" y="62" class="k">REPO GALAXY</text>
    <text x="34" y="100" class="h">@{USER}</text>
    <text x="34" y="126" class="sub">{stars_total} {"star" if stars_total == 1 else "stars"} · {len(repos)} repositories</text>
    <text x="34" y="150" class="note">Each star is a repository, sized by its stars.</text>
    <text x="34" y="150" dy="18" class="note">Each arm is a language, sized by its code.</text>
    <text x="34" y="262" class="k">ARMS</text>
    {legend}
    <text x="{W - 20}" y="{H - 16}" text-anchor="end" class="note">click to explore repositories ↗</text>
  </g>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="18" fill="none" stroke="#3b4290" stroke-opacity=".7"/>
</svg>
''')


# ----------------------------------------------------------------------------- projects.list
def projects(data):
    by_name = {r["name"]: r for r in data["repos"]}
    rows = [(by_name[n], d, live) for n, d, live in PROJECTS if n in by_name]
    W, top, rh = 1000, 96, 74
    H = top + len(rows) * rh + 26
    out = []
    for i, (r, desc, live) in enumerate(rows):
        y = top + i * rh
        col = LANG_COLORS.get(r["language"], PERI)
        lang = r["language"] or "—"
        tag = (f'<circle cx="{W - 112}" cy="{y + 25}" r="3.5" fill="#4ade80"><animate attributeName="opacity" values="1;.25;1" '
               f'dur="1.6s" repeatCount="indefinite"/></circle><text x="{W - 102}" y="{y + 29}" class="live">LIVE</text>'
               if live else f'<text x="{W - 102}" y="{y + 29}" class="code">SOURCE</text>')
        out.append(f'''<g class="row" style="animation-delay:{.25 + i * .12:.2f}s">
      <text x="40" y="{y + 30}" class="idx">{i + 1:02d}</text>
      <text x="84" y="{y + 30}" class="title">{escape(short(r["name"]))}</text>
      <text x="84" y="{y + 52}" class="desc">{escape(desc)}</text>
      <circle cx="{W - 300}" cy="{y + 25}" r="5" fill="{col}"/>
      <text x="{W - 288}" y="{y + 29}" class="meta">{escape(lang)}</text>
      <text x="{W - 170}" y="{y + 29}" class="meta">★ {r["stargazers_count"]}</text>
      {tag}
      {"" if i == len(rows) - 1 else f'<path d="M40 {y + rh - 6}H{W - 40}" stroke="#2a2f63" stroke-dasharray="3 5"/>'}
    </g>''')

    write("projects.svg", f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b0e26"/><stop offset="1" stop-color="#090a1c"/></linearGradient>
    <radialGradient id="g1" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#7c3aed" stop-opacity=".38"/><stop offset="1" stop-color="#7c3aed" stop-opacity="0"/></radialGradient>
    <radialGradient id="g2" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#db2777" stop-opacity=".25"/><stop offset="1" stop-color="#db2777" stop-opacity="0"/></radialGradient>
    <radialGradient id="g3" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#3b82f6" stop-opacity=".22"/><stop offset="1" stop-color="#3b82f6" stop-opacity="0"/></radialGradient>
    <clipPath id="card"><rect width="{W}" height="{H}" rx="18"/></clipPath>
  </defs>
  <style>
    .k {{ font-family: {MONO}; font-size: 12px; letter-spacing: 3px; fill: {PERI}; font-weight: 700; }}
    .cmd {{ font-family: {MONO}; font-size: 12px; fill: #7c86b8; }}
    .idx {{ font-family: {MONO}; font-size: 13px; fill: #5b6499; }}
    .title {{ font-family: {SANS}; font-size: 20px; font-weight: 800; fill: #fff; }}
    .desc {{ font-family: {SANS}; font-size: 13.5px; fill: #a3acd6; }}
    .meta {{ font-family: {MONO}; font-size: 12.5px; fill: #c9d0f5; }}
    .live {{ font-family: {MONO}; font-size: 11px; font-weight: 700; letter-spacing: 2px; fill: #4ade80; }}
    .code {{ font-family: {MONO}; font-size: 11px; font-weight: 700; letter-spacing: 2px; fill: {PERI}; }}
    .row {{ opacity: 0; animation: in .7s ease-out forwards; }}
    @keyframes in {{ from {{ opacity: 0; transform: translateX(-10px); }} to {{ opacity: 1; transform: none; }} }}
    .a {{ animation: a 16s ease-in-out infinite; }}
    .b {{ animation: a 22s ease-in-out infinite reverse; }}
    @keyframes a {{ 50% {{ transform: translate(60px, 30px); }} }}
    .cur {{ animation: blink 1s steps(1) infinite; }}
    @keyframes blink {{ 50% {{ opacity: 0; }} }}
  </style>
  <g clip-path="url(#card)">
    <rect width="{W}" height="{H}" fill="url(#bg)"/>
    <ellipse class="a" cx="560" cy="30" rx="280" ry="140" fill="url(#g1)"/>
    <ellipse class="b" cx="880" cy="{H - 40}" rx="260" ry="150" fill="url(#g2)"/>
    <ellipse class="a" cx="140" cy="{H / 2:.0f}" rx="240" ry="160" fill="url(#g3)"/>
    <text x="40" y="48" class="k">PROJECTS.LIST</text>
    <text x="200" y="48" class="cmd">./projects.sh --all<tspan class="cur"> ▍</tspan></text>
    <text x="{W - 40}" y="48" text-anchor="end" class="cmd">{len(rows)} projects</text>
    <path d="M40 70H{W - 40}" stroke="#2a2f63"/>
    {"".join(out)}
  </g>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="18" fill="none" stroke="#3b4290" stroke-opacity=".7"/>
</svg>
''')


# ----------------------------------------------------------------------------- typing tagline
def tagline():
    w, cw, hold, step = 440, 8, 1.2, 0.065
    spans = [(len(t) * step, hold, len(t) * step * 0.4) for t in TAGLINES]
    total = sum(a + b + c for a, b, c in spans)
    texts, t0 = [], 0.0
    for t, (ty, ho, er) in zip(TAGLINES, spans):
        full = len(t) * cw
        x = (w - full) / 2
        vals, keys = [0], [0.0]
        if t0 > 0:
            vals.append(0); keys.append(round(t0 / total, 5))
        for i in range(1, len(t) + 1):
            vals.append(i * cw); keys.append(round((t0 + i * step) / total, 5))
        vals.append(full); keys.append(round((t0 + ty + ho) / total, 5))
        end = round((t0 + ty + ho + er) / total, 5)
        vals.append(0); keys.append(end)
        if end < 1:
            vals.append(0); keys.append(1.0)
        texts.append(
            f'<clipPath id="c{len(texts)}"><rect x="{x:.1f}" y="0" width="0" height="36">'
            f'<animate attributeName="width" values="{";".join(map(str, vals))}" keyTimes="{";".join(map(str, keys))}" '
            f'dur="{total:.2f}s" calcMode="discrete" repeatCount="indefinite"/></rect></clipPath>'
            f'<text x="{x:.1f}" y="22" textLength="{full}" lengthAdjust="spacing" class="t" clip-path="url(#c{len(texts)})">{escape(t)}</text>')
        t0 += ty + ho + er
    write("typing-tagline.svg", f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} 36" width="{w}" height="36">
  <style>.t {{ font-family: {MONO}; font-size: 13px; font-weight: 500; fill: {PERI}; }}</style>
  {"".join(texts)}
</svg>
''')


# ----------------------------------------------------------------------------- DSA console card
def dsa_card():
    W, H = 460, 116
    bars = "".join(
        f'<rect x="{134 + i * 6}" y="{88 - h / 2:.1f}" width="2.2" height="{h}" rx="1" fill="{PERI}">'
        f'<animate attributeName="height" values="{h};{max(3, 14 - h)};{h}" dur="{0.8 + (i % 5) * 0.2:.1f}s" repeatCount="indefinite"/>'
        f'<animate attributeName="y" values="{88 - h / 2:.1f};{88 - max(3, 14 - h) / 2:.1f};{88 - h / 2:.1f}" dur="{0.8 + (i % 5) * 0.2:.1f}s" repeatCount="indefinite"/></rect>'
        for i, h in enumerate([6, 10, 4, 12, 8, 14, 5, 9, 13, 6, 11, 7, 4, 10]))
    write("dsa-console.svg", f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b1030"/><stop offset="1" stop-color="{VOID}"/></linearGradient></defs>
  <style>
    .s {{ font-family: {SANS}; }} .m {{ font-family: {MONO}; }}
    .spin {{ transform-origin: 62px 58px; animation: spin 8s linear infinite; }}
    @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
  </style>
  <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="16" fill="url(#bg)" stroke="{STRUCT}" stroke-width="1.5"/>
  <circle cx="62" cy="58" r="40" fill="#0a0d24" stroke="{STRUCT}"/>
  <g class="spin">
    <circle cx="62" cy="58" r="30" fill="none" stroke="{PERI}" stroke-opacity=".5" stroke-dasharray="2 5"/>
    <path d="M62 28 A30 30 0 0 1 92 58" fill="none" stroke="{PERI}" stroke-width="2.5" stroke-linecap="round"/>
    <circle cx="62" cy="22" r="2.5" fill="#fff"/>
  </g>
  <text x="62" y="63" text-anchor="middle" class="m" font-size="15" font-weight="700" fill="#e8ecff">{{ }}</text>
  <circle cx="137" cy="23" r="2.5" fill="{PERI}"/>
  <text x="145" y="27" class="m" font-size="9.5" font-weight="700" letter-spacing="1.5" fill="{PERI}">DSA // PROBLEM SOLVING</text>
  <text x="134" y="52" class="s" font-size="21" font-weight="700" fill="#fff">Algorithm Grind</text>
  <text x="134" y="71" class="s" font-size="12" fill="#a9b6ff">LeetCode · the_avc   /   Codeforces · AVC369</text>
  {bars}
  <rect x="228" y="87" width="140" height="2" rx="1" fill="{STRUCT}"/>
  <rect x="228" y="87" width="0" height="2" rx="1" fill="{PERI}"><animate attributeName="width" values="0;140;0" dur="6s" repeatCount="indefinite"/></rect>
  <line x1="383" y1="14" x2="383" y2="{H - 14}" stroke="{STRUCT}"/>
  <circle cx="421" cy="48" r="20" fill="none" stroke="{PERI}" stroke-width="1.5"/>
  <path d="M416 39 L429 48 L416 57 Z" fill="{PERI}"/>
  <text x="421" y="88" text-anchor="middle" class="m" font-size="9" font-weight="700" letter-spacing="1.8" fill="{PERI}">SOLVE</text>
</svg>
''')


# ----------------------------------------------------------------------------- footer wave
def footer():
    layers = [
        (0.38, "glow", 14, [(158, 205, 122, 165, 202, 175, 152), (174, 130, 206, 155, 115, 188, 168)]),
        (0.62, "main", 11, [(166, 125, 202, 158, 125, 182, 162), (148, 196, 126, 174, 206, 145, 148)]),
        (0.92, "main", 9, [(148, 192, 118, 160, 196, 168, 144), (162, 122, 194, 148, 112, 176, 158)]),
    ]
    paths = []
    for op, grad, dur, shapes in layers:
        ds = [f"M0,210 L854,210 L854,{210 - a} C690,{210 - b} 510,{210 - c} 340,{210 - d} C190,{210 - f} 85,{210 - g} 0,{210 - h} Z"
              for a, b, c, d, f, g, h in shapes]
        paths.append(f'<path fill="url(#{grad})" opacity="{op}" d="{ds[0]}"><animate attributeName="d" dur="{dur}s" '
                     f'repeatCount="indefinite" values="{ds[0]};{ds[1]};{ds[0]}"/></path>')
    write("footer-wave.svg", f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 854 210" width="100%">
  <defs>
    <linearGradient id="main" x1="0%" y1="0%" x2="100%" y2="25%">
      <stop offset="0%" stop-color="#0d1117"/><stop offset="28%" stop-color="#22305E"/>
      <stop offset="50%" stop-color="{STRUCT}"/><stop offset="72%" stop-color="#22305E"/><stop offset="100%" stop-color="#0d1117"/>
    </linearGradient>
    <linearGradient id="glow" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#0d1117" stop-opacity="0.2"/><stop offset="50%" stop-color="{PERI}" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#0d1117" stop-opacity="0.2"/>
    </linearGradient>
  </defs>
  {"".join(paths)}
  <text x="427" y="182" text-anchor="middle" font-family="{MONO}" font-size="12" letter-spacing="2" fill="#dbe2ff" opacity="0.85">RUNNING TO STAY A HERO...</text>
</svg>
''')


if __name__ == "__main__":
    data = collect()
    header(data)
    galaxy(data)
    projects(data)
    tagline()
    dsa_card()
    footer()
