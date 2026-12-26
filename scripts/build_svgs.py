"""Generates the animated SVGs for the profile README from live GitHub data.

    python scripts/build_svgs.py            # fetch fresh data (uses ~20 API calls)
    python scripts/build_svgs.py --cached   # reuse cached API responses

All text you may want to change (role, taglines, profiles, featured projects...)
lives in profile.json at the repo root, so you never need to edit this file.
Numbers (repos, languages, contributions, followers) and the avatar come live
from GitHub. The GitHub Action in .github/workflows reruns this daily.
Without a GITHUB_TOKEN GitHub allows 60 API calls an hour; set one to raise it.

Style inspired by morgan-mordata/morgan-mordata (MIT) and gitskins cards.
"""

import base64
import datetime as dt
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
TOKEN = os.environ.get("GITHUB_TOKEN")

# ---- settings: edit profile.json, not this file --------------------------------
CFG = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
USER = CFG["username"]
ROLE = CFG.get("role", "")
LOCATION = CFG.get("location", "")
STATUS = CFG.get("status", "")  # short line under the role in the header (leave empty to hide)
TAGLINES = CFG.get("taglines", [])
FOOTER = CFG.get("footer_text") or (TAGLINES[0] if TAGLINES else "")  # text on the footer wave
PROFILES = CFG.get("profiles", [])
PORTFOLIO = CFG.get("portfolio") or {}  # highlighted button in the header (remove its "url" to hide)
TECH = CFG.get("tech_stack", {})  # row name -> skillicons.dev ids, one image per row
DISPLAY = CFG.get("short_names", {})
PROJECTS = [(p["repo"], p["description"], p.get("live")) for p in CFG.get("featured_projects", [])]
COUNT_FORKS = CFG.get("count_forks", False)  # header repo count: true = all public repos incl. forks
GALAXY_SECONDS = CFG.get("galaxy_seconds_per_turn", 100)
GALAXY_LABELS = CFG.get("galaxy_labels", [])
SITE_COLORS = {"LinkedIn": "#4a9eff", "LeetCode": "#ffa116", "Codeforces": "#4f9cf9", "GitHub": "#e6edf3",
               "X": "#e6edf3", "Twitter": "#1d9bf0", "Email": "#8DA2FF", "Portfolio": "#ff7a3d"}

LANG_COLORS = {  # GitHub linguist colours, brightened slightly for dark backgrounds
    "Jupyter Notebook": "#f37726", "TypeScript": "#4f8fe6", "JavaScript": "#f1e05a", "HTML": "#e34c26",
    "CSS": "#8a63d2", "Python": "#b48cff", "C++": "#f34b7d", "SCSS": "#c6538c", "PLpgSQL": "#5fa8d3",
    "C#": "#3fb950", "PowerShell": "#2ec4d6", "C": "#a8b9cc", "Java": "#e76f00", "Go": "#00add8", "Rust": "#dea584",
    "Kotlin": "#a97bff", "Dart": "#00b4ab", "Swift": "#f05138", "PHP": "#8892bf", "Ruby": "#e0115f",
    "Shell": "#89e051", "Vue": "#41b883", "Svelte": "#ff3e00", "R": "#4a8fd8", "Lua": "#6a6aff",
}

VOID, STRUCT, PERI, ORANGE = "#05070D", "#334480", "#8DA2FF", "#ff7a3d"
# fonts: set them in profile.json -> "fonts" (these are only the defaults)
FONTS = CFG.get("fonts", {})
SANS = FONTS.get("text") or "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = FONTS.get("labels") or "'Fira Code', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"
PIXEL = FONTS.get("name") or "'Courier New', Consolas, 'Liberation Mono', monospace"
NAME_SIZE = FONTS.get("name_size", 60)
HELLO_SIZE = FONTS.get("hello_size", 13)
ROLE_SIZE = FONTS.get("role_size", 15)


# ----------------------------------------------------------------------------- data
CACHE_FILE = Path(__file__).parent / ".cache.json"
CACHE = {}
if "--cached" in sys.argv:
    for f in (CACHE_FILE,):
        if f.exists():
            CACHE = {**json.loads(f.read_text(encoding="utf-8")), **CACHE}


def fetch(url, binary=False):
    headers = {"User-Agent": f"{USER}-profile-readme"}
    if TOKEN and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {TOKEN}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return r.read() if binary else r.read().decode("utf-8")


def get(url, raw=False):
    if url not in CACHE:
        CACHE[url] = fetch(url)
        CACHE_FILE.write_text(json.dumps(CACHE), encoding="utf-8")
    return CACHE[url] if raw else json.loads(CACHE[url])


def load_icon(src):
    """Icon from the web, or from a file in this repo (e.g. assets/icon-portfolio.svg)."""
    svg = get(src, raw=True) if "://" in src else (ROOT / src).read_text(encoding="utf-8")
    if "<svg" not in svg[:2000]:
        raise OSError(f"{src} is not an SVG")
    return svg.strip()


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
    icons = {}
    for prof in PROFILES + [dict(PORTFOLIO, site="Portfolio")]:
        if prof.get("icon"):
            try:
                svg_text = load_icon(prof["icon"])
                if "://" in prof["icon"]:  # local copy, so the README needs no third-party server
                    write(f"icon-{prof['site'].lower()}.svg", svg_text)
                icons[prof["site"]] = "data:image/svg+xml;base64," + base64.b64encode(svg_text.encode()).decode()
            except (urllib.error.URLError, OSError):
                print(f"! could not fetch the {prof['site']} icon; using a dot instead")
    return dict(user=user, repos=repos, langs=langs, per_repo=per_repo, contributions=total, avatar=avatar, icons=icons)


def write(name, svg):
    (OUT / name).write_text(svg, encoding="utf-8")
    print(f"wrote assets/{name} ({len(svg.encode()) // 1024} KB)")


def dots(points, rng, phases=4):
    """Draw many (x, y, r, colour, opacity, twinkles) dots as a few paths instead of one element each.

    Dots sharing a look become one path of round-capped zero-length strokes, and twinkling dots
    share a few animations. Looks the same, but is far lighter for the browser. Opacity is set
    on the strokes, never on a group: fading a group tints the background in Chrome.
    """
    looks = {}
    for x, y, r, col, op, twinkles in points:
        phase = rng.randrange(phases) if twinkles else -1
        op = .8 if twinkles else min((.25, .45, .65, .85), key=lambda o: abs(o - op))
        looks.setdefault((phase, col, r, op), []).append(f"M{x:.1f} {y:.1f}h0")
    out = []
    for (phase, col, r, op), d in looks.items():
        anim = (f'<animate attributeName="stroke-opacity" values="{op};.12;{op}" dur="{3 + phase:.1f}s" '
                f'begin="{-phase * 1.1:.1f}s" repeatCount="indefinite"/>') if phase >= 0 else ""
        out.append(f'<path d="{"".join(d)}" stroke="{col}" stroke-width="{2 * r:.1f}" stroke-opacity="{op}">{anim}</path>')
    return f'<g fill="none" stroke-linecap="round">{"".join(out)}</g>'


def stars_bg(rng, w, h, n, y0=0):
    return dots([(rng.uniform(4, w - 4), rng.uniform(y0 + 4, h - 4), rng.choice([0.5, 0.8, 1.1]), "#fff",
                  rng.uniform(.15, .7), rng.random() < .45) for _ in range(n)], rng)


def short(name):
    return DISPLAY.get(name, name)


# ----------------------------------------------------------------------------- identity header
def dot_matrix(avatar_bytes, cx, cy, radius, cells=80):
    """Avatar as a halftone grid of squares, grouped into brightness levels."""
    from PIL import Image, ImageOps, ImageEnhance, ImageStat

    img = Image.open(io.BytesIO(avatar_bytes)).convert("L")
    img = ImageOps.fit(img, (cells, cells))
    img = ImageOps.autocontrast(img, cutoff=2)
    img = ImageEnhance.Contrast(img).enhance(1.25)
    # adapt the tone curve to the picture: dark avatars are lifted, bright ones toned down
    mean = max(0.05, min(0.95, ImageStat.Stat(img).mean[0] / 255))
    gamma = max(0.45, min(2.0, math.log(0.4) / math.log(mean)))
    cell = 2 * radius / cells
    levels = {i: [] for i in range(1, 7)}
    for gy in range(cells):
        for gx in range(cells):
            x = cx - radius + (gx + .5) * cell
            y = cy - radius + (gy + .5) * cell
            if (x - cx) ** 2 + (y - cy) ** 2 > (radius - cell) ** 2:
                continue
            v = (img.getpixel((gx, gy)) / 255) ** gamma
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


def profile_buttons(profiles, icons, x, y, delay=0.0, h=54, gap=14, max_width=None):
    """One card-style button per profile (icon tile, site label, handle) with a passing shine.

    Self-contained: every button carries its own gradient/clip ids, so this can be dropped into
    any SVG. Driven entirely by the "profiles" list in profile.json.
    If the row would be wider than max_width, it switches to a compact style (icon + handle,
    no site label) and, if needed, a smaller handle font, so it never runs into the avatar.
    """
    def widths(compact, cw):
        if compact:
            return [52 + len(p["handle"]) * cw for p in profiles]
        return [66 + max(len(p["handle"]) * 9.2, len(p["site"]) * 7.0) for p in profiles]

    compact, cw, fs = False, 9.2, 15.5
    ws = widths(False, cw)
    if max_width and sum(ws) + gap * (len(ws) - 1) > max_width:
        compact, gap = True, 10
        for cw, fs in ((8.6, 14.5), (8.0, 13.5), (7.4, 12.5)):
            ws = widths(True, cw)
            if sum(ws) + gap * (len(ws) - 1) <= max_width:
                break
    out, px = [], x
    for i, prof in enumerate(profiles):
        site, handle = prof["site"], prof["handle"]
        col = SITE_COLORS.get(site, PERI)
        w = ws[i]
        uid = f"pb{i}"
        icon = (f'<image href="{icons[site]}" x="{px + 13}" y="{y + 13}" width="28" height="28"/>' if site in icons
                else f'<circle cx="{px + 27}" cy="{y + h / 2}" r="7" fill="{col}"/>')
        out.append(f'''<g class="fade" style="animation-delay:{delay + i * .06:.2f}s">
      <defs>
        <linearGradient id="{uid}f" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{col}" stop-opacity=".28"/><stop offset=".55" stop-color="#131a45" stop-opacity=".95"/><stop offset="1" stop-color="#0c1033"/></linearGradient>
        <linearGradient id="{uid}s" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{col}"/><stop offset="1" stop-color="{col}" stop-opacity=".25"/></linearGradient>
        <clipPath id="{uid}c"><rect x="{px}" y="{y}" width="{w:.0f}" height="{h}" rx="14"/></clipPath>
      </defs>
      <rect x="{px}" y="{y + 4}" width="{w:.0f}" height="{h}" rx="14" fill="{col}" opacity=".10"/>
      <rect x="{px}" y="{y}" width="{w:.0f}" height="{h}" rx="14" fill="url(#{uid}f)" stroke="url(#{uid}s)" stroke-width="1.3"/>
      <rect x="{px + 8}" y="{y + 8}" width="38" height="38" rx="10" fill="#070a1f" stroke="{col}" stroke-opacity=".35"/>
      {icon}
      {f'<text x="{px + 54}" y="{y + h / 2 + fs * .36:.1f}" class="pbhandle" style="font-size:{fs}px">{escape(handle)}</text>' if compact else
       f'<text x="{px + 56}" y="{y + 22}" class="pbsite" fill="{col}">{escape(site.upper())}</text><text x="{px + 56}" y="{y + 42}" class="pbhandle">{escape(handle)}</text>'}
      <g clip-path="url(#{uid}c)"><rect class="shine" style="animation-delay:{3 + i * .35:.2f}s" x="{px - 60}" y="{y - 10}" width="34" height="{h + 20}" fill="#fff" opacity="0"/></g>
    </g>''')
        px += w + gap
    return "".join(out), px - gap


BUTTON_CSS = """
    .pbsite {{ font-family: {mono}; font-size: 9.5px; font-weight: 700; letter-spacing: 1.8px; }}
    .pbhandle {{ font-family: {mono}; font-size: 15.5px; font-weight: 700; fill: #f4f6ff; }}
    .shine {{ transform-box: fill-box; transform-origin: center; animation: shine 7s ease-in-out infinite; }}
    @keyframes shine {{ 0% {{ opacity: 0; transform: skewX(-20deg) translateX(0); }} 4% {{ opacity: .16; }}
      14% {{ opacity: .16; transform: skewX(-20deg) translateX(260px); }} 15%, 100% {{ opacity: 0; transform: skewX(-20deg) translateX(260px); }} }}
""".format(mono=MONO)


def portfolio_button(icons, right, y, max_width, delay, h=54):
    """Portfolio button, right-aligned; the address shrinks to fit so a longer domain still works."""
    if not PORTFOLIO.get("url"):
        return ""
    label = PORTFOLIO.get("label") or re.sub(r"^https?://(www\.)?|/$", "", PORTFOLIO["url"])
    fs = min(13.5, (max_width - 68) / (len(label) * .6))
    w = 54 + max(len(label) * fs * .6, 100) + 14
    x, col = right - w, SITE_COLORS["Portfolio"]
    icon = f'<image href="{icons["Portfolio"]}" x="{x + 11:.1f}" y="{y + 11}" width="32" height="32"/>' if "Portfolio" in icons else ""
    return f'''<g class="fade" style="animation-delay:{delay}s">
      <defs>
        <linearGradient id="pff" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{col}" stop-opacity=".30"/><stop offset=".6" stop-color="#2a1d4d" stop-opacity=".95"/><stop offset="1" stop-color="#131a45"/></linearGradient>
        <linearGradient id="pfs" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{col}"/><stop offset="1" stop-color="#7c5cff"/></linearGradient>
        <clipPath id="pfc"><rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" rx="14"/></clipPath>
      </defs>
      <rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" rx="14" fill="url(#pff)" stroke="url(#pfs)" stroke-width="1.6"/>
      {icon}
      <text x="{x + 54:.1f}" y="{y + 22}" class="pbsite" fill="{col}">PORTFOLIO</text>
      <text x="{x + 54:.1f}" y="{y + 42}" class="pbhandle" style="font-size:{fs:.1f}px">{escape(label)}</text>
      <path d="M{x + w - 23:.1f} {y + 21}l8 -8m-6.5 0h6.5v6.5" fill="none" stroke="{col}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
      <g clip-path="url(#pfc)"><rect class="shine" style="animation-delay:2.2s" x="{x - 60:.1f}" y="{y - 10}" width="34" height="{h + 20}" fill="#fff" opacity="0"/></g>
    </g>'''


def header(data):
    W, H = 1200, 560
    cx, cy, R = 900, 248, 186
    user, repos, langs = data["user"], data["repos"], data["langs"]
    pills, row_end = profile_buttons(PROFILES, data["icons"], x=70, y=280, delay=.5, max_width=615)
    portfolio = portfolio_button(data["icons"], right=max(650, row_end), y=350, max_width=210, delay=.7)
    stats = [("REPOSITORIES", user["public_repos"] if COUNT_FORKS else len(repos)), ("LANGUAGES", len(langs)),
             ("CONTRIBUTIONS", data["contributions"]), ("FOLLOWERS", user["followers"])]
    grid = "".join(f'<path d="M{x} 0V{H}" />' for x in range(0, W, 40)) + \
           "".join(f'<path d="M0 {y}H{W}" />' for y in range(0, H, 40))
    stat_svg = ""
    for i, (label, val) in enumerate(stats):
        x = 70 + i * 270
        stat_svg += (f'<g class="fade" style="animation-delay:{.7 + i * .06:.2f}s">'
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
    .hello {{ font-family: {MONO}; font-size: {HELLO_SIZE}px; font-weight: 700; letter-spacing: 4px; fill: {ORANGE}; }}
    .name {{ font-family: {PIXEL}; font-size: {NAME_SIZE}px; font-weight: 700; }}
    .role {{ font-family: {MONO}; font-size: {ROLE_SIZE}px; font-weight: 700; fill: #e9edff; }}
    {BUTTON_CSS}
    .status {{ font-family: {MONO}; font-size: 12.5px; fill: #a9b6ff; letter-spacing: .3px; }}
    .ping {{ transform-box: fill-box; transform-origin: center; animation: ping 2s ease-out infinite; }}
    @keyframes ping {{ 0% {{ transform: scale(.6); opacity: .5; }} 100% {{ transform: scale(1.8); opacity: 0; }} }}
    .lab {{ font-family: {MONO}; font-size: 10px; letter-spacing: 3px; fill: #6f79a8; }}
    .val {{ font-family: {SANS}; font-size: 30px; font-weight: 700; fill: #fff; }}
    .fade {{ opacity: 0; animation: fade .5s ease-out forwards; }}
    @keyframes fade {{ from {{ opacity: 0; transform: translateY(8px); }} to {{ opacity: 1; transform: none; }} }}
    .spin {{ transform-origin: {cx}px {cy}px; animation: spin 30s linear infinite; }}
    .spinr {{ transform-origin: {cx}px {cy}px; animation: spin 50s linear infinite reverse; }}
    @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
    .unveil {{ transform-box: fill-box; transform-origin: top; animation: unveil 1.2s .1s cubic-bezier(.4,0,.2,1) both; }}
    @keyframes unveil {{ from {{ transform: scaleY(0); }} to {{ transform: scaleY(1); }} }}
    .scan {{ animation: scan 7s .1s cubic-bezier(.4,0,.2,1) infinite; }}
    @keyframes scan {{ 0% {{ transform: translateY(0); opacity: 1; }} 17% {{ transform: translateY({2 * R}px); opacity: 1; }}
      22% {{ transform: translateY({2 * R}px); opacity: 0; }} 60% {{ transform: translateY(0); opacity: 0; }}
      66% {{ transform: translateY(0); opacity: 1; }} 100% {{ transform: translateY({2 * R}px); opacity: 1; }} }}
    .flick {{ animation: flick 6s steps(1) infinite; }}
    @keyframes flick {{ 0%, 92%, 96%, 100% {{ opacity: 1; }} 94% {{ opacity: .45; }} }}
  </style>
  <g clip-path="url(#card)">
    <rect width="{W}" height="{H}" fill="url(#bg)"/>
    <g stroke="#1a2050" stroke-width="1" opacity="0.55">{grid}</g>
    {stars_bg(rng, W, H, 50)}
    <text x="70" y="52" class="tag">{escape(USER.upper())} / LIVING IDENTITY</text>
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
    <text x="70" y="104" class="hello fade" style="animation-delay:.1s">HELLO, WORLD. I'M</text>
    <g class="fade" style="animation-delay:.25s">
      <text x="72" y="176" class="name" fill="url(#px2)" opacity="0.35">{escape(name_parts[0])}</text>
      <text x="70" y="174" class="name" fill="url(#px)">{escape(name_parts[0])}</text>
      <text x="72" y="248" class="name" fill="url(#px2)" opacity="0.35">{escape(name_parts[-1])}</text>
      <text x="70" y="246" class="name" fill="url(#px)">{escape(name_parts[-1])}</text>
    </g>
    <text x="70" y="374" class="role fade" style="animation-delay:.5s">{escape(ROLE)}{f'<tspan fill="#8a94c4" font-weight="400">  ·  {escape(LOCATION)}</tspan>' if LOCATION else ""}</text>
    {f'<g class="fade" style="animation-delay:.6s"><circle class="ping" cx="76" cy="403" r="7" fill="#3fb950" opacity=".25"/><circle cx="76" cy="403" r="4" fill="#3fb950"/><text x="90" y="407.5" class="status">{escape(STATUS)}</text></g>' if STATUS else ""}

    {pills}
    {portfolio}
    <path d="M70 440H{W - 70}" stroke="#232a55"/>
    {stat_svg}
  </g>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="20" fill="none" stroke="#2a3366"/>
</svg>
''')


# ----------------------------------------------------------------------------- repo galaxy
def galaxy(data):
    W, H = 1000, 440
    cx, cy = 628, 222
    repos, langs, per_repo = data["repos"], data["langs"], data["per_repo"]
    total = sum(langs.values()) or 1
    arms = [(n, b / total) for n, b in langs.most_common() if b / total >= 0.01][:5]
    rng = random.Random(7)
    tilt, squash, turns, R = -20.0, 0.46, 2.6, 255
    ct, st = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))

    def screen(r, th):
        """Galaxy-plane polar point -> screen point (same maths as the plane group's transform)."""
        X, Y = r * math.cos(th), r * math.sin(th) * squash
        return cx + X * ct - Y * st, cy + X * st + Y * ct

    # dust: drawn in the galaxy plane and spun as one group
    dust = []
    for k, (lang, share) in enumerate(arms):
        col = LANG_COLORS.get(lang, PERI)
        base = 2 * math.pi * k / len(arms)
        for _ in range(int(70 + 360 * share ** 0.6)):
            t = rng.random() ** 0.85
            j = 0.10 + 0.08 * t
            r = 24 + t * R + rng.uniform(-j, j) * 40
            th = base + t * turns + rng.uniform(-j, j)
            dust.append((r * math.cos(th), r * math.sin(th), rng.choice([0.9, 1.2, 1.6, 2.1]), col,
                         rng.uniform(.35, .95), rng.random() < .15))

    # repositories: stars on their language's arm, sized by code, orbiting with the dust
    arm_of = {lang: k for k, (lang, _) in enumerate(arms)}
    by_arm = {}
    for r in sorted(repos, key=lambda r: -sum(per_repo.get(r["name"], {}).values())):
        by_arm.setdefault(arm_of.get(r["language"], len(arms) - 1), []).append(r)
    bodies, tags = [], []
    steps = 72

    # Name tags are fixed to their dot (same orbit class, constant offset), so they never wander.
    def box(g, off, s):
        x, y = g["path"][s]
        return (x + off[0], y + off[1], x + off[0] + g["w"], y + off[1] + g["h"])

    def hits(a, b):
        return not (a[2] + 3 < b[0] or b[2] + 3 < a[0] or a[3] + 2 < b[1] or b[3] + 2 < a[1])

    def layout(order_rng):
        """Place repos along their arms (shuffled order) and give each tag its best fixed offset."""
        stars, named = [], []
        for k, rs in by_arm.items():
            base = 2 * math.pi * k / len(arms)
            rs = rs[:]
            if order_rng:
                order_rng.shuffle(rs)
            for i, r in enumerate(rs):
                t = 0.26 + 0.72 * (i + 0.5) / len(rs)
                rad, th0 = 24 + t * R, base + t * turns
                code = sum(per_repo.get(r["name"], {}).values())
                size = 2.6 + 1.5 * math.log10(code / 1000 + 1)
                path = [screen(rad, th0 + 2 * math.pi * s / steps) for s in range(steps + 1)]
                st_ = dict(r=r, rad=rad, th0=th0, size=size, col=LANG_COLORS.get(r["language"], PERI), path=path)
                stars.append(st_)
                if r["name"] in GALAXY_LABELS:
                    name = short(r["name"])
                    named.append(dict(st_, name=name, w=len(name) * 6.6 + 14, h=19))
        total, placed = 0, []
        for g in sorted(named, key=lambda g: -g["size"]):
            gap = g["size"] + 6
            options = [(gap, -g["h"] / 2), (-gap - g["w"], -g["h"] / 2), (gap, -g["h"] - 2), (gap, 2),
                       (-gap - g["w"], -g["h"] - 2), (-gap - g["w"], 2), (-g["w"] / 2, -g["h"] - gap), (-g["w"] / 2, gap),
                       (gap, -g["h"] - 14), (gap, 14), (-gap - g["w"], -g["h"] - 14), (-gap - g["w"], 14),
                       (-g["w"] / 2, -g["h"] - gap - 12), (-g["w"] / 2, gap + 12)]

            def cost(off):
                c = 0
                for s in range(steps):
                    b = box(g, off, s)
                    c += 3 * sum(hits(b, box(o, o["off"], s)) for o in placed)
                    c += 3 * (b[0] < 335 or b[2] > W - 6 or b[1] < 4 or b[3] > H - 4)
                return c

            g["off"] = min(options, key=cost)
            total += cost(g["off"])
            placed.append(g)
        return total, stars, placed

    # try a few hundred arrangements and keep the one whose tags never collide (deterministic seed)
    search = random.Random(11)
    best = layout(None)
    for _ in range(1500):
        if best[0] == 0:
            break
        cand = layout(search)
        if cand[0] < best[0]:
            best = cand
    _, stars_, named = best
    if best[0]:
        print(f"  galaxy: name tags touch in {best[0] // 3} orbit step(s); fewer galaxy_labels would clear it")

    def orbit(g, inner):
        """Carry `inner` around the tilted ellipse while keeping it upright (rotate, then undo the rotation)."""
        x, y = g["rad"] * math.cos(g["th0"]), g["rad"] * math.sin(g["th0"])
        return (f'<g transform="translate({cx} {cy}) rotate({tilt}) scale(1 {squash})"><g class="spin">'
                f'<g transform="translate({x:.2f} {y:.2f})"><g class="unspin">'
                f'<g transform="scale(1 {1 / squash:.5f}) rotate({-tilt})">{inner}</g></g></g></g></g>')

    for st_ in stars_:
        bodies.append(orbit(
            st_,
            f'<circle r="{st_["size"] * 2.4:.1f}" fill="{st_["col"]}" opacity="0.18"/>'
            f'<circle r="{st_["size"]:.1f}" fill="{st_["col"]}" stroke="#fff" stroke-opacity=".7" stroke-width=".8"/>'))
    tags = [orbit(g,
        f'<g transform="translate({g["off"][0]:.1f} {g["off"][1]:.1f})">'
        f'<rect width="{g["w"]:.1f}" height="{g["h"]}" rx="9.5" fill="#070a1f" fill-opacity=".9" stroke="{g["col"]}" stroke-opacity=".85"/>'
        f'<text x="7" y="13.6" class="lbl">{escape(g["name"])}</text></g>') for g in named]

    legend = "".join(
        f'<circle cx="40" cy="{282 + i * 24}" r="5" fill="{LANG_COLORS.get(n, PERI)}"/>'
        f'<text x="56" y="{286 + i * 24}" class="leg">{escape(n)}</text>'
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
    <linearGradient id="fade" x1="0" x2="1"><stop offset="0" stop-color="#0b1026"/><stop offset=".85" stop-color="#0b1026" stop-opacity=".85"/>
      <stop offset="1" stop-color="#0b1026" stop-opacity="0"/></linearGradient>
    <clipPath id="card"><rect width="{W}" height="{H}" rx="18"/></clipPath>
  </defs>
  <style>
    .k {{ font-family: {MONO}; font-size: 11px; font-weight: 700; letter-spacing: 3px; fill: {PERI}; }}
    .h {{ font-family: {SANS}; font-size: 28px; font-weight: 800; fill: #fff; }}
    .sub {{ font-family: {SANS}; font-size: 13px; font-weight: 600; fill: #a9b6ff; }}
    .note {{ font-family: {SANS}; font-size: 11.5px; fill: #8a94c4; }}
    .leg {{ font-family: {SANS}; font-size: 13px; font-weight: 600; fill: #e8ecff; }}
    .pct {{ font-family: {MONO}; font-size: 11px; fill: #a9b6ff; }}
    .lbl {{ font-family: {MONO}; font-size: 11.3px; font-weight: 700; fill: #ffffff; }}
    .lbl2 {{ font-family: {MONO}; font-size: 10.5px; font-weight: 500; fill: #c9d0f5; }}
    .spin {{ transform-origin: 0 0; animation: spin {GALAXY_SECONDS}s linear infinite; }}
    @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
    .unspin {{ transform-origin: 0 0; animation: spin {GALAXY_SECONDS}s linear infinite reverse; }}
    .breath {{ transform-origin: {cx}px {cy}px; animation: b 6s ease-in-out infinite; }}
    @keyframes b {{ 50% {{ transform: scale(1.1); opacity: .8; }} }}
  </style>
  <g clip-path="url(#card)">
    <rect width="{W}" height="{H}" fill="url(#bg)"/>
    {stars_bg(rng, W, H, 170)}
    <ellipse cx="{cx}" cy="{cy}" rx="320" ry="160" fill="url(#neb)" transform="rotate({tilt} {cx} {cy})"/>
    <g transform="translate({cx} {cy}) rotate({tilt}) scale(1 {squash})"><g class="spin">{dots(dust, rng)}</g></g>
    <g class="breath"><ellipse cx="{cx}" cy="{cy}" rx="56" ry="28" fill="url(#core)" transform="rotate({tilt} {cx} {cy})"/>
      <circle cx="{cx}" cy="{cy}" r="5" fill="#fff"/></g>
    {"".join(bodies)}
    {"".join(tags)}

    <rect width="330" height="{H}" fill="url(#fade)"/>
    <text x="34" y="62" class="k">REPO GALAXY</text>
    <text x="34" y="100" class="h">@{USER}</text>
    <text x="34" y="126" class="sub">{len(repos)} repositories · {len(langs)} languages</text>
    <text x="34" y="150" class="note">Each star is a repository, sized by its code.</text>
    <text x="34" y="168" class="note">Each arm is a language.</text>
    <text x="34" y="254" class="k">ARMS</text>
    {legend}
    <text x="{W - 20}" y="{H - 16}" text-anchor="end" class="note">click to explore repositories ↗</text>
  </g>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="18" fill="none" stroke="#3b4290" stroke-opacity=".7"/>
</svg>
''')


# ----------------------------------------------------------------------------- projects.list
def ago(iso):
    days = (dt.date.today() - dt.date.fromisoformat(iso[:10])).days
    if days < 1:
        return "today"
    if days < 14:
        return f"{days}d ago"
    if days < 60:
        return f"{days // 7}w ago"
    return f"{days // 30}mo ago"


def wrap(text, width, lines):
    words, out, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) <= width:
            cur = f"{cur} {w}".strip()
        else:
            out.append(cur)
            cur = w
    out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        out[-1] = out[-1][: width - 1].rstrip() + "…"
    return out


def projects(data):
    by_name = {r["name"]: r for r in data["repos"]}
    rows = [(by_name[n], d, live) for n, d, live in PROJECTS if n in by_name][:3]
    W, pad, gap, top, ch = 1000, 36, 20, 92, 176
    cw = (W - 2 * pad - gap * (len(rows) - 1)) / max(1, len(rows))
    H = top + ch + 34
    cards = []
    for i, (r, desc, live) in enumerate(rows):
        x, y = pad + i * (cw + gap), top
        code = data["per_repo"].get(r["name"], {})
        share = round(100 * max(code.values()) / sum(code.values())) if code else 100
        col = LANG_COLORS.get(r["language"], PERI)
        circ = 2 * math.pi * 26
        full = r["name"] if len(r["name"]) <= 38 else r["name"][:37] + "…"
        title = short(r["name"])
        lines = wrap(desc, 31, 2)
        lang = r["language"] or "Code"
        pill_w = len(lang) * 6.4 + 22
        status = ('<circle class="pulse" cx="{0}" cy="{1}" r="4" fill="#3fb950"/>'.format(x + cw - 18, y + 15) if live
                  else '<circle cx="{0}" cy="{1}" r="4" fill="{2}"/>'.format(x + cw - 18, y + 15, PERI))
        cards.append(f'''<g class="card" style="animation-delay:{.2 + i * .15:.2f}s">
      <rect x="{x:.1f}" y="{y}" width="{cw:.1f}" height="{ch}" rx="12" fill="#0b0e26" fill-opacity=".82" stroke="#4b52a8" stroke-opacity=".75"/>
      <path d="M{x:.1f} {y + 30}H{x + cw:.1f}" stroke="#4b52a8" stroke-opacity=".6"/>
      <text x="{x + 16:.1f}" y="{y + 19}" class="tab">• {escape(full)}</text>
      {status}
      <text x="{x + 16:.1f}" y="{y + 60}" class="title">{escape(title)}<tspan class="cur"> _</tspan></text>
      {"".join(f'<text x="{x + 16:.1f}" y="{y + 82 + j * 17}" class="desc">{escape(l)}</text>' for j, l in enumerate(lines))}
      <circle cx="{x + cw - 46:.1f}" cy="{y + 92}" r="26" fill="none" stroke="#252a5c" stroke-width="7"/>
      <circle class="ring" cx="{x + cw - 46:.1f}" cy="{y + 92}" r="26" fill="none" stroke="{col}" stroke-width="7"
        stroke-dasharray="{circ * share / 100:.1f} {circ:.1f}" transform="rotate(-90 {x + cw - 46:.1f} {y + 92})"/>
      <text x="{x + cw - 46:.1f}" y="{y + 96}" text-anchor="middle" class="pct">{share}%</text>
      <rect x="{x + 16:.1f}" y="{y + 118}" width="{pill_w:.1f}" height="20" rx="10" fill="#1a1f4d" stroke="#4b52a8"/>
      <text x="{x + 16 + pill_w / 2:.1f}" y="{y + 132}" text-anchor="middle" class="pill">{escape(lang)}</text>
      <text x="{x + 16:.1f}" y="{y + 160}" class="meta">updated {ago(r["pushed_at"])}</text>
      <text x="{x + cw - 16:.1f}" y="{y + 160}" text-anchor="end" class="{"live" if live else "code"}">{"● LIVE" if live else "SOURCE"}</text>
    </g>''')

    write("projects.svg", f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b0e26"/><stop offset="1" stop-color="#090a1c"/></linearGradient>
    <radialGradient id="g1" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#7c3aed" stop-opacity=".40"/><stop offset="1" stop-color="#7c3aed" stop-opacity="0"/></radialGradient>
    <radialGradient id="g2" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#db2777" stop-opacity=".25"/><stop offset="1" stop-color="#db2777" stop-opacity="0"/></radialGradient>
    <radialGradient id="g3" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#14b8a6" stop-opacity=".22"/><stop offset="1" stop-color="#14b8a6" stop-opacity="0"/></radialGradient>
    <clipPath id="panel"><rect width="{W}" height="{H}" rx="18"/></clipPath>
  </defs>
  <style>
    .k {{ font-family: {MONO}; font-size: 12px; letter-spacing: 3px; fill: {PERI}; }}
    .cmd {{ font-family: {MONO}; font-size: 12px; fill: #8a94c4; }}
    .tab {{ font-family: {MONO}; font-size: 10.5px; fill: #a9b6ff; }}
    .title {{ font-family: {MONO}; font-size: 15px; font-weight: 700; fill: #fff; }}
    .desc {{ font-family: {MONO}; font-size: 11px; fill: #a3acd6; }}
    .pct {{ font-family: {MONO}; font-size: 11px; font-weight: 700; fill: #fff; }}
    .pill {{ font-family: {MONO}; font-size: 10px; fill: #c9d0f5; }}
    .meta {{ font-family: {MONO}; font-size: 11px; fill: #8a94c4; }}
    .live {{ font-family: {MONO}; font-size: 10px; font-weight: 700; letter-spacing: 1.5px; fill: #3fb950; }}
    .code {{ font-family: {MONO}; font-size: 10px; font-weight: 700; letter-spacing: 1.5px; fill: {PERI}; }}
    .card {{ opacity: 0; animation: in .8s ease-out forwards; }}
    @keyframes in {{ from {{ opacity: 0; transform: translateY(10px); }} to {{ opacity: 1; transform: none; }} }}
    .ring {{ animation: ring 1.6s .5s ease-out both; }}
    @keyframes ring {{ from {{ stroke-dasharray: 0 200; }} }}
    .cur {{ fill: {PERI}; animation: blink 1s steps(1) infinite; }}
    @keyframes blink {{ 50% {{ opacity: 0; }} }}
    .pulse {{ animation: p 1.6s ease-in-out infinite; }}
    @keyframes p {{ 50% {{ opacity: .3; }} }}
    .a {{ animation: drift 16s ease-in-out infinite; }}
    .b {{ animation: drift 22s ease-in-out infinite reverse; }}
    @keyframes drift {{ 50% {{ transform: translate(60px, 24px); }} }}
  </style>
  <g clip-path="url(#panel)">
    <rect width="{W}" height="{H}" fill="url(#bg)"/>
    <ellipse class="a" cx="560" cy="40" rx="300" ry="140" fill="url(#g1)"/>
    <ellipse class="b" cx="900" cy="{H - 30}" rx="260" ry="140" fill="url(#g2)"/>
    <ellipse class="a" cx="300" cy="{H}" rx="300" ry="120" fill="url(#g3)"/>
    <text x="{pad}" y="50" class="k">PROJECTS.LIST</text>
    <text x="{pad + 160}" y="50" class="cmd">./projects.sh --featured</text>
    <text x="{W - pad}" y="50" text-anchor="end" class="cmd">{len(rows)} projects</text>
    <path d="M{pad} 66H{W - pad}" stroke="#4b52a8" stroke-opacity=".7"/>
    {"".join(cards)}
  </g>
  <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="18" fill="none" stroke="#4b52a8" stroke-opacity=".8"/>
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
  <text x="427" y="182" text-anchor="middle" font-family="{MONO}" font-size="12" letter-spacing="2" fill="#dbe2ff" opacity="0.85">{escape(FOOTER.upper())}</text>
</svg>
''')


# ----------------------------------------------------------------------------- tech stack rows
def tech_stack():
    """One image per tech row. If skillicons.dev is down, the previous image simply stays."""
    for row, ids in TECH.items():
        try:
            write(f"tech-{row}.svg", load_icon(f"https://skillicons.dev/icons?i={','.join(ids)}&perline=50"))
        except OSError as err:
            print(f"! could not refresh tech-{row}.svg ({err}); keeping the old one")


if __name__ == "__main__":
    data = collect()
    header(data)
    galaxy(data)
    projects(data)
    tagline()
    footer()
    tech_stack()
