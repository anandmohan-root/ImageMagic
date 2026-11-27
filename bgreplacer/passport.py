"""Passport and ID photos: find the head, size and place it to the rules of a
photo size, on a plain white background, at 300 dots per inch."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from .pipeline import models_dir

DPI = 300


@dataclass(frozen=True)
class Spec:
    label: str
    w_mm: float
    h_mm: float
    head_mm: float        # chin to top of the head (hair included)
    top_mm: float         # space above the head
    head_range: tuple     # (min, max) head height the rules allow, mm


# head 25-35 mm for both (Passport Seva guidance; travel.state.gov for 2 x 2 inch)
SPECS = {
    "india": Spec("India 35×45 mm", 35, 45, 31, 4, (25, 35)),
    "2x2": Spec("2×2 inch (India abroad, US)", 50.8, 50.8, 30, 6, (25, 35)),
}


def px(mm: float, scale: float = 1.0) -> int:
    return max(1, round(mm / 25.4 * DPI * scale))


@dataclass(frozen=True)
class Head:
    cx: float             # centre of the face, x (photo pixels)
    crown: float          # top of the head, y
    chin: float           # bottom of the chin, y
    found: bool           # False: guessed from the cut-out, no face was found


class FaceFinder:
    """YuNet face detection (OpenCV Zoo, local ONNX model, fixed 640 x 640 input)."""
    SIZE = 640

    def __init__(self, model_path: Path):
        self.path = Path(model_path)
        self.det = cv2.FaceDetectorYN.create(str(self.path), "", (self.SIZE, self.SIZE), 0.6)

    @staticmethod
    def find(directory: Path | None = None) -> Path | None:
        found = sorted((directory or models_dir()).glob("face_detection_yunet*.onnx"))
        return found[0] if found else None

    def faces(self, img: np.ndarray) -> list[tuple[float, float, float, float]]:
        """Face boxes (x, y, w, h) in img pixels, biggest first."""
        h, w = img.shape[:2]
        side = max(h, w)                      # pad to a square so faces keep their shape
        sq = np.zeros((side, side, 3), np.uint8)
        sq[:h, :w] = img
        x = cv2.cvtColor(cv2.resize(sq, (self.SIZE, self.SIZE), interpolation=cv2.INTER_AREA),
                         cv2.COLOR_RGB2BGR)
        _, found = self.det.detect(x)
        if found is None:
            return []
        k = side / self.SIZE
        boxes = [tuple(float(v) * k for v in f[:4]) for f in found]
        return sorted(boxes, key=lambda b: -b[2] * b[3])


def find_head(alpha: np.ndarray, faces: list) -> Head:
    """Where the head is: the biggest face box gives the chin and the centre,
    the cut-out gives the top of the head (with hair). Without a face, a guess
    from the cut-out: the head is the top part of a head-and-shoulders photo."""
    ys, xs = np.nonzero(alpha > 0.5)
    if not len(xs):
        h, w = alpha.shape
        return Head(w / 2, h * 0.2, h * 0.6, False)
    if faces:
        x, y, w, h = faces[0]
        cols = alpha[:, max(0, int(x)):int(x + w) + 1] > 0.5
        rows = np.nonzero(cols.any(axis=1))[0]
        crown = float(rows[0]) if len(rows) else y - 0.4 * h
        crown = min(crown, y)                 # the box starts at the brow, the head above it
        return Head(x + w / 2, crown, y + h * 1.02, True)
    top, bottom = float(ys.min()), float(ys.max())
    near_top = xs[ys < top + 0.1 * (bottom - top) + 1]
    return Head(float(near_top.mean()), top, top + 0.42 * (bottom - top), False)


def render(fg: Image.Image, alpha: np.ndarray, head: Head, spec: Spec, zoom: float = 1.0,
           shift: tuple = (0.0, 0.0), scale: float = 1.0) -> Image.Image:
    """The passport photo: white background, the head sized to spec.head_mm
    (times zoom) with spec.top_mm above it, centred, then moved by shift
    (fractions of the photo). scale < 1 makes a smaller preview of the same picture."""
    W, H = px(spec.w_mm, scale), px(spec.h_mm, scale)
    s = px(spec.head_mm, scale) / max(1.0, head.chin - head.crown) * zoom
    small = cv2.resize(np.asarray(fg), None, fx=s, fy=s,
                       interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    a = cv2.resize(alpha, (small.shape[1], small.shape[0]), interpolation=cv2.INTER_LINEAR)
    ox = round(W / 2 + shift[0] * W - head.cx * s)
    oy = round(px(spec.top_mm, scale) + shift[1] * H - head.crown * s)
    out = np.full((H, W, 3), 255.0, np.float32)
    # the part of the scaled person that falls inside the photo
    x0, y0 = max(0, ox), max(0, oy)
    x1, y1 = min(W, ox + small.shape[1]), min(H, oy + small.shape[0])
    if x0 < x1 and y0 < y1:
        src = small[y0 - oy:y1 - oy, x0 - ox:x1 - ox].astype(np.float32)
        k = a[y0 - oy:y1 - oy, x0 - ox:x1 - ox, None]
        out[y0:y1, x0:x1] = src * k + out[y0:y1, x0:x1] * (1.0 - k)
    return Image.fromarray((out + 0.5).astype(np.uint8))


def guides(spec: Spec, shape: tuple[int, int]) -> list[int]:
    """Rows (in a picture of this height, width) for the top of the head and
    the lowest and highest allowed chin, for drawing on the preview only."""
    h = shape[0]
    k = h / px(spec.h_mm)
    top = px(spec.top_mm) * k
    return [round(top), round(top + px(spec.head_range[0]) * k),
            round(top + px(spec.head_range[1]) * k)]
