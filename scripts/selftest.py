"""Self-test for svg_rebuild_lib.py. Run after every evolution/edit of the library."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
from svg_rebuild_lib import (SvgCanvas, extract_feather, render_svg, verify_vector_integrity)


def main():
    tmp = tempfile.mkdtemp(prefix="svr_test_")
    # 1. Feather extraction leaves interior pixels identical and alpha 255 in center
    src = Image.new("RGB", (200, 200), (232, 246, 255))
    for y in range(60, 140):
        for x in range(60, 140):
            src.putpixel((x, y), (155, 61, 122))
    fp = os.path.join(tmp, "art.png")
    p, w, h = extract_feather(src, (40, 40, 160, 160), fp, feather=10)
    im = Image.open(p)
    assert im.getpixel((60, 60)) == (155, 61, 122, 255), "artwork interior pixels/alpha changed"
    assert im.getpixel((0, 0))[3] == 0, "corner alpha should feather to 0"

    # 2. Canvas with pure vector + mixed artwork
    c = SvgCanvas(800, 400)
    c.rect(20, 20, 300, 360, 20, "#E8F6FF")
    c.add_image_png(p, 50, 60, h=240)
    c.vector_sun(380, 80, 16)
    c.rich(450, 150, [("GENE_X", True, 28, "#6C3483"), (" active", False, 28, "#6C3483")], tag="t1")
    c.rect(400, 200, 260, 80, 16, "#F8F2FC", "#7D3C98", 3)
    c.rich(530, 240, [("COMPLEX [inferred]", False, 24, "#6C3483")], tag="t2")
    c.arrow_h(330, 395, 240, "#7D3C98")
    svg_pure_art = os.path.join(tmp, "mixed.svg")
    c.save(svg_pure_art)
    st = verify_vector_integrity(svg_pure_art, allow_images=1, min_texts=2,
                                 forbid_literals=("talic", "*GENE_X*"))
    assert st["kind"] == "mixed_vector" and st["image"] == 1 and st["text"] == 2

    # 3. Pure vector canvas (0 images)
    c2 = SvgCanvas(400, 200)
    c2.rich(200, 100, [("Pure vector", False, 24, "#111111")], tag="pv")
    svg_pure = os.path.join(tmp, "pure.svg")
    c2.save(svg_pure)
    st2 = verify_vector_integrity(svg_pure, allow_images=0, min_texts=1)
    assert st2["is_pure_vector"]

    # 4. Overlap detector MUST catch colliding text
    c3 = SvgCanvas(400, 200)
    c3.rich(200, 100, [("Line A overlap test", False, 24, "#111")], tag="a")
    c3.rich(205, 104, [("Line B collision", False, 24, "#111")], tag="b")
    caught = False
    try:
        c3.save(os.path.join(tmp, "bad.svg"))
    except RuntimeError:
        caught = True
    assert caught, "collision audit failed to reject overlapping text"

    # 5. Real headless render to PNG (2x exact size) + PDF
    outs = render_svg(svg_pure_art, os.path.join(tmp, "out"), scale=2)
    assert Image.open(outs["png"]).size == (1600, 800)
    assert os.path.getsize(outs["pdf"]) > 1000
    print("ALL SELFTESTS PASSED:", tmp)


if __name__ == "__main__":
    main()
