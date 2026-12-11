"""Gaze-contingent rendering: what agents B and C actually see.

Blur grows with eccentricity (distance from the nearest sharp point, in degrees of visual angle):
fully sharp inside FOVEA_DEG, then Gaussian blur sigma = SLOPE * (ecc - FOVEA_DEG), capped.
Agent C's visual memory = previously fixated points also stay sharp.

Optional crowding (agents D, E): blur alone leaves peripheral text legible to a vision model, whereas human peripheral
vision is limited mainly by crowding (features of neighbouring items are pooled; Bouma, 1970). We approximate it by an
eccentricity-dependent spatial scramble: every pixel is displaced by a smooth random field whose amplitude grows with
eccentricity, CROWD px per degree beyond the fovea. Coarse layout and colour survive; letter identity does not.
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cv2, numpy as np
from functools import lru_cache
from config import PX_PER_DEG, FOVEA_DEG, PERIPHERY_SLOPE

SIGMAS = [0, 1.5, 3, 5, 8, 12, 18]   # blur pyramid (display px)
SLOPE = PERIPHERY_SLOPE           # px of sigma per degree beyond the fovea (overridable)
RING = (40, 40, 230)             # BGR red, marks the current fovea
CROWD = 0.0                      # crowding scramble amplitude, display px per degree beyond the fovea (0 = off)
CROWD_GRAIN = 2.5                # spatial scale (px) of the scramble field: about a letter stroke
CROWD_MAX = 30.0


@lru_cache(maxsize=4)
def _noise(H, W, seed=11):
    rng = np.random.default_rng(seed)
    f = [cv2.GaussianBlur(rng.standard_normal((H, W)).astype(np.float32), (0, 0), CROWD_GRAIN) for _ in range(2)]
    return [a / a.std() for a in f]


def _pyramid(img):
    return [img.astype(np.float32) if s == 0 else cv2.GaussianBlur(img, (0, 0), s).astype(np.float32) for s in SIGMAS]


def render(img, current, memory=(), pyramid=None, overlay=True, crowd=None):
    """img: BGR uint8 at display size. current: (x, y). memory: earlier fixations kept sharp (agent C)."""
    H, W = img.shape[:2]
    pyr = pyramid or _pyramid(img)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.full((H, W), np.inf, np.float32)
    for x, y in [current, *memory]:          # running minimum: memory-safe with long fixation histories
        np.minimum(d, np.hypot(xx - x, yy - y), out=d)
    d /= PX_PER_DEG
    sigma = np.clip(SLOPE * (d - FOVEA_DEG), 0, SIGMAS[-1])
    # piecewise-linear interpolation between pyramid levels
    idx = np.clip(np.searchsorted(SIGMAS, sigma, side="right") - 1, 0, len(SIGMAS) - 2)
    lo = np.take(SIGMAS, idx); hi = np.take(SIGMAS, idx + 1)
    t = ((sigma - lo) / (hi - lo))[..., None]
    out = np.zeros_like(pyr[0])
    for i in range(len(SIGMAS) - 1):
        m = (idx == i)[..., None]
        out = np.where(m, pyr[i] * (1 - t) + pyr[i + 1] * t, out)
    crowd = CROWD if crowd is None else crowd
    if crowd > 0:
        nx, ny = _noise(H, W)
        amp = np.clip(crowd * (d - FOVEA_DEG), 0, CROWD_MAX)
        out = cv2.remap(out, xx + nx * amp, yy + ny * amp, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    out = out.clip(0, 255).astype(np.uint8)
    if overlay:
        r = int(FOVEA_DEG * PX_PER_DEG)
        for k, (x, y) in enumerate(memory, 1):  # numbered dots for remembered fixations (agent C)
            cv2.circle(out, (int(x), int(y)), 5, (200, 120, 0), -1)
            cv2.putText(out, str(k), (int(x) + 6, int(y) - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (200, 120, 0), 1, cv2.LINE_AA)
        cv2.circle(out, (int(current[0]), int(current[1])), r, RING, 2, cv2.LINE_AA)
        cv2.drawMarker(out, (int(current[0]), int(current[1])), RING, cv2.MARKER_CROSS, 10, 1, cv2.LINE_AA)
    return out


if __name__ == "__main__":
    import sys, json
    from config import PROCESSED
    tasks = json.loads((PROCESSED / "tasks.json").read_text())
    t = tasks[0]
    im = cv2.imread(str(PROCESSED / "img" / f"{t['img']}.png"))
    out_dir = sys.argv[1]
    cx, cy = t["W"] / 2, t["H"] / 2
    cv2.imwrite(f"{out_dir}/fov_B.png", render(im, (cx, cy)))
    cv2.imwrite(f"{out_dir}/fov_C.png", render(im, (cx + 200, cy - 100), memory=[(cx, cy), (cx - 250, cy + 80)]))
    print(t["task_id"], t["W"], t["H"], "fovea radius px:", round(FOVEA_DEG * PX_PER_DEG, 1))
