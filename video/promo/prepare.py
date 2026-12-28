"""build everything the shots need into $PROMO_BUILD: python prepare.py
needs numpy scipy opencv-python-headless skia-python pyclipper mapbox_earcut pypdfium2 pillow, plus ffmpeg (or $FFMPEG)
"""

import os, sys, subprocess
from paths import VIDEO, ROOT, BUILD_DIR

H = VIDEO / "promo"
R = ROOT
B = BUILD_DIR
os.makedirs(B, exist_ok=True)
j = os.path.join


def run(*jobs):  # they do not depend on each other
    P = [(a[0], subprocess.Popen([sys.executable, *a])) for a in jobs]
    bad = [os.path.basename(n) for n, p in P if p.wait()]
    if bad:
        raise SystemExit("出错：" + " ".join(bad))


import shutil

for f in ("heavy.otf", "medium.otf"):
    shutil.copyfile(VIDEO / "fonts" / f, B / f)
os.makedirs(j(B, "crystal"), exist_ok=True)
run(
    (j(H, "mesh.py"), j(B, "mesh.npz")),
    (j(R, "coin", "design.py"), "--maps", j(B, "coin")),
    (j(R, "crystal", "points.py"), "--out", j(B, "crystal")),
    (j(H, "stickers.py"), j(R, "stickers", "college-b5-print.pdf"), j(B, "stickers")),
    (j(H, "bookmarks.py"), j(B, "bookmarks")),
)
if "--local-only" in sys.argv:
    print("本地模型和贴图已准备好。")
    sys.exit(0)
print(">> footage.py", flush=True)
from footage import CLIPS

full = lambda k: os.path.isdir(j(B, "foot", k)) and len(os.listdir(j(B, "foot", k))) == CLIPS[k][2]
for _ in range(3):
    if all(full(k) for k in CLIPS):
        break
    subprocess.run([sys.executable, j(H, "footage.py"), j(B, "foot")])
m = [k for k in CLIPS if not full(k)]
if m:
    raise SystemExit("航拍片段没下载全：%s。渲染不受影响，合成之前再运行一次 prepare。" % " ".join(m))
print("READY", flush=True)
