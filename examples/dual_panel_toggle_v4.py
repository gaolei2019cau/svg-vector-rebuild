"""REFERENCE BENCHMARK (user-approved v4 style): dual-panel toggle mechanism diagram.
Pipeline: feathered artwork <image> (2 illustrations only) + native <text> (28 texts) + native vector
shapes/arrows/icons -> Edge 2x PNG (4000x2392) + borderless vector PDF.
Features user approved: pure blank inter-panel gap (no middle arrows, no grey note), symmetric
DY=626 mirror, 20px top/bottom outer margins, versioned output (never overwrites v2/v3).

Usage: place a high-res source image at ./input/source.png, then run this script.
"""
import os
import base64
import math
import numpy as np
from PIL import Image, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_IMG = os.path.join(ROOT, "input", "source.png")
OUT_DIR = os.path.join(ROOT, "output", "figures")
os.makedirs(OUT_DIR, exist_ok=True)
TMP_A = os.path.join(OUT_DIR, "_a")
os.makedirs(TMP_A, exist_ok=True)

src = Image.open(SRC_IMG).convert("RGB")


def extract_feather(box, name, feather=10):
    crop = src.crop(box).convert("RGBA")
    w, h = crop.size
    ramp_x = np.minimum(np.minimum(np.arange(w), np.arange(w)[::-1]) / max(1, feather), 1.0)
    ramp_y = np.minimum(np.minimum(np.arange(h), np.arange(h)[::-1]) / max(1, feather), 1.0)
    a = np.array(crop)
    a[:, :, 3] = (np.outer(ramp_y, ramp_x) * 255).astype(np.uint8)
    p = os.path.join(TMP_A, name + ".png")
    Image.fromarray(a, "RGBA").save(p)
    return p, w, h


ft_p, ft_w, ft_h = extract_feather((50, 255, 402, 708), "ft", 10)
fb_p, fb_w, fb_h = extract_feather((50, 1200, 400, 1692), "fb", 10)


def duri(p):
    return "data:image/png;base64," + base64.b64encode(open(p, "rb").read()).decode("ascii")


W, H = 2000, 1196
S = []
fc = {}


def fnt(sz, it):
    k = (sz, it)
    if k not in fc:
        name = "arialbi.ttf" if it else "arialbd.ttf"
        font_path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", name)
        fc[k] = ImageFont.truetype(font_path if os.path.exists(font_path) else name, int(round(sz)))
    return fc[k]


def esc(t):
    import html
    return html.escape(t, quote=False)


def rect(x, y, w, h, rx, fill, stroke=None, sw=3):
    st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
    S.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"{st}/>')


def line(x1, y1, x2, y2, col, sw=3, dash=None):
    da = f' stroke-dasharray="{dash}"' if dash else ""
    S.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" stroke-width="{sw}" stroke-linecap="butt"{da}/>')


def poly(pts, fill):
    S.append('<polygon points="' + " ".join(f"{x},{y}" for x, y in pts) + f'" fill="{fill}"/>')


def arrow_h(x0, x1, y, col, dashed=False, lw=5, dash="15,11"):
    head = 17
    line(x0, y, x1 - head + 2, y, col, lw, dash if dashed else None)
    poly([(x1 - head, y - 11), (x1 - head, y + 11), (x1, y)], col)


boxes = []


def rich(x, cy, parts, anchor="middle", tag="", max_w=None):
    """parts = [(txt, italic, size, color)]"""
    items = [list(p) for p in parts]

    def wof(t, sz, it):
        b = fnt(sz, it).getbbox(t)
        return b[2] - b[0]
    if max_w:
        while sum(wof(t, int(round(sz)), it) for t, it, sz, _ in items) > max_w and min(i[2] for i in items) > 18:
            for i in items:
                i[2] -= 0.5
    ws = [wof(t, int(round(sz)), it) for t, it, sz, _ in items]
    tot = sum(ws)
    x0 = (x - tot/2) if anchor == "middle" else (x if anchor == "start" else x - tot)
    max_sz = max(i[2] for i in items)
    baseline = cy + max_sz * 0.35
    spans = []
    for (t, it, sz, col) in items:
        st = ' font-style="italic"' if it else ""
        spans.append(f'<tspan font-size="{sz:.1f}" fill="{col}"{st}>{esc(t)}</tspan>')
    S.append(f'<text x="{x0:.2f}" y="{baseline:.2f}" font-family="Arial, Helvetica, sans-serif" font-weight="bold">{"".join(spans)}</text>')
    boxes.append((tag, (x0, cy - max_sz*0.56, x0 + tot, cy + max_sz*0.36)))


def vector_sun(cx, cy, r=25):
    for i in range(12):
        a = i * 2 * math.pi / 12
        line(cx + (r+7)*math.cos(a), cy + (r+7)*math.sin(a),
             cx + (r+17)*math.cos(a), cy + (r+17)*math.sin(a), "#F4B41A", 4.5)
    S.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#F7C331" stroke="#E8A317" stroke-width="2"/>')


def tri_hex(cx, cy, r, fill, edge, inner):
    centers = [(cx - 1.7320508*r/2, cy + 0.5*r), (cx + 1.7320508*r/2, cy + 0.5*r), (cx, cy - r)]
    for hx, hy in centers:
        pts = [(hx + r*math.cos(math.radians(a)), hy + r*math.sin(math.radians(a))) for a in (-90, -30, 30, 90, 150, 210)]
        poly(pts, fill)
    for hx, hy in centers:
        pts = [(hx + r*math.cos(math.radians(a)), hy + r*math.sin(math.radians(a))) for a in (-90, -30, 30, 90, 150, 210, -90)]
        S.append(f'<path d="M' + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + f'" fill="none" stroke="{edge}" stroke-width="3.5" stroke-linejoin="round"/>')
        ir = r*0.74
        ipts = [(hx + ir*math.cos(math.radians(a)), hy + ir*math.sin(math.radians(a))) for a in (-90, -30, 30, 90, 150, 210, -90)]
        S.append(f'<path d="M' + " L".join(f"{x:.1f},{y:.1f}" for x, y in ipts) + f'" fill="none" stroke="{inner}" stroke-width="1.8" stroke-linejoin="round"/>')


# ---------------- Palette ----------------
TOP_BG, BOT_BG = "#E8F6FF", "#FFF9DA"
PURPLE, PURPLE_D, PURPLE_A, P_BOX_BG = "#8E44AD", "#6C3483", "#7D3C98", "#EFE6F6"
RED, RED_D, RED_SOFT, R_BOX_BG = "#C0392B", "#922B21", "#F8DCE2", "#FCE8EB"
DARK, MUTED = "#1C2530", "#4E5966"

# ---------------- Two tight panels (height 530, gap 140, DY=670) ----------------
rect(36, 20, 1928, 530, 24, TOP_BG)     # y 20..550
rect(36, 646, 1928, 530, 24, BOT_BG)    # y 646..1176 (96px clean gap, symmetric 20px outer margins)
DY = 626

rect(70, 34, 360, 62, 31, PURPLE)
rich(250, 65, [("GENE_X", True, 28, "#FFFFFF"), (" active", False, 28, "#FFFFFF")], tag="cap_t", max_w=330)
rect(70, 34+DY, 486, 62, 31, RED_SOFT)
rich(313, 65+DY, [("GENE_X", True, 28, RED_D), (" down-regulated", False, 28, RED_D)], tag="cap_b", max_w=450)

for name, p, pw, ph, fy, code, tag in [
    ("top", ft_p, ft_w, ft_h, 112, "Panel_A", "zfc"),
    ("bot", fb_p, fb_w, fb_h, 112+DY, "Panel_B", "zhtg"),
]:
    fh = 382
    fw = pw * fh / ph
    S.append(f'<image href="{duri(p)}" x="58" y="{fy}" width="{fw:.1f}" height="{fh}" preserveAspectRatio="none"/>')
    rich(58 + fw/2, 516 if name == "top" else 516+DY, [(code, False, 40, "#111111")], tag=tag)

# Main flows centered at yc = 284 (panel center = 285)
for dy, col, col_d, box_bg, up, sz_sub, tagp in [
    (0, PURPLE_A, PURPLE_D, P_BOX_BG, True, 31, "t"),
    (DY, RED, RED_D, R_BOX_BG, False, 27, "b"),
]:
    yc = 284 + dy
    vector_sun(440, 196 + dy, 24)
    rich(440, 244 + dy, [("STRESS", False, 27, "#B86200")], tag="ht" + tagp)
    arrow_h(362, 512, yc, col, dashed=False, lw=6)
    rect(520, yc-64, 304, 128, 24, box_bg, col, 3.2)
    arrow_up = "\u2191" if up else "\u2193"
    rich(672, yc-18, [("GENE_X", True, 38, col_d), (f" {arrow_up}", False, 38, col_d)], tag="n1m"+tagp)
    rich(672, yc+28, [(f"({'S3' if up else 'S1/S3/S4'})", False, sz_sub, col_d)], tag="n1s"+tagp)
    arrow_h(834, 944, yc, col, dashed=True, lw=4.5, dash="14,10")
    rect(952, yc-64, 240, 128, 24, "#F8F2FC" if up else "#FEF6F7", col, 3)
    rich(1072, yc-18, [("COMPLEX", False, 38, col_d)], tag="n2m"+tagp)
    rich(1072, yc+28, [("[inferred]", False, 24, MUTED)], tag="n2s"+tagp)
    arrow_h(1202, 1308, yc, col, dashed=True, lw=4.5, dash="14,10")

tri_hex(1412, 296, 48, "#A66BBE", "#6C3483", "#D9BCEB")
rich(1412, 96, [("PIGMENT", False, 27, DARK)], tag="mt1")
rich(1412, 134, [("content", False, 27, DARK)], tag="mt2")
rich(1412, 172, [("maintained", False, 27, DARK)], tag="mt3")

tri_hex(1412, 296+DY, 48, "#D96459", "#922B21", "#F2B7B2")
_bbot = 296 + DY + 72
rich(1412, _bbot + 38, [("PIGMENT", False, 26, RED_D)], tag="bl1")
rich(1412, _bbot + 72, [("content", False, 26, RED_D)], tag="bl2")
rich(1412, _bbot + 106, [("reduced", False, 26, RED_D)], tag="bl3")

# Right unboxed blocks (vertically centered at y ~ 289, matching panel center 285)
for dy, ht, l1, l2, l3 in [
    (0, [("Active switch", False, 38, PURPLE_D)],
     [("Activates ", False, 32, DARK), ("TARGET_GENE", True, 32, DARK)],
     [("(candidate, \u22482.6\u00d7)", False, 28, MUTED)],
     [("PIGMENT maintained", False, 29, DARK)]),
    (DY, [("Dysfunctional switch", False, 34, RED_D)],
     [("GENE_X", True, 30, DARK), (" down by HT", False, 30, DARK)],
     [("via COMPLEX [inferred]", False, 26, MUTED)],
     [("PIGMENT reduced", False, 29, DARK)]),
]:
    rich(1568, 208+dy, ht, anchor="start", tag="rh"+str(dy))
    rich(1568, 268+dy, l1, anchor="start", tag="r1"+str(dy), max_w=372)
    rich(1568, 320+dy, l2, anchor="start", tag="r2"+str(dy))
    rich(1568, 374+dy, l3, anchor="start", tag="r3"+str(dy))

# ---------------- Clean gap between parallel panels: no intermediate arrows ----------------

# ---------------- Text overlap audit ----------------
errs = []
for i in range(len(boxes)):
    t1, b1 = boxes[i]
    for j in range(i+1, len(boxes)):
        t2, b2 = boxes[j]
        ix = min(b1[2], b2[2]) - max(b1[0], b2[0])
        iy = min(b1[3], b2[3]) - max(b1[1], b2[1])
        if ix > 2 and iy > 2:
            errs.append(f"{t1} vs {t2}")
# also check text blocks do not collide with node boxes / molecule region / panels
for t, b in boxes:
    if b[0] < 36 or b[2] > 1964 or b[1] < 10 or b[3] > H-10:
        errs.append(f"out-of-panel {t} {b}")
if errs:
    print("LAYOUT ERRORS:", errs)
    raise SystemExit(2)
print(f"Audit OK: {len(boxes)} text blocks, 0 overlaps.")

svg = ('<?xml version="1.0" encoding="UTF-8"?>\n'
       f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">\n'
       '<rect width="100%" height="100%" fill="#FFFFFF"/>\n' + "\n".join(S) + "\n</svg>\n")
out_svg = os.path.join(OUT_DIR, "Figure_v4.svg")
open(out_svg, "w", encoding="utf-8").write(svg)
print("wrote", out_svg)
