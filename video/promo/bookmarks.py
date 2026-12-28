"""maps for the flex bookmarks: python bookmarks.py OUTDIR
../../bookmarks/NAME.svg (30 x 95 mm, one group per layer) -> NAME.png (colour, alpha cuts the outline and the hole) and NAME_m.png (red: gold, green: copper under the film, blue: legend)
"""

import os, re, sys, xml.etree.ElementTree as ET
import cv2, numpy as np, skia
from paths import ROOT

PPM = 40  # px per mm
NAMES = ("zhanyou-wings", "ginkgo-circuit", "library-window", "xinda-tianxia")
FILM, FAR, NEAR, BARE, AU, LEGEND = (
    np.array(c, np.float32)
    for c in ((232, 136, 22), (168, 76, 14), (92, 34, 8), (244, 170, 66), (250, 200, 104), (252, 250, 242))
)


def mask(d):
    w, h = 30 * PPM, 95 * PPM
    a = np.zeros((h, w, 4), np.uint8)
    s = skia.Surface(a, colorType=skia.kRGBA_8888_ColorType)
    c = s.getCanvas()
    c.clear(skia.ColorBLACK)
    c.scale(PPM, PPM)
    p = skia.Path()
    p.setFillType(skia.PathFillType.kEvenOdd)
    for q in re.findall(r"M([^MZ]+)Z", d):
        v = [tuple(map(float, x.split(","))) for x in q.split()]
        p.moveTo(*v[0])
        for x in v[1:]:
            p.lineTo(*x)
        p.close()
    c.drawPath(p, skia.Paint(AntiAlias=True, Color=skia.ColorWHITE))
    s.flushAndSubmit()
    return a[:, :, 0].astype(np.float32)[..., None] / 255


if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for n in NAMES:
        m = {e.get("id"): mask(e.get("d")) for e in ET.parse(ROOT / "bookmarks" / f"{n}.svg").iter() if e.get("id")}
        a = np.broadcast_to(FILM, (95 * PPM, 30 * PPM, 3))
        for k, c, o in (("opening", BARE, 0.8), ("reverse-copper", FAR, 0.8), ("copper", NEAR, 1), ("gold", AU, 1), ("silk", LEGEND, 1)):
            a = a + (c - a) * m[k] * o
        gold, silk = m["gold"], m["silk"]
        cv2.imwrite(os.path.join(out, n + ".png"), np.dstack([a[..., ::-1], m["amber"] * 255]).round().astype(np.uint8))
        cv2.imwrite(os.path.join(out, n + "_m.png"), (np.dstack([silk, m["copper"] * (1 - gold), gold]) * 255).round().astype(np.uint8))
    print("bookmarks:", *NAMES)
