"""Generates the galaxy-themed SVGs for the profile README.

    python scripts/build_svgs.py

Edit the data below (TAGLINES, NODES, HUD text...) and rerun.
Style inspired by github.com/morgan-mordata/morgan-mordata (MIT); palette
#05070D (void) / #334480 (structure) / #8DA2FF (periwinkle highlight).
"""

import math
import random
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent.parent / "assets"
OUT.mkdir(exist_ok=True)

NAME = "Aditya Vikram Chaudhary"
SUBTITLE = "Aspiring Software Developer • MERN Stack • DSA"
TAGLINES = [
    "Running to stay a hero...",
    "Building full-stack apps with MERN & TypeScript.",
    "Grinding DSA on LeetCode & Codeforces.",
    "Shipping AI agents that actually do things.",
]
HUD_LEFT = "GALACTIC TELEMETRY // THE-AVC"
HUD_RIGHT = "REPOSITORIES: 20 • ORBIT: LIVE"
FOCUS = "FOCUS: MERN • TYPESCRIPT • AI AGENTS • DSA"

LANG = {"TS": "#6aa6ff", "JS": "#f1e05a", "HTML": "#ff7a59", "PY": "#ffb25b", "CPP": "#ff6f9f"}
# label, language, position (x, y) on the 1000x500 canvas
NODES = [
    ("ThreatScope", "TS", (262, 150)),
    ("Chatspace", "JS", (512, 112)),
    ("RevRecovery-AI", "TS", (770, 148)),
    ("Blogspace", "JS", (330, 262)),
    ("Panacea", "TS", (690, 262)),
    ("Content-Intel", "TS", (205, 360)),
    ("Campus-Hire", "JS", (500, 388)),
    ("OneStopMovie", "HTML", (800, 362)),
    ("AquaGuard", "PY", (115, 238)),
    ("LeetCode_AVC", "CPP", (888, 250)),
]

VOID, STRUCT, PERI = "#05070D", "#334480", "#8DA2FF"
SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "'Fira Code', 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"


def write(name, svg):
    (OUT / name).write_text(svg, encoding="utf-8")
    print("wrote", name)


# ----------------------------------------------------------------------------- waves
def wave_paths(top, flip=False):
    """Three layered, morphing waves. top=True draws a header, else a footer."""
    layers = [
        (0.38, "glow", 14, [(158, 205, 122, 165, 202, 175, 152), (174, 130, 206, 155, 115, 188, 168)]),
        (0.62, "main", 11, [(166, 125, 202, 158, 125, 182, 162), (148, 196, 126, 174, 206, 145, 148)]),
        (0.92, "main", 9, [(148, 192, 118, 160, 196, 168, 144), (162, 122, 194, 148, 112, 176, 158)]),
    ]
    out = []
    for op, grad, dur, shapes in layers:
        ds = []
        for a, b, c, d, f, g, h in shapes:
            if top:
                ds.append(f"M0,0 L854,0 L854,{a} C690,{b} 510,{c} 340,{d} C190,{f} 85,{g} 0,{h} Z")
            else:
                ds.append(f"M0,210 L854,210 L854,{210 - a} C690,{210 - b} 510,{210 - c} 340,{210 - d} "
                          f"C190,{210 - f} 85,{210 - g} 0,{210 - h} Z")
        out.append(f'<path fill="url(#{grad})" opacity="{op}" d="{ds[0]}">'
                   f'<animate attributeName="d" dur="{dur}s" repeatCount="indefinite" values="{ds[0]};{ds[1]};{ds[0]}"/></path>')
    return "\n  ".join(out)


WAVE_DEFS = f'''<defs>
    <linearGradient id="main" x1="0%" y1="0%" x2="100%" y2="25%">
      <stop offset="0%" stop-color="#0d1117"/><stop offset="28%" stop-color="#22305E"/>
      <stop offset="50%" stop-color="{STRUCT}"/><stop offset="72%" stop-color="#22305E"/><stop offset="100%" stop-color="#0d1117"/>
    </linearGradient>
    <linearGradient id="glow" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#0d1117" stop-opacity="0.2"/><stop offset="50%" stop-color="{PERI}" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#0d1117" stop-opacity="0.2"/>
    </linearGradient>
  </defs>'''


def header():
    rng = random.Random(1)
    sparks = "".join(
        f'<circle cx="{rng.uniform(20, 834):.0f}" cy="{rng.uniform(10, 140):.0f}" r="{rng.choice([0.7, 1, 1.3])}" fill="#fff">'
        f'<animate attributeName="opacity" values="0.1;0.8;0.1" dur="{rng.uniform(3, 7):.1f}s" begin="{rng.uniform(0, 4):.1f}s" repeatCount="indefinite"/></circle>'
        for _ in range(28))
    write("header-wave.svg", f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 854 210" width="100%">
  {WAVE_DEFS}
  <style>
    .title {{ font-family: {SANS}; font-size: 50px; font-weight: 700; fill: #fff; text-anchor: middle; letter-spacing: -0.5px; }}
    .subtitle {{ font-family: {SANS}; font-size: 18px; font-weight: 500; fill: #dbe2ff; text-anchor: middle; letter-spacing: 0.6px; }}
    .hero {{ animation: up .9s cubic-bezier(.22,1,.36,1) both; }}
    @keyframes up {{ from {{ opacity: 0; transform: translateY(6px); }} to {{ opacity: 1; transform: none; }} }}
  </style>
  {wave_paths(True)}
  {sparks}
  <g class="hero">
    <text x="427" y="82" class="title">{escape(NAME)}</text>
    <text x="427" y="120" class="subtitle">{escape(SUBTITLE)}</text>
  </g>
</svg>
''')


def footer():
    write("footer-wave.svg", f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 854 210" width="100%">
  {WAVE_DEFS}
  {wave_paths(False)}
  <text x="427" y="182" text-anchor="middle" font-family="{MONO}" font-size="12" letter-spacing="2" fill="#dbe2ff" opacity="0.85">RUNNING TO STAY A HERO...</text>
</svg>
''')


# ----------------------------------------------------------------------------- typing tagline
def tagline():
    w, cw, hold, step = 440, 8, 1.2, 0.065  # width, char width, seconds held, seconds per char
    # timeline per line: type, hold, erase
    spans = [(len(t) * step, hold, len(t) * step * 0.4) for t in TAGLINES]
    total = sum(a + b + c for a, b, c in spans)
    texts, t0 = [], 0.0
    for t, (ty, ho, er) in zip(TAGLINES, spans):
        full = len(t) * cw
        x = (w - full) / 2
        k = [0, t0 / total, (t0 + ty) / total, (t0 + ty + ho) / total, (t0 + ty + ho + er) / total, 1]
        k = [round(v, 5) for v in k]
        steps = len(t)
        # discrete typing: build per-char keyframes
        vals, keys = [0], [0.0]
        if t0 > 0:
            vals.append(0); keys.append(k[1])
        for i in range(1, steps + 1):
            vals.append(i * cw); keys.append(round((t0 + i * step) / total, 5))
        vals.append(full); keys.append(k[3])
        vals.append(0); keys.append(k[4])
        if k[4] < 1:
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


# ----------------------------------------------------------------------------- galaxy
def galaxy():
    W, H, cx, cy = 1000, 500, 500, 255
    rng = random.Random(42)

    # spiral arms in "galaxy space" (a circle), squashed into an ellipse by the parent transform
    arms, dust = [], []
    for a in range(3):
        base = a * 2 * math.pi / 3
        pts = []
        for i in range(70):
            t = i / 69
            r = 30 + t * 400
            th = base + t * 3.4
            pts.append((r * math.cos(th), r * math.sin(th)))
        d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        arms.append(f'<path d="{d}" fill="none" stroke="url(#arm)" stroke-width="{14 - a * 2}" stroke-linecap="round" opacity="0.55"/>')
        arms.append(f'<path d="{d}" fill="none" stroke="{PERI}" stroke-width="1.2" stroke-dasharray="2 10" opacity="0.6"/>')
        for _ in range(40):
            t = rng.random()
            r = 30 + t * 400 + rng.uniform(-18, 18)
            th = base + t * 3.4 + rng.uniform(-0.12, 0.12)
            col = rng.choice([PERI, "#c4b5fd", "#7dd3fc", "#f0abfc"])
            dust.append(f'<circle cx="{r * math.cos(th):.1f}" cy="{r * math.sin(th):.1f}" r="{rng.choice([1.2, 1.8, 2.4])}" fill="{col}" opacity="{rng.uniform(.35, .9):.2f}"/>')

    stars = "".join(
        f'<circle cx="{rng.uniform(8, W - 8):.0f}" cy="{rng.uniform(40, H - 40):.0f}" r="{rng.choice([0.6, 0.9, 1.2])}" fill="#fff" opacity="{rng.uniform(.2, .8):.2f}">'
        + (f'<animate attributeName="opacity" values="0.8;0.1;0.8" dur="{rng.uniform(3, 7):.1f}s" begin="{rng.uniform(0, 5):.1f}s" repeatCount="indefinite"/>' if rng.random() < .5 else "")
        + "</circle>" for _ in range(90))

    nodes = []
    for i, (label, lang, (x, y)) in enumerate(NODES):
        col = LANG[lang]
        bw = len(label) * 7.6 + 18
        nodes.append(f'''<g>
      <line x1="{cx}" y1="{cy}" x2="{x}" y2="{y}" stroke="{STRUCT}" stroke-width="0.8" stroke-dasharray="2 6" opacity="0.6"/>
      <circle cx="{x}" cy="{y}" r="11" fill="{col}" opacity="0.18"><animate attributeName="r" values="9;14;9" dur="{3 + i % 4}s" repeatCount="indefinite"/></circle>
      <circle cx="{x}" cy="{y}" r="5" fill="{col}"/>
      <rect x="{x - bw / 2:.1f}" y="{y - 34}" width="{bw:.1f}" height="20" rx="4" fill="{VOID}" fill-opacity="0.85" stroke="{STRUCT}"/>
      <text x="{x}" y="{y - 20}" text-anchor="middle" class="lbl">{escape(label)}</text>
    </g>''')

    legend_items = [("TypeScript", "TS"), ("JavaScript", "JS"), ("HTML", "HTML"), ("Python", "PY"), ("C++", "CPP")]
    legend, lx = [], 24
    for name, key in legend_items:
        legend.append(f'<circle cx="{lx + 4}" cy="{H - 52}" r="4" fill="{LANG[key]}"/><text x="{lx + 14}" y="{H - 48}" class="hud dim">{name}</text>')
        lx += len(name) * 7.4 + 36

    write("galaxy.svg", f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%">
  <defs>
    <radialGradient id="bg" cx="50%" cy="50%" r="60%">
      <stop offset="0%" stop-color="#1a1f4d"/><stop offset="55%" stop-color="#0a0d1f"/><stop offset="100%" stop-color="{VOID}"/>
    </radialGradient>
    <radialGradient id="core" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ffffff"/><stop offset="18%" stop-color="#e0e7ff"/>
      <stop offset="45%" stop-color="{PERI}" stop-opacity="0.55"/><stop offset="100%" stop-color="{PERI}" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="arm" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#6d5dfc"/><stop offset="100%" stop-color="#2dd4bf"/>
    </linearGradient>
    <filter id="blur"><feGaussianBlur stdDeviation="5"/></filter>
    <clipPath id="frame"><rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18"/></clipPath>
  </defs>
  <style>
    .hud {{ font-family: {MONO}; font-size: 12px; letter-spacing: 2px; fill: #cbd5ff; }}
    .dim {{ fill: #7c88b8; letter-spacing: 1px; }}
    .acc {{ fill: {PERI}; }}
    .lbl {{ font-family: {MONO}; font-size: 12px; font-weight: 600; fill: #e8ecff; }}
    .spin {{ transform-origin: 0 0; animation: spin 140s linear infinite; }}
    @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
    .breath {{ transform-origin: {cx}px {cy}px; animation: breath 5s ease-in-out infinite; }}
    @keyframes breath {{ 50% {{ transform: scale(1.12); opacity: .85; }} }}
  </style>
  <g clip-path="url(#frame)">
    <rect width="{W}" height="{H}" fill="url(#bg)"/>
    {stars}
    <g transform="translate({cx} {cy}) scale(1 0.42)">
      <g class="spin">
        <g filter="url(#blur)">{"".join(a for a in arms if 'url(#arm)' in a)}</g>
        {"".join(a for a in arms if 'dasharray' in a)}
        {"".join(dust)}
        <circle r="210" fill="none" stroke="{STRUCT}" stroke-dasharray="3 9" opacity="0.7"/>
        <circle r="330" fill="none" stroke="{STRUCT}" stroke-dasharray="3 9" opacity="0.5"/>
      </g>
    </g>
    <line x1="80" y1="70" x2="150" y2="94" stroke="#fff" stroke-opacity="0.5">
      <animate attributeName="opacity" values="0;1;0;0" keyTimes="0;.05;.12;1" dur="9s" repeatCount="indefinite"/>
    </line>
    {"".join(nodes)}
    <g class="breath">
      <circle cx="{cx}" cy="{cy}" r="60" fill="url(#core)"/>
      <circle cx="{cx}" cy="{cy}" r="9" fill="#fff"/>
    </g>
    <rect x="{cx - 44}" y="{cy - 38}" width="88" height="22" rx="4" fill="{VOID}" fill-opacity="0.9" stroke="{PERI}"/>
    <text x="{cx}" y="{cy - 23}" text-anchor="middle" class="lbl">the-avc</text>

    <circle cx="30" cy="32" r="5" fill="#34d399"><animate attributeName="opacity" values="1;.3;1" dur="1.6s" repeatCount="indefinite"/></circle>
    <text x="44" y="36" class="hud" font-weight="700">{escape(HUD_LEFT)}</text>
    <text x="{W - 24}" y="36" text-anchor="end" class="hud acc">{escape(HUD_RIGHT)}</text>
    {"".join(legend)}
    <text x="24" y="{H - 22}" class="hud dim">{escape(FOCUS)}</text>
    <text x="{W - 24}" y="{H - 22}" text-anchor="end" class="hud" fill="#7dd3fc">TAP TO EXPLORE REPOSITORIES ↗</text>
  </g>
  <rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="18" fill="none" stroke="{STRUCT}" stroke-width="1.5"/>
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
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0b1030"/><stop offset="1" stop-color="{VOID}"/></linearGradient>
  </defs>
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


if __name__ == "__main__":
    header()
    tagline()
    galaxy()
    dsa_card()
    footer()
