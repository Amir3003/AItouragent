"""Vectorise the approved Altolite AI logo (tools/reference/altolite-final.png: white mark on the brand-blue square).

    pip install opencv-python-headless numpy potracer
    python3 tools/vectorize_logo.py        # writes tools/mark_path.json

The mark is ~550 px wide in the source, so the half-max edge of the anti-aliased white shape is located to sub-pixel
precision (4x bicubic upsample, threshold at the midpoint between ink and ground). The mask is then traced with potrace (optimal polygon -> smooth cubic Beziers, no pixel staircase). Coordinates stay in source-pixel space so that the avatar framing of the approved picture is exact.
"""
import json
import pathlib

import cv2
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE / "reference" / "altolite-final.png"
CROP = (2, 3, 728, 728)       # x, y, w, h of the picture without its dark screenshot border: the square avatar frame
UP = 4


def load_mask():
    img = cv2.imread(str(SRC), cv2.IMREAD_COLOR)
    red = img[:, :, 2].astype(np.float32)                         # ground is blue (R <= ~14), the mark is white (R = 255)
    big = cv2.resize(red, None, fx=UP, fy=UP, interpolation=cv2.INTER_CUBIC)
    big = cv2.GaussianBlur(big, (0, 0), 0.6 * UP)
    ground = np.percentile(big, 20)
    thr = (255.0 + ground) / 2.0
    x, y, w, h = CROP
    keep = np.zeros_like(big, dtype=np.uint8)
    keep[y * UP:(y + h) * UP, x * UP:(x + w) * UP] = 255
    mask = ((big > thr).astype(np.uint8) * 255) & keep
    return mask, thr


def trace(mask):
    """potrace (optimal polygon -> smooth Bezier outline) on the 4x upsampled half-max mask; returns path data in source px."""
    import potrace

    bm = potrace.Bitmap(mask == 0)          # potracer fills the pixels that are False
    plist = bm.trace(turdsize=40 * UP * UP // 4, turnpolicy=potrace.POTRACE_TURNPOLICY_MINORITY, alphamax=1.25,
                     opticurve=True, opttolerance=0.45)
    f = lambda pt: f"{pt.x / UP:.2f} {pt.y / UP:.2f}"
    d, xs, ys, n_c, n_l = [], [], [], 0, 0
    for curve in plist:
        start = curve.start_point
        d.append(f"M{f(start)}")
        for seg in curve.segments:
            if seg.is_corner:
                d.append(f"L{f(seg.c)}L{f(seg.end_point)}")
                n_l += 2
                pts = [seg.c, seg.end_point]
            else:
                d.append(f"C{f(seg.c1)} {f(seg.c2)} {f(seg.end_point)}")
                n_c += 1
                pts = [seg.c1, seg.c2, seg.end_point]
            xs += [q.x / UP for q in pts]; ys += [q.y / UP for q in pts]
        d.append("Z")
    return "".join(d), (min(xs), min(ys), max(xs), max(ys)), len(plist), n_c, n_l


def main():
    mask, thr = load_mask()
    d, bbox, n_shapes, n_c, n_l = trace(mask)
    ys, xs = np.nonzero(mask)
    ink = [xs.min() / UP, ys.min() / UP, (xs.max() + 1) / UP, (ys.max() + 1) / UP]      # exact extent of the mark, source px
    out = {"d": d, "crop": list(CROP), "bbox": [round(v, 2) for v in ink], "contours": n_shapes,
           "curves": n_c, "corner_lines": n_l, "threshold": round(float(thr), 1)}
    (HERE / "mark_path.json").write_text(json.dumps(out), encoding="utf-8")
    print({k: v for k, v in out.items() if k != "d"}, "path chars:", len(d))


if __name__ == "__main__":
    main()
