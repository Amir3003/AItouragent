"""Trace the reference Altolite AI emblem (tools/reference/altolite-reference.png) into a clean SVG path.

    pip install opencv-python-headless numpy pillow
    python3 tools/vectorize_logo.py            # writes tools/mark_path.json (+ a before/after sheet in $TMPDIR)

Method: crop the emblem (left of the "Altolite AI" text) -> luminance -> distance from the sky background -> 16x bicubic
upsample (sub-pixel edge positions from the anti-aliasing) -> half-max threshold -> contours (outer + holes) -> Chaikin-style
smoothing -> Catmull-Rom to cubic Bezier. Output coordinates are normalised to a 48x48 grid with the emblem centred.
"""
import json
import pathlib
import sys

import cv2
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE / "reference" / "altolite-reference.png"
UP = 16
GRID = 48.0
FILL = 0.84          # share of the grid the longer side of the emblem occupies


def load_mask():
    img = cv2.imread(str(SRC), cv2.IMREAD_COLOR)
    emblem = img[14:76, 30:88]                                    # left of the text, below the dark top border
    lab = cv2.cvtColor(emblem, cv2.COLOR_BGR2LAB).astype(np.float32)
    bg = np.median(np.concatenate([lab[:3].reshape(-1, 3), lab[-3:].reshape(-1, 3)]), axis=0)
    dist = np.linalg.norm(lab - bg, axis=2)                       # 0 = sky, large = ink
    dist = (255 * dist / dist.max()).astype(np.uint8)
    big = cv2.resize(dist, None, fx=UP, fy=UP, interpolation=cv2.INTER_CUBIC)
    big = cv2.GaussianBlur(big, (0, 0), UP * 0.34)
    big = cv2.normalize(big, None, 0, 255, cv2.NORM_MINMAX)
    thr, mask = cv2.threshold(big, 118, 255, cv2.THRESH_BINARY)       # ~half-max: the true edge of an anti-aliased stroke
    return mask, thr


def smooth(points, rounds=3):
    p = points.astype(np.float64)
    for _ in range(rounds):
        q = np.empty((len(p) * 2, 2))
        nxt = np.roll(p, -1, axis=0)
        q[0::2] = 0.75 * p + 0.25 * nxt
        q[1::2] = 0.25 * p + 0.75 * nxt
        p = q
    return p


def to_bezier(points, closed=True, tol=1.6):
    """Simplify then fit a Catmull-Rom spline as cubic Beziers."""
    contour = points.reshape(-1, 1, 2).astype(np.float32)
    pts = cv2.approxPolyDP(contour, tol, True).reshape(-1, 2).astype(np.float64)
    n = len(pts)
    segs = []
    for i in range(n):
        p0, p1, p2, p3 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        c1 = p1 + (p2 - p0) / 6.0
        c2 = p2 - (p3 - p1) / 6.0
        segs.append((c1, c2, p2))
    return pts[0], segs


def main():
    mask, thr = load_mask()
    contours, hier = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    keep = [i for i, c in enumerate(contours) if cv2.contourArea(c) > (UP * UP) * 1.2]     # drop specks < ~1 source pixel
    allpts = np.concatenate([contours[i].reshape(-1, 2) for i in keep])
    x0, y0 = allpts.min(axis=0); x1, y1 = allpts.max(axis=0)
    w, h = x1 - x0, y1 - y0
    scale = GRID * FILL / max(w, h)
    ox = (GRID - w * scale) / 2 - x0 * scale
    oy = (GRID - h * scale) / 2 - y0 * scale
    d = []
    for i in keep:
        pts = smooth(contours[i].reshape(-1, 2), rounds=3)
        start, segs = to_bezier(pts)
        f = lambda p: f"{p[0] * scale + ox:.2f} {p[1] * scale + oy:.2f}"
        d.append(f"M{f(start)}" + "".join(f"C{f(a)} {f(b)} {f(c)}" for a, b, c in segs) + "Z")
    out = {"d": "".join(d), "viewBox": "0 0 48 48", "contours": len(keep), "threshold": float(thr),
           "bbox_source_px": [float(w) / UP, float(h) / UP],
           "overlay": {"scale": scale, "ox": ox, "oy": oy, "up": UP, "crop": [30, 14, 88, 76]}}
    (HERE / "mark_path.json").write_text(json.dumps(out), encoding="utf-8")
    cv2.imwrite(str(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp") / "mask.png"), mask)
    print(f"contours={len(keep)} path_len={len(out['d'])} threshold={thr:.0f} bbox_px={out['bbox_source_px']}")


if __name__ == "__main__":
    main()
