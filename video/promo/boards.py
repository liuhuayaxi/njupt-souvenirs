"""Outlines of the four boards for the film: the shared front (copper, mask, silk) and each back.
boards.npz holds the same polygons as the EDA projects in ../../pcb, in 0.01 um, origin at the lower left corner of the board."""

import numpy as np
from paths import BOARDS

_z = None


def layers(design, layer):
    """[(dark, [region, ...]), ...] in drawing order; a region is a list of closed contours [(x, y), ...]. Clear groups erase what lies below"""
    global _z
    _z = _z or dict(np.load(BOARDS))
    k = f"{design}/{layer}/"
    dark, groups, regions, contours, xy = (_z[k + n] for n in ("dark", "groups", "regions", "contours", "xy"))
    pts = [[(int(x), int(y)) for x, y in q] for q in np.split(xy, np.cumsum(contours)[:-1])]
    i = j = 0
    out = []
    for d, n in zip(dark, groups):
        g = []
        for _ in range(n):
            g.append(pts[j : j + regions[i]])
            j += regions[i]
            i += 1
        out.append((bool(d), g))
    return out
