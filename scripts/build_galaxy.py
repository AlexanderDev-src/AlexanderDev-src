#!/usr/bin/env python3
"""Draws the profile README's galaxy images into assets/galaxy/.

GitHub strips CSS and scripts from a README, so every styled part is an SVG image with its fonts
embedded. Change any text below and run `python3 scripts/build_galaxy.py` again.
Needs fonttools and brotli (pacman -S python-fonttools python-brotli). Fonts download once into .cache/.
"""

import base64
import io
import math
import urllib.request
from html import escape
from pathlib import Path

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "galaxy"
CACHE = ROOT / ".cache" / "fonts"

W = 832
ACCENT = "#A9C4F0"
INK = "#F2F6FF"
LABEL = "#8A9AB6"

FONTS = {
    "serif": "https://fonts.gstatic.com/s/instrumentserif/v5/jizBRFtNs2ka5fXjeivQ4LroWlx-2zI.ttf",
    "serif-italic": "https://fonts.gstatic.com/s/instrumentserif/v5/jizHRFtNs2ka5fXjeivQ4LroWlx-6zATiw.ttf",
    "sans": "https://fonts.gstatic.com/s/inter/v20/UcCO3FwrK3iLTeHuS_nVMrMxCp50SjIw2boKoduKmMEVuLyfMZg.ttf",
    "sans-semi": "https://fonts.gstatic.com/s/inter/v20/UcCO3FwrK3iLTeHuS_nVMrMxCp50SjIw2boKoduKmMEVuGKYMZg.ttf",
    "mono": "https://fonts.gstatic.com/s/jetbrainsmono/v24/tDbY2o-flEEny0FZhsfKu5WU4zr3E_BX0PnT8RD8yKxjPQ.ttf",
}
# CSS family and style for each font key.
FACE = {
    "serif": ("G Serif", "normal", 400),
    "serif-italic": ("G Serif", "italic", 400),
    "sans": ("G Sans", "normal", 400),
    "sans-semi": ("G Sans", "normal", 600),
    "mono": ("G Mono", "normal", 400),
}


def font_path(key):
    path = CACHE / f"{key}.ttf"
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(FONTS[key], path)
    return path


_fonts = {}


def font(key):
    if key not in _fonts:
        _fonts[key] = TTFont(font_path(key))
    return _fonts[key]


def width(key, size, text, spacing=0.0):
    f = font(key)
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    adv = sum(hmtx[cmap.get(ord(c), cmap[ord("?")])][0] for c in text)
    return adv * size / upm + spacing * size * len(text)


def wrap(key, size, text, max_w):
    lines, line = [], ""
    for word in text.split():
        test = f"{line} {word}".strip()
        if line and width(key, size, test) > max_w:
            lines.append(line)
            line = word
        else:
            line = test
    return lines + [line]


class Svg:
    """Collects the shapes of one image and the text each font has to draw."""

    def __init__(self, w, h, title):
        self.w, self.h, self.title = w, h, title
        self.body, self.defs, self.css, self.used = [], [], [], {}

    def add(self, s):
        self.body.append(s)

    def text(self, x, y, s, key, size, fill, spacing=0.0, anchor="start", extra=""):
        self.used.setdefault(key, set()).update(s)
        family, style, weight = FACE[key]
        ls = f' letter-spacing="{spacing * size:.2f}"' if spacing else ""
        self.add(
            f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-style="{style}" font-weight="{weight}" '
            f'font-size="{size}" fill="{fill}" text-anchor="{anchor}"{ls}{extra}>{escape(s)}</text>'
        )

    def font_faces(self):
        out = []
        for key, chars in self.used.items():
            sub = Subsetter(Options())
            sub.populate(text="".join(chars) + " ")
            f = TTFont(font_path(key))
            sub.subset(f)
            f.flavor = "woff2"
            buf = io.BytesIO()
            f.save(buf)
            family, style, weight = FACE[key]
            data = base64.b64encode(buf.getvalue()).decode()
            out.append(
                f"@font-face{{font-family:'{family}';font-style:{style};font-weight:{weight};"
                f"src:url(data:font/woff2;base64,{data}) format('woff2')}}"
            )
        return "".join(out)

    def save(self, name):
        css = self.font_faces() + "".join(self.css)
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
            f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(self.title)}">'
            f"<title>{escape(self.title)}</title><defs><style>{css}</style>{''.join(self.defs)}</defs>"
            + "".join(self.body)
            + "</svg>"
        )
        (OUT / name).write_text(svg)
        print(f"{name}: {len(svg) // 1024} KB")


TWINKLE = (
    ".star{animation:twinkle 6s ease-in-out infinite}"
    "@keyframes twinkle{0%,100%{opacity:.25}50%{opacity:1}}"
    "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
)


def stars(svg, n, w, h, seed):
    """The design's seeded starfield, so the sky looks the same on every build."""
    s = seed

    def r():
        nonlocal s
        s = (s * 16807) % 2147483647
        return (s - 1) / 2147483646

    for _ in range(n):
        pick = r()
        size = 2.5 if pick < 0.07 else 1.6 if pick < 0.35 else 1
        x, y, d = r() * w, r() * h, r() * 6
        svg.add(f'<circle class="star" cx="{x:.1f}" cy="{y:.1f}" r="{size / 2}" fill="#DCE8FF" style="animation-delay:{d:.2f}s"/>')


def panel(svg, w, h, fill="#060912", stroke="#1E2A40", rx=16):
    svg.add(f'<rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="{rx}" fill="{fill}" stroke="{stroke}"/>')


def pill(svg, x, y, label, size, pad_x, pad_y, stroke="#2A3854", fill="#E6ECF5", bg="none"):
    """A rounded tag. Returns its width."""
    w = width("mono", size, label) + pad_x * 2
    h = size + pad_y * 2 + 2
    svg.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h}" rx="{h / 2}" fill="{bg}" stroke="{stroke}"/>')
    svg.text(x + pad_x, y + pad_y + size * 0.85 + 1, label, "mono", size, fill)
    return w


def planet_gradient(svg, gid, stops, cx="35%", cy="30%"):
    s = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops)
    svg.defs.append(f'<radialGradient id="{gid}" cx="{cx}" cy="{cy}" r="75%">{s}</radialGradient>')


def glow_filter(svg, fid, blur):
    svg.defs.append(
        f'<filter id="{fid}" x="-200%" y="-200%" width="500%" height="500%"><feGaussianBlur stdDeviation="{blur}"/></filter>'
    )


# 01 · The system: a sun with two orbiting planets and a belt of languages.
def system():
    h = 672
    svg = Svg(W, h, "Alexander Sanford (Patcharapol Pantawee), CS at Khon Kaen University. System ALX: planets Nabla and Social × Mental Health orbit the sun, with a belt of languages.")
    svg.css.append(TWINKLE)
    svg.defs.append(
        '<radialGradient id="bg" cx="50%" cy="58%" r="45%"><stop offset="0" stop-color="#A9C4F0" stop-opacity=".12"/>'
        '<stop offset="1" stop-color="#060912" stop-opacity="0"/></radialGradient>'
    )
    panel(svg, W, h)
    svg.add(f'<rect x="0" y="0" width="{W}" height="{h}" rx="16" fill="url(#bg)"/>')
    stars(svg, 130, W, 700, 13)

    svg.text(32, 80, "Alexander Sanford", "serif", 56, INK)
    svg.text(32, 108, "Patcharapol Pantawee · CS @ Khon Kaen University · TH", "mono", 12, "#9AA8BF")
    svg.text(800, 88, "SYSTEM ALX", "mono", 11, LABEL, 0.14, "end")
    svg.text(800, 106, "2 PLANETS · 1 BELT", "mono", 11, LABEL, 0.14, "end")

    cx, cy = W / 2, 124 + 270
    # Each orbit turns as a group; whatever rides on it turns back the same amount, so labels stay upright.
    spin = lambda name, dur, start: (
        f".{name}{{transform-box:view-box;transform-origin:{cx}px {cy}px;animation:{name} {dur}s linear infinite}}"
        f"@keyframes {name}{{from{{transform:rotate({start}deg)}}to{{transform:rotate({start + 360}deg)}}}}"
    )
    counter = lambda name, dur, start, x, y: (
        f".{name}{{transform-box:view-box;transform-origin:{x:.1f}px {y:.1f}px;animation:{name} {dur}s linear infinite}}"
        f"@keyframes {name}{{from{{transform:rotate({-start}deg)}}to{{transform:rotate({-start - 360}deg)}}}}"
    )

    # Belt of languages.
    belt_r, langs = 244, ["TypeScript", "C++", "Python", "Java", "Go · learning"]
    svg.css.append(spin("belt", 220, 0))
    svg.add(f'<g class="belt"><circle cx="{cx}" cy="{cy}" r="{belt_r}" fill="none" stroke="#2A3854" stroke-dasharray="3 4"/>')
    for i, label in enumerate(langs):
        a = i / len(langs) * math.tau + 0.6
        x, y = cx + belt_r * math.sin(a), cy - belt_r * math.cos(a)
        svg.css.append(counter(f"tag{i}", 220, 0, x, y))
        w = width("mono", 11, label) + 30
        svg.add(f'<g class="tag{i}"><rect x="{x - w / 2:.1f}" y="{y - 11:.1f}" width="{w:.1f}" height="22" rx="11" fill="#0A1020" stroke="#2A3854"/>')
        svg.add(f'<circle cx="{x - w / 2 + 12:.1f}" cy="{y:.1f}" r="2" fill="#9AA8BF"/>')
        svg.text(x - w / 2 + 20, y + 4, label, "mono", 11, "#C9D6EC")
        svg.add("</g>")
    svg.add("</g>")

    # Orbit II: Social × Mental Health, a ringed planet.
    r2 = 188
    planet_gradient(svg, "p2", [(0, "#F2F6FF"), (0.55, "#9FB3D6"), (1, "#2C3A58")])
    svg.css.append(spin("orbit2", 64, 140))
    svg.css.append(counter("counter2", 64, 140, cx, cy - r2))
    px, py = cx, cy - r2
    svg.add(f'<g class="orbit2"><circle cx="{cx}" cy="{cy}" r="{r2}" fill="none" stroke="#2E3E5E"/><g class="counter2">')
    svg.add(f'<circle cx="{px}" cy="{py}" r="10" fill="url(#p2)"/>')
    svg.add(f'<ellipse cx="{px}" cy="{py}" rx="18" ry="3" fill="none" stroke="#C9D6EC"/>')
    svg.text(px + 24, py + 4, "II · SOCIAL × MENTAL HEALTH", "mono", 11, "#C9D6EC", 0.12)
    svg.add("</g></g>")

    # Orbit I: Nabla, the brightest planet.
    r1 = 120
    planet_gradient(svg, "p1", [(0, "#FFFFFF"), (0.5, ACCENT), (1, "#24365C")])
    glow_filter(svg, "g1", 7)
    svg.css.append(spin("orbit1", 36, 0))
    svg.css.append(counter("counter1", 36, 0, cx, cy - r1))
    px, py = cx, cy - r1
    svg.add(f'<g class="orbit1"><circle cx="{cx}" cy="{cy}" r="{r1}" fill="none" stroke="{ACCENT}" stroke-opacity=".9"/><g class="counter1">')
    svg.add(f'<circle cx="{px}" cy="{py}" r="14" fill="#A9C4F0" opacity=".55" filter="url(#g1)"/>')
    svg.add(f'<circle cx="{px}" cy="{py}" r="13" fill="url(#p1)"/>')
    svg.text(px + 23, py + 4, "I · NABLA", "mono", 11, INK, 0.12)
    svg.add("</g></g>")

    # The sun.
    planet_gradient(svg, "sun", [(0, "#FFFFFF"), (0.4, "#DCE8FF"), (1, "#7E97C4")], "38%", "32%")
    glow_filter(svg, "g2", 30)
    glow_filter(svg, "g3", 60)
    svg.css.append(".corona{animation:corona 5s ease-in-out infinite}@keyframes corona{0%,100%{opacity:.7}50%{opacity:1}}")
    svg.add(f'<circle class="corona" cx="{cx}" cy="{cy}" r="70" fill="#A9C4F0" opacity=".18" filter="url(#g3)"/>')
    svg.add(f'<circle class="corona" cx="{cx}" cy="{cy}" r="50" fill="#A9C4F0" opacity=".45" filter="url(#g2)"/>')
    svg.add(f'<circle cx="{cx}" cy="{cy}" r="46" fill="url(#sun)"/>')
    svg.text(cx, cy + 12, "AS", "serif", 34, "#0A1020", anchor="middle")

    svg.text(32, 650, "Always learning, always shipping.", "serif-italic", 22, ACCENT)
    svg.text(800, 647, "featured planets · details below", "mono", 11, "#6E7F9C", anchor="end")
    svg.save("system.svg")


# 02 · Featured planets: a label strip, then one card per planet (each links to its repo).
def planets_label():
    svg = Svg(W, 28, "Featured planets: 2 public repos")
    svg.text(4, 18, "02 / FEATURED PLANETS", "mono", 11, LABEL, 0.14)
    svg.text(W - 4, 18, "2 PUBLIC REPOS", "mono", 11, LABEL, 0.14, "end")
    svg.save("planets-label.svg")


def card(file, title, planet, about, stat, stat_note, tags, ringed=False):
    w, pad = 408, 20
    inner = w - pad * 2
    lines = wrap("sans", 13, about, inner)
    text_top = 60
    rule_y = text_top + len(lines) * 20.15 + 12
    stat_y = rule_y + 12 + 22
    tags_y = stat_y + 12
    h = round(tags_y + 18 + pad)
    svg = Svg(w, h, f"Planet {planet}: {title}. {about} {stat}: {stat_note}. View repo.")
    panel(svg, w, h, "#080C18", "#24314A", 12)

    if ringed:
        planet_gradient(svg, "pc", [(0, "#F2F6FF"), (0.55, "#9FB3D6"), (1, "#2C3A58")])
        svg.add('<circle cx="40" cy="34" r="12" fill="url(#pc)"/>')
        svg.add('<ellipse cx="40" cy="34" rx="20" ry="4" fill="none" stroke="#C9D6EC" transform="rotate(-12 40 34)"/>')
        tx = pad + 40 + 12
    else:
        planet_gradient(svg, "pc", [(0, "#FFFFFF"), (0.5, ACCENT), (1, "#24365C")])
        glow_filter(svg, "gc", 6)
        svg.add(f'<circle cx="34" cy="34" r="14" fill="{ACCENT}" opacity=".45" filter="url(#gc)"/>')
        svg.add('<circle cx="34" cy="34" r="14" fill="url(#pc)"/>')
        tx = pad + 28 + 12
    svg.text(tx, 29, f"PLANET {planet}", "mono", 10, LABEL, 0.12)
    svg.text(tx, 53, title, "serif", 26, INK)

    for i, line in enumerate(lines):
        svg.text(pad, text_top + 15 + i * 20.15, line, "sans", 13, "#B4C0D4")
    svg.add(f'<line x1="{pad}" y1="{rule_y:.1f}" x2="{w - pad}" y2="{rule_y:.1f}" stroke="#1A2438"/>')
    svg.text(pad, stat_y, stat, "serif", 26, ACCENT)
    svg.text(pad + width("serif", 26, stat) + 8, stat_y, stat_note, "mono", 11, "#9AA8BF")

    x = pad
    for tag in tags:
        x += pill(svg, x, tags_y, tag, 10, 8, 3) + 4
    svg.text(w - pad, tags_y + 13, "View repo →", "mono", 11, ACCENT, anchor="end")
    svg.save(file)


# 03 · Now building: the architecture drawn as planet layers.
def building():
    pad, left = 24, 24 + 160 + 24
    col = W - left - pad
    about = "Database project for a mobile phone shop: domain-driven core, Clean Architecture layers from Domain out to Elysia and PostgreSQL."
    tags = [("TypeScript", False), ("Bun", False), ("Elysia", False), ("PostgreSQL", False),
            ("DDD", True), ("Clean Architecture", True), ("Database design", True)]
    lines = wrap("sans", 14, about, col)

    # Lay the tags out first to know the height.
    rows, x, row = [], 0, []
    for label, accent in tags:
        tw = width("mono", 11, label) + 20
        if row and x + tw > col:
            rows.append(row)
            row, x = [], 0
        row.append((label, accent, x))
        x += tw + 6
    rows.append(row)

    title_y = pad + 12 + 12 + 30
    text_top = title_y + 12
    tags_top = text_top + len(lines) * 22.4 + 12
    content_h = tags_top + len(rows) * 25 - 6 + pad
    h = round(max(160 + pad * 2, content_h))
    off = (h - content_h) / 2 if content_h < h else 0

    svg = Svg(W, h, f"Now building: Phone Shop System. {about} In progress, private org repo.")
    panel(svg, W, h)

    ccx, ccy = pad + 80, h / 2
    planet_gradient(svg, "core", [(0, "#FFFFFF"), (0.48, ACCENT), (1, "#2C4372")], "38%", "32%")
    glow_filter(svg, "gk", 9)
    for r, fill, stroke in [(80, "#0B1222", "#2A3854"), (60, "#101A31", "#2E3E5E"), (40, "#16233F", "#3A4C70")]:
        svg.add(f'<circle cx="{ccx}" cy="{ccy}" r="{r - 0.5}" fill="{fill}" stroke="{stroke}"/>')
    svg.css.append(".core{animation:core 4s ease-in-out infinite}@keyframes core{0%,100%{opacity:.4}50%{opacity:.8}}"
                   ".dot{animation:core 3.2s ease-in-out infinite}@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    svg.add(f'<circle class="core" cx="{ccx}" cy="{ccy}" r="24" fill="{ACCENT}" filter="url(#gk)"/>')
    svg.add(f'<circle cx="{ccx}" cy="{ccy}" r="22" fill="url(#core)"/>')

    y0 = pad + 10 + off
    svg.text(left, y0, "03 / NOW BUILDING", "mono", 11, LABEL, 0.14)
    lock_w = width("mono", 11, "PRIVATE ORG REPO", 0.14)
    lx = W - pad - lock_w
    svg.text(lx, y0, "PRIVATE ORG REPO", "mono", 11, "#C9D6EC", 0.14)
    svg.add(f'<g transform="translate({lx - 17:.1f} {y0 - 10:.1f})" fill="none" stroke="#C9D6EC" stroke-width="1.2">'
            '<rect x="2" y="5.5" width="8" height="5.5" rx="1"/><path d="M4 5.5V4a2 2 0 0 1 4 0v1.5"/></g>')
    ip_w = width("mono", 11, "IN PROGRESS", 0.14)
    ix = lx - 17 - 12 - ip_w
    svg.text(ix, y0, "IN PROGRESS", "mono", 11, "#C9D6EC", 0.14)
    svg.add(f'<circle class="dot" cx="{ix - 9:.1f}" cy="{y0 - 4:.1f}" r="3" fill="{ACCENT}"/>')

    svg.text(left, title_y + off, "Phone Shop System", "serif", 32, INK, -0.01)
    for i, line in enumerate(lines):
        svg.text(left, text_top + off + 16 + i * 22.4, line, "sans", 14, "#B4C0D4")
    for r, row in enumerate(rows):
        for label, accent, x in row:
            pill(svg, left + x, tags_top + off + r * 25, label, 11, 10, 4,
                 ACCENT if accent else "#2A3854", INK if accent else "#E6ECF5")
    svg.save("building.svg")


# 04 · Signal from the core: the closing note. The links sit under it in the README.
def signal():
    pad, col = 32, 620
    quote = wrap("serif", 28, "I'd rather understand a system than just use it.", col)
    about = wrap("sans", 14, "Born 2006, studying CS in Khon Kaen, Thailand. This profile logs my progress; from humble beginnings to everything yet to come.", col)
    quote_top = pad + 11 + 12
    about_top = quote_top + len(quote) * 35 + 12
    h = round(about_top + len(about) * 22.4 + pad)
    svg = Svg(W, h, "Signal from the core: I'd rather understand a system than just use it.")
    svg.css.append(TWINKLE)
    panel(svg, W, h)
    stars(svg, 30, W, h, 57)
    svg.text(pad, pad + 10, "04 / SIGNAL FROM THE CORE", "mono", 11, LABEL, 0.14)
    for i, line in enumerate(quote):
        svg.text(pad, quote_top + 26 + i * 35, line, "serif", 28, INK)
    for i, line in enumerate(about):
        svg.text(pad, about_top + 16 + i * 22.4, line, "sans", 14, "#B4C0D4")
    svg.save("signal.svg")


def portfolio():
    w, h = 320, 56
    svg = Svg(w, h, "Visit my portfolio: alexanderdev-src.github.io")
    svg.add(f'<rect width="{w}" height="{h}" rx="{h / 2}" fill="#E6ECF5"/>')
    svg.text(24, 25, "Visit my portfolio", "sans-semi", 14, "#060912")
    svg.text(24, 41, "alexanderdev-src.github.io", "mono", 11, "#3A4A68")
    svg.add(f'<circle cx="{w - 28}" cy="28" r="16" fill="#060912"/>')
    svg.css.append(".arrow{animation:nudge 2.4s ease-in-out infinite}@keyframes nudge{0%,100%{transform:translateX(0)}50%{transform:translateX(3px)}}"
                   "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    svg.add(f'<g class="arrow"><path d="M{w - 35} 28h14M{w - 27} 22l6 6-6 6" stroke="#E6ECF5" stroke-width="1.5" fill="none" stroke-linecap="round" stroke-linejoin="round"/></g>')
    svg.save("portfolio.svg")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    system()
    planets_label()
    card("planet-nabla.svg", "Nabla", "I",
         "Tiny reverse-mode autodiff engine + neural net library in C++23. Header-only, no dependencies.",
         "98.40%", "MNIST accuracy · PyTorch 98.50%", ["C++23", "OpenMP", "MIT"])
    card("planet-social.svg", "Social × Mental Health", "II",
         "How daily lifestyle and social media use relate to mental health. Two-person data science study.",
         "DASS-21", "Thai version · NHANES + own survey", ["Data science", "NHANES", "Survey"], ringed=True)
    building()
    signal()
    portfolio()
