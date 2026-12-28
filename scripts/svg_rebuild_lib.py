"""Reusable library for TRUE-vector SVG reconstruction (SVG 矢量重构).

Core guarantee:
- Text is emitted as native <text> with real font-family / font-weight / font-style (NEVER rasterized,
  NEVER traced into outline paths, NEVER wrapped whole-canvas <image> fake SVG).
- Frames, panels, capsules, arrows, lines, geometric icons are native SVG shapes.
- Complex artwork (e.g. painted flowers) may be feather-extracted and embedded as <image>;
  callers MUST declare this honestly as "mixed/partial vector" and pass allow_images=N to verify().

Dependencies: Python stdlib + numpy + Pillow; Microsoft Edge (or Chrome) for PNG/PDF export.
"""
import base64
import html
import math
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageFont

FONT_PATHS = {
    (False, False): r"C:\Windows\Fonts\arial.ttf",
    (True, False): r"C:\Windows\Fonts\arialbd.ttf",
    (False, True): r"C:\Windows\Fonts\ariali.ttf",
    (True, True): r"C:\Windows\Fonts\arialbi.ttf",
}

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def find_browser(explicit=None):
    if explicit and os.path.exists(explicit):
        return explicit
    for p in EDGE_CANDIDATES:
        if os.path.exists(p):
            return p
    for name in ("msedge", "chrome", "chromium"):
        w = shutil.which(name)
        if w:
            return w
    raise FileNotFoundError("No Edge/Chrome browser found for headless SVG rendering.")


def esc(t):
    return html.escape(str(t), quote=False)


def extract_feather(src_img, box, out_png_path, feather=10):
    """Crop complex artwork from a bitmap with a smooth alpha ramp on all 4 edges.

    Artwork interior pixels are NEVER modified. Returns (png_path, w, h).
    Note: the caller should pass a `box` that fully encloses the subject with clean background
    margins so feathering only fades uniform background, never the subject itself.
    """
    if isinstance(src_img, (str, os.PathLike)):
        src_img = Image.open(src_img).convert("RGB")
    else:
        src_img = src_img.convert("RGB")
    crop = src_img.crop(tuple(int(v) for v in box)).convert("RGBA")
    w, h = crop.size
    feather = max(1, int(feather))
    ramp_x = np.minimum(np.minimum(np.arange(w), np.arange(w)[::-1]) / feather, 1.0)
    ramp_y = np.minimum(np.minimum(np.arange(h), np.arange(h)[::-1]) / feather, 1.0)
    a = np.array(crop)
    a[:, :, 3] = np.minimum(a[:, :, 3], (np.outer(ramp_y, ramp_x) * 255).astype(np.uint8))
    os.makedirs(os.path.dirname(os.path.abspath(out_png_path)), exist_ok=True)
    Image.fromarray(a, "RGBA").save(out_png_path)
    return out_png_path, w, h


class SvgCanvas:
    """Builds self-contained SVG (embedded images are base64 data URIs) with text collision audit."""

    def __init__(self, w, h, bg="#FFFFFF", font_family="Arial, Helvetica, sans-serif",
                 font_paths=None, default_bold=True):
        self.W, self.H = int(round(w)), int(round(h))
        self.bg = bg
        self.font_family = font_family
        self.font_paths = dict(FONT_PATHS)
        if font_paths:
            self.font_paths.update(font_paths)
        self.default_bold = default_bold
        self.S = []
        self.boxes = []           # text bounding boxes (tag, x0, y0, x1, y1)
        self.shapes = []          # avoid-collision shape rects (tag, x0, y0, x1, y1)
        self.expected_images = 0
        self._fc = {}

    def _font(self, sz, italic=False, bold=None):
        b = self.default_bold if bold is None else bold
        key = (int(round(sz)), bool(italic), bool(b))
        if key not in self._fc:
            fp = self.font_paths.get((bool(b), bool(italic))) or FONT_PATHS[(bool(b), bool(italic))]
            self._fc[key] = ImageFont.truetype(fp, key[0])
        return self._fc[key]

    def text_width(self, t, sz, italic=False, bold=None):
        bb = self._font(sz, italic, bold).getbbox(t)
        return bb[2] - bb[0]

    # ---------------- Primitives ----------------
    def rect(self, x, y, w, h, rx=0, fill="#FFFFFF", stroke=None, sw=3, tag="", avoid_text=False):
        st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        self.S.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"{st}/>')
        if avoid_text:
            self.shapes.append((tag or "rect", (x, y, x + w, y + h)))

    def circle(self, cx, cy, r, fill, stroke=None, sw=2):
        st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        self.S.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}"{st}/>')

    def line(self, x1, y1, x2, y2, col, sw=3, dash=None, cap="butt"):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.S.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{col}" '
                      f'stroke-width="{sw}" stroke-linecap="{cap}"{da}/>')

    def poly(self, pts, fill):
        self.S.append('<polygon points="' + " ".join(f"{x},{y}" for x, y in pts) + f'" fill="{fill}"/>')

    def arrow(self, x0, y0, x1, y1, col, lw=5, head=17, half_h=11, dashed=False, dash="15,11"):
        """Straight arrow along any angle (horizontal/vertical/diagonal) with clean triangular head."""
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy)
        if L < 1e-6:
            return
        ux, uy = dx / L, dy / L
        px, py = -uy, ux
        bx, by = x1 - ux * head, y1 - uy * head
        self.line(x0, y0, bx + ux * 2, by + uy * 2, col, lw, dash if dashed else None)
        self.poly([(bx + px * half_h, by + py * half_h),
                   (bx - px * half_h, by - py * half_h), (x1, y1)], col)

    def arrow_h(self, x0, x1, y, col, dashed=False, lw=5, dash="15,11"):
        self.arrow(x0, y, x1, y, col, lw=lw, dashed=dashed, dash=dash)

    def tri_hex(self, cx, cy, r, fill, edge, inner, sw_edge=3.5, sw_inner=1.8):
        """Triple-hexagon cluster. True top vertex = cy - 2*r, true bottom = cy + 1.5*r."""
        centers = [(cx - 1.7320508 * r / 2, cy + 0.5 * r),
                   (cx + 1.7320508 * r / 2, cy + 0.5 * r), (cx, cy - r)]
        angs = (-90, -30, 30, 90, 150, 210)
        for hx, hy in centers:
            pts = [(hx + r * math.cos(math.radians(a)), hy + r * math.sin(math.radians(a))) for a in angs]
            self.poly(pts, fill)
        for hx, hy in centers:
            for rr, col, sw in ((r, edge, sw_edge), (r * 0.74, inner, sw_inner)):
                pts = [(hx + rr * math.cos(math.radians(a)), hy + rr * math.sin(math.radians(a)))
                       for a in angs + (-90,)]
                self.S.append(f'<path d="M' + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
                              + f'" fill="none" stroke="{col}" stroke-width="{sw}" stroke-linejoin="round"/>')

    @staticmethod
    def tri_hex_true_bounds(cx, cy_param, r):
        top, bot = cy_param - 2 * r, cy_param + 1.5 * r
        return {"top": top, "bottom": bot, "left": cx - 1.7320508 * r,
                "right": cx + 1.7320508 * r, "true_center_y": (top + bot) / 2}

    def vector_sun(self, cx, cy, r=25, body="#F7C331", edge="#E8A317", ray="#F4B41A"):
        for i in range(12):
            a = i * 2 * math.pi / 12
            self.line(cx + (r + 7) * math.cos(a), cy + (r + 7) * math.sin(a),
                      cx + (r + 17) * math.cos(a), cy + (r + 17) * math.sin(a), ray, 4.5)
        self.circle(cx, cy, r, body, edge, 2)

    # ---------------- Rich text (mixed italic gene + upright symbols) ----------------
    def rich(self, x, cy, parts, anchor="middle", tag="", max_w=None, min_sz=16,
             bold=None, font_weight=None):
        """parts: list of (txt, italic, size, color) or (txt, italic, size, color, bold_override).

        Measures REAL glyph advance via PIL font metrics before emitting <text>.
        Automatically shrinks uniformly when max_w is given. Registers bbox for overlap audit.
        """
        b_default = self.default_bold if bold is None else bold
        items = []
        for p in parts:
            t, it, sz, col = p[0], bool(p[1]), float(p[2]), p[3]
            b = b_default if len(p) < 5 else bool(p[4])
            items.append([t, it, sz, col, b])
        if max_w:
            def tot_w():
                return sum(self.text_width(t, int(round(sz)), it, b) for t, it, sz, _, b in items)
            guard = 0
            while tot_w() > max_w and min(i[2] for i in items) > min_sz and guard < 200:
                for it_item in items:
                    it_item[2] -= 0.5
                guard += 1
        ws = [self.text_width(t, int(round(sz)), it, b) for t, it, sz, _, b in items]
        tot = sum(ws)
        x0 = (x - tot / 2) if anchor == "middle" else (x if anchor == "start" else x - tot)
        max_sz = max(i[2] for i in items)
        baseline = cy + max_sz * 0.35
        spans = []
        for t, it, sz, col, b in items:
            st = ' font-style="italic"' if it else ""
            fw = font_weight or ("bold" if b else "normal")
            spans.append(f'<tspan font-size="{sz:.1f}" font-weight="{fw}" fill="{col}"{st}>{esc(t)}</tspan>')
        fw_all = font_weight or ("bold" if b_default else "normal")
        self.S.append(f'<text x="{x0:.2f}" y="{baseline:.2f}" font-family="{self.font_family}" '
                      f'font-weight="{fw_all}">{"".join(spans)}</text>')
        self.boxes.append((tag or f"text_{len(self.boxes)}",
                           (x0, cy - max_sz * 0.56, x0 + tot, cy + max_sz * 0.36)))
        return (x0, cy - max_sz * 0.56, x0 + tot, cy + max_sz * 0.36)

    # ---------------- Images (ONLY for complex artwork explicitly allowed) ----------------
    def add_image_png(self, png_path, x, y, w=None, h=None, stretch=False):
        raw = open(png_path, "rb").read()
        uri = "data:image/png;base64," + base64.b64encode(raw).decode("ascii")
        im = Image.open(png_path)
        pw, ph = im.size
        if w is None and h is None:
            w, h = pw, ph
        elif w is None:
            w = pw * h / ph
        elif h is None:
            h = ph * w / pw
        par = "none" if stretch else "xMidYMid meet"
        self.S.append(f'<image href="{uri}" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
                      f'preserveAspectRatio="{par}"/>')
        self.expected_images += 1

    def raw_svg(self, svg_fragment):
        """Insert trusted custom vector markup (e.g. <path> from vector drawing)."""
        self.S.append(svg_fragment)

    # ---------------- Audit & export ----------------
    def audit(self, tol=2, margin=10, raise_on_error=True):
        errs = []
        for i in range(len(self.boxes)):
            t1, b1 = self.boxes[i]
            for j in range(i + 1, len(self.boxes)):
                t2, b2 = self.boxes[j]
                ix = min(b1[2], b2[2]) - max(b1[0], b2[0])
                iy = min(b1[3], b2[3]) - max(b1[1], b2[1])
                if ix > tol and iy > tol:
                    errs.append(f"text-text overlap: {t1} vs {t2}")
        for t, b in self.boxes:
            if b[0] < margin or b[2] > self.W - margin or b[1] < margin or b[3] > self.H - margin:
                errs.append(f"out-of-canvas text: {t} {tuple(round(v,1) for v in b)}")
            for st, sb in self.shapes:
                ix = min(b[2], sb[2]) - max(b[0], sb[0])
                iy = min(b[3], sb[3]) - max(b[1], sb[1])
                if ix > tol and iy > tol:
                    errs.append(f"text-shape overlap: {t} hits {st}")
        if errs and raise_on_error:
            raise RuntimeError("SVG layout audit FAILED:\n  " + "\n  ".join(errs))
        return errs

    def svg_string(self):
        return ('<?xml version="1.0" encoding="UTF-8"?>\n'
                f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.W}" height="{self.H}" '
                f'viewBox="0 0 {self.W} {self.H}">\n'
                f'<rect width="100%" height="100%" fill="{self.bg}"/>\n'
                + "\n".join(self.S) + "\n</svg>\n")

    def save(self, svg_path, audit=True):
        if audit:
            self.audit(raise_on_error=True)
        os.makedirs(os.path.dirname(os.path.abspath(svg_path)), exist_ok=True)
        open(svg_path, "w", encoding="utf-8").write(self.svg_string())
        return svg_path


def render_svg(svg_path, out_stem=None, scale=2, make_pdf=True, make_png=True, browser=None):
    """Render self-contained SVG to 2x PNG (exact size asserted) and borderless vector PDF.

    PDF export preserves <text> as embedded-font text and shapes as vectors; embedded raster
    <image> artwork stays raster (mixed vector). Returns dict of output paths.
    """
    browser = find_browser(browser)
    tree = ET.parse(svg_path)
    root = tree.getroot()
    W = int(round(float(root.attrib["width"])))
    H = int(round(float(root.attrib["height"])))
    out_stem = out_stem or os.path.splitext(svg_path)[0]
    svg_url = "file:///" + os.path.abspath(svg_path).replace("\\", "/")
    res = {}
    if make_png:
        png = out_stem + ".png"
        subprocess.run([browser, "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                        f"--force-device-scale-factor={scale}", f"--window-size={W},{H}",
                        f"--screenshot={png}", svg_url], capture_output=True, timeout=120)
        got = Image.open(png).size
        assert got == (W * scale, H * scale), f"PNG size mismatch: got {got}, expected {(W*scale, H*scale)}"
        res["png"] = png
    if make_pdf:
        pdf = out_stem + ".pdf"
        d = os.path.dirname(os.path.abspath(svg_path))
        htm = os.path.join(d, "_wrap_export_tmp.html")
        open(htm, "w", encoding="utf-8").write(
            f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
            f'@page{{size:{W}px {H}px;margin:0}}body{{margin:0;padding:0}}'
            f'img{{display:block;width:{W}px;height:{H}px}}</style></head>'
            f'<body><img src="{svg_url}"/></body></html>')
        try:
            subprocess.run([browser, "--headless", "--disable-gpu", "--no-sandbox",
                            "--no-pdf-header-footer", f"--print-to-pdf={pdf}",
                            "file:///" + htm.replace("\\", "/")], capture_output=True, timeout=120)
        finally:
            if os.path.exists(htm):
                os.remove(htm)
        assert os.path.exists(pdf) and os.path.getsize(pdf) > 1000, "PDF export failed or empty"
        res["pdf"] = pdf
    res["svg"] = svg_path
    return res


def verify_vector_integrity(svg_path, allow_images=0, min_texts=1, forbid_literals=()):
    """Prove the SVG contains real vector objects and is NOT an <image>-wrapper fake SVG.

    - Counts <text>, geometric shapes, and <image>.
    - Asserts image count == allow_images (0 = 100% pure vector; N = mixed vector, must disclose to user).
    - Forbid-literal check strips XML tags FIRST so attribute values like 'font-style="italic"'
      never false-trigger on substrings like 'talic'.
    """
    txt = open(svg_path, encoding="utf-8").read()
    root = ET.fromstring(txt)
    ns = "{http://www.w3.org/2000/svg}"
    counts = {"text": 0, "shape": 0, "image": 0}
    pure_text_chars = []
    for el in root.iter():
        tag = el.tag.replace(ns, "")
        if tag == "text":
            counts["text"] += 1
        elif tag in ("rect", "line", "polygon", "polyline", "path", "circle", "ellipse"):
            counts["shape"] += 1
        elif tag == "image":
            counts["image"] += 1
        if el.text and tag in ("text", "tspan"):
            pure_text_chars.append(el.text)
    joined_text = " ".join(pure_text_chars)
    problems = []
    if counts["image"] != allow_images:
        problems.append(f"expected {allow_images} embedded <image>, found {counts['image']}")
    if counts["text"] < min_texts:
        problems.append(f"expected >= {min_texts} native <text> elements, found {counts['text']}")
    if allow_images == 1 and counts["shape"] < 3:
        problems.append("suspicious: single image with almost no vector shapes (possible fake wrapper)")
    for w in forbid_literals:
        if w in joined_text:
            problems.append(f"forbidden literal in text content: {w!r}")
    if problems:
        raise AssertionError("Vector integrity check FAILED: " + "; ".join(problems))
    return {**counts, "is_pure_vector": counts["image"] == 0,
            "kind": "pure_vector" if counts["image"] == 0 else "mixed_vector"}
