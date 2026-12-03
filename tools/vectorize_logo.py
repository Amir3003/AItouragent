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
    """Arc-length resample + periodic Gaussian smoothing: removes the pixel staircase, keeps the tips (sigma is small)."""
    p = points.astype(np.float64)
    seg = np.hypot(*(np.roll(p, -1, axis=0) - p).T)
    s_cum = np.concatenate([[0], np.cumsum(seg)])
    total = s_cum[-1]
    n = max(24, int(total / (UP * 0.55)))                       # a control point every ~0.55 source pixels
    t = np.linspace(0, total, n, endpoint=False)
    closed = np.vstack([p, p[:1]])
    res = np.stack([np.interp(t, s_cum, closed[:, 0]), np.interp(t, s_cum, closed[:, 1])], axis=1)
    k = SIGMA_PX * n / total                                     # sigma in samples
    half = int(np.ceil(3 * k))
    w = np.exp(-0.5 * (np.arange(-half, half + 1) / k) ** 2); w /= w.sum()
    out = np.empty_like(res)
    for c in range(2):
        padded = np.concatenate([res[-half:, c], res[:, c], res[:half, c]])
        out[:, c] = np.convolve(padded, w, mode="valid")
    return out


def to_bezier(points, closed=True, tol=0.0):
    """Catmull-Rom spline through the (already smooth, evenly spaced) points, as cubic Beziers."""
    pts = points
    n = len(pts)
    segs = []
    for i in range(n):
        p0, p1, p2, p3 = pts[(i - 1) % n], pts[i], pts[(i + 1) % n], pts[(i + 2) % n]
        segs.append((p1 + (p2 - p0) / 6.0, p2 - (p3 - p1) / 6.0, p2))
    return pts[0], segs


# Cut between the wing and the body of the "A" (in the first-pass 48-grid coordinates of the full trace): it runs down the
# outer edge of the A's left leg. The wing side is dilated into the body so the two shapes overlap (same colour, no seam).
CUT = [(27.2, 12.0), (27.0, 16.2), (22.4, 27.8), (20.6, 32.0), (17.4, 35.4), (0.0, 36.5)]
WING_SCALE = 1.0           # original wing size (the reference silhouette is kept as is)
SIGMA_PX = 6.0             # smoothing length along the contour, in upsampled px (~0.4 source px)
WING_ANCHOR = (24.0, 24.5)  # ...towards a point on the A's left leg, so it also sits closer to the letter
OVERLAP = 1.6
AVATAR_PADDING = 0.19      # free space between the mark and the edge of a circular avatar mask


def contours_of(mask):
    cs, _ = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    return [smooth(c.reshape(-1, 2), rounds=3) for c in cs if cv2.contourArea(c) > (UP * UP) * 1.2]


def path_d(contours):
    d = []
    for pts in contours:
        start, segs = to_bezier(pts)
        f = lambda q: f"{q[0]:.2f} {q[1]:.2f}"
        d.append(f"M{f(start)}" + "".join(f"C{f(a)} {f(b)} {f(c)}" for a, b, c in segs) + "Z")
    return "".join(d)


def main():
    mask, thr = load_mask()
    full = contours_of(mask)
    allpts = np.concatenate(full)
    x0, y0 = allpts.min(axis=0); x1, y1 = allpts.max(axis=0)
    scale = GRID * FILL / max(x1 - x0, y1 - y0)
    ox = (GRID - (x1 - x0) * scale) / 2 - x0 * scale
    oy = (GRID - (y1 - y0) * scale) / 2 - y0 * scale
    to_grid = lambda pts: pts * scale + np.array([ox, oy])
    to_mask = lambda g: [((gx - ox) / scale, (gy - oy) / scale) for gx, gy in g]

    # split the raster along CUT
    h, w = mask.shape
    def region(shift):
        poly = [(gx + shift, gy) for gx, gy in CUT] + [(-2.0, 60.0), (-2.0, -10.0)]
        m = np.zeros_like(mask)
        cv2.fillPoly(m, [np.array(to_mask(poly), dtype=np.int32)], 255)
        return m
    wing_mask = cv2.bitwise_and(mask, region(OVERLAP))
    body_mask = cv2.bitwise_and(mask, cv2.bitwise_not(region(0.0)))
    wing = [to_grid(c) for c in contours_of(wing_mask)]
    body = [to_grid(c) for c in contours_of(body_mask)]

    # shrink the wing towards the anchor on the A's left leg
    anc = np.array(WING_ANCHOR)
    wing = [anc + WING_SCALE * (c - anc) for c in wing]

    # re-centre the whole emblem on the 48 grid (tile / favicon / header)
    pts = np.concatenate(wing + body)
    mn, mx = pts.min(axis=0), pts.max(axis=0)
    k = GRID * FILL / max(mx - mn)
    shift = np.array([GRID / 2, GRID / 2]) - (mn + mx) / 2 * k
    wing = [c * k + shift for c in wing]
    body = [c * k + shift for c in body]

    # circular avatars: the centre of the letter "A" (body, wing excluded) is the horizontal centre of the canvas
    bpts = np.concatenate(body)
    bmn, bmx = bpts.min(axis=0), bpts.max(axis=0)
    cx = float((bmn[0] + bmx[0]) / 2)
    allp = np.concatenate(wing + body)
    cy = float((allp[:, 1].min() + allp[:, 1].max()) / 2)
    reach = float(np.max(np.hypot(allp[:, 0] - cx, allp[:, 1] - cy)))
    half = reach / (1.0 - AVATAR_PADDING)                       # mark stays inside 81% of the circle radius
    out = {"wing": path_d(wing), "body": path_d(body), "viewBox": "0 0 48 48",
           "avatar": {"cx": round(cx, 3), "cy": round(cy, 3), "half": round(half, 3), "reach": round(reach, 3)},
           "body_bbox": [round(float(v), 2) for v in (*bmn, *bmx)],
           "wing_bbox": [round(float(v), 2) for v in (*np.concatenate(wing).min(axis=0), *np.concatenate(wing).max(axis=0))],
           "wing_scale": WING_SCALE, "threshold": float(thr)}
    (HERE / "mark_path.json").write_text(json.dumps(out), encoding="utf-8")
    cv2.imwrite(str(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp") / "mask.png"), mask)
    print({k_: v for k_, v in out.items() if k_ not in ("wing", "body")}, len(out["wing"]), len(out["body"]))


if __name__ == "__main__":
    main()
