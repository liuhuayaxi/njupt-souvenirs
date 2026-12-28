"""Layered SVG artwork -> EasyEDA Pro (嘉立创EDA专业版) projects for a two-layer 0.11 mm flex board.

    uv run --with shapely python epro.py            rebuild the four .epro2 files from the .svg files
    uv run --with shapely python epro.py --check    read the projects back and compare every layer with the artwork

The .svg files are drawn in mm, y down, seen from the front. Each group is one manufacturing layer:
reverse-copper (far side, not mirrored), copper, opening (window in the coverlay), silk. `gold` is only the visible
result, copper inside an opening, so it is not exported."""

import hashlib, json, re, sys, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import shapely as sh

HERE = Path(__file__).resolve().parent
SHELL = HERE.parent / "pcb" / "zhanyou-totem.epro2"  # layer table, rules and preferences come from an existing project
MIL = 1 / 0.0254
W, H, R, HOLE = 30, 95, 3, (15, 5, 3)
BOARDS = {
    "zhanyou-wings": "战邮之翼",
    "ginkgo-circuit": "银杏电路",
    "library-window": "透光书窗",
    "xinda-tianxia": "信达天下",
}
LAYERS = (("copper", 1, "正面铜"), ("reverse-copper", 2, "背面铜"), ("opening", 5, "沉金开窗"), ("silk", 3, "白色字符"))
STACK = {3: 0, 7: 0, 5: 1.063, 1: 0.472, 361: 0.984, 2: 0.472, 6: 1.063, 8: 0, 4: 0}  # mil: coverlay, copper, polyimide


def records(path):
    """[[(head, body), ...], ...], one list per document in the project"""
    with zipfile.ZipFile(path) as z:
        text = z.read(next(n for n in z.namelist() if n.endswith(".epru"))).decode("utf-8")
    docs = []
    for line in filter(None, text.replace("\r", "").split("\n")):
        head, _, body = line.partition("||")
        head, body = json.loads(head), body.removesuffix("|")
        if head["type"] == "DOCHEAD":
            docs.append([])
        docs[-1].append((head, json.loads(body) if body else None))
    return docs


def solid(rings):
    """even-odd contours -> polygons with holes"""
    g = sh.Polygon()
    for r in sorted((sh.make_valid(sh.Polygon(r)) for r in rings), key=lambda p: -p.area):
        g = g.symmetric_difference(r)
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 1e-5]


def artwork(name):
    root = ET.parse(HERE / f"{name}.svg").getroot()
    out = {}
    for e in root.iter():
        if e.get("id") in {k for k, _, _ in LAYERS}:
            rings = [
                [tuple(map(float, p.split(","))) for p in s.split()] for s in re.findall(r"M([^MZ]+)Z", e.get("d"))
            ]
            out[e.get("id")] = solid([r for r in rings if len(r) > 2])
    return out


def contour(ring, clockwise):
    pts = [(round(x * MIL, 4), round(-y * MIL, 4)) for x, y in ring.coords]
    if sh.LinearRing(pts).is_ccw == clockwise:
        pts.reverse()
    x, y = pts[0]
    return [x, y, "L", *(v for p in pts[1:] for v in p)]


def project(name, title):
    shell = {d[0][1]["docType"]: d for d in records(SHELL) if d[0][1]["docType"] in ("BOARD", "PCB", "CONFIG")}
    uid = lambda s, n=32: hashlib.md5(f"njupt-souvenirs/{name}/{s}".encode()).hexdigest()[:n]
    board, pcb, full = uid("board", 16), uid("pcb"), f"南邮琥珀书签 · {title}"
    lines, ticket = [], 0

    def put(head, body):
        nonlocal ticket
        ticket += 1
        dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
        lines.append(dump({"type": head["type"], "ticket": ticket, **{k: v for k, v in head.items() if k == "id"}}) + "||" + dump(body) + "|")

    def start(kind, uuid):
        nonlocal ticket
        ticket = 0
        put({"type": "DOCHEAD"}, {**shell[kind][0][1], "uuid": uuid})

    start("BOARD", board)
    put({"type": "META", "id": "META"}, {"title": "Board1", "zIndex": 1})
    start("PCB", pcb)
    for h, b in shell["PCB"][1:]:
        t = h["type"]
        if t == "META":
            b = {**b, "title": full, "board": board}
        elif t == "LAYER_PHYS":
            k = json.loads(h["id"])[1]
            b = {**b, "thickness": STACK[k], "material": "PI" if k == 361 else b["material"], "permittivity": 3.3 if k == 361 else b["permittivity"]}
        elif t == "RULE" and "copperThickness" in h["id"]:  # flex: 3 mil lines and gaps
            b = json.loads(re.sub(r"\b(4\.0157|5\.9843)\b", "3", json.dumps(b)))
            for c in b["ruleContext"].get("track", {}).get("content", []):
                c["stroMin"] = 3
        elif t in ("NET", "RULE_SELECTOR"):
            if "GND" in h["id"]:
                continue
        elif t not in ("CANVAS", "LAYER", "ACTIVE_LAYER", "PRIMITIVE", "RULE_TEMPLATE", "RULE", "SILK_OPTS", "PREFERENCE", "PANELIZE"):
            continue
        put(h, b)
    for i, (_, _, label) in enumerate(LAYERS, 1):
        put({"type": "GROUP", "id": str(i)}, {"groupName": label})
    e = 0

    def element(kind, body, first=False):
        nonlocal e
        if first:
            element.n += 1
            put({"type": "ELE_PLACEHOLDER", "id": f"placeholder{element.n}"}, {"dataType": kind, "max": e})
        e += 1
        put({"type": kind, "id": f"e{e}"}, {"partitionId": "", **body, "locked": False, "zIndex": e})

    element.n = 0
    element("POLY", dict(groupId=0, netName="", layerId=11, width=10, path=["R", 0, 0, round(W * MIL, 4), round(H * MIL, 4), 0, round(R * MIL, 4)], polyType="BOARD_OUTLINE"), True)
    d = round(HOLE[2] * MIL, 4)
    element("PAD", dict(groupId=0, netName="", layerId=12, num="1", centerX=round(HOLE[0] * MIL, 4), centerY=round(-HOLE[1] * MIL, 4), padAngle=0,
        hole=dict(holeType="ROUND", width=d, height=d), defaultPad=dict(padType="ELLIPSE", width=d, height=d), specialPad=[], padOffsetX=0, padOffsetY=0, relativeAngle=0,
        plated=False, padType="NORMAL", topSolderExpansion=None, bottomSolderExpansion=None, topPasteExpansion=None, bottomPasteExpansion=None,
        connectMode=None, spokeSpace=None, spokeWidth=None, spokeAngle=None, padLen=0, unusedInnerLayers=[]), True)
    art = artwork(name)
    first = True
    for i, (key, layer, _) in enumerate(LAYERS, 1):
        for p in sorted(art[key], key=lambda p: -p.area):
            path = [contour(p.exterior, True), *(contour(q, False) for q in p.interiors)]
            element("FILL", dict(groupId=str(i), netName="", layerId=layer, width=0, fillStyle="SOLID", path=path, isBridgingCopper=False, networkList=[], refs=[]), first)
            first = False
    start("CONFIG", "CONFIG")
    put({"type": "META", "id": "META"}, {"defaultSheet": ""})
    info = {"title": full, "cbb_project": False, "editorVersion": shell["PCB"][0][1]["editVersion"], "introduction": "", "description": "双面柔性板 0.11 mm，黄色覆盖膜，沉金，30 × 95 mm", "custom_tags": "[]"}
    with zipfile.ZipFile(HERE / f"{name}.epro2", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for n, s in (("IMAGE/", ""), ("project2.json", json.dumps(info, ensure_ascii=False, indent=2)), (f"{name}.epru", "\n".join(lines))):
            z.writestr(zipfile.ZipInfo(n, (2026, 12, 28, 0, 0, 0)), s, zipfile.ZIP_DEFLATED if s else zipfile.ZIP_STORED)
    print(f"{name}: {e} objects, {(HERE / f'{name}.epro2').stat().st_size // 1024} KB")


def check(name):
    pcb = next(d for d in records(HERE / f"{name}.epro2") if d[0][1]["docType"] == "PCB")
    ids = [h["id"] for h, _ in pcb[1:]]
    assert len(ids) == len(set(ids)) and [h["ticket"] for h, _ in pcb] == list(range(1, len(pcb) + 1))
    art, area = artwork(name), {}
    for key, layer, _ in LAYERS:
        got = []
        for h, b in pcb:
            if h["type"] == "FILL" and b["layerId"] == layer:
                rings = []
                for q in b["path"]:
                    v = [n for n in q if n != "L"]
                    assert v[:2] == v[-2:], "open contour"
                    rings.append([(x / MIL, -y / MIL) for x, y in zip(v[::2], v[1::2])])
                got.append(sh.make_valid(sh.Polygon(rings[0], rings[1:])))
        a, b = sh.union_all(got), sh.union_all(art[key])
        miss = a.symmetric_difference(b).area
        assert miss < 0.02 and len(got) == len(art[key]), (name, key, miss)
        area[key] = a
    gold = area["copper"].intersection(area["opening"]).area
    net = W * H - (4 - sh.Point(0, 0).buffer(1, 256).area) * R**2 - sh.Point(0, 0).buffer(HOLE[2] / 2, 256).area
    body = sh.box(R, R, W - R, H - R).buffer(R, 64).difference(sh.Point(*HOLE[:2]).buffer(HOLE[2] / 2, 64))
    edge = min(body.boundary.distance(area[k]) for k in ("copper", "reverse-copper"))
    gap = area["silk"].distance(area["opening"])
    thick = sum(b["thickness"] for h, b in pcb if h["type"] == "LAYER_PHYS") * 0.0254
    assert gold / net < 0.20 and edge >= 0.30 and gap >= 0.15 and 0.09 < thick < 0.12
    print(f"{name}: matches the artwork; gold {gold / net:.2%}, copper to edge {edge:.2f} mm, legend to opening {gap:.2f} mm, stack {thick:.3f} mm")


if __name__ == "__main__":
    for n, t in BOARDS.items():
        check(n) if "--check" in sys.argv else project(n, t)
