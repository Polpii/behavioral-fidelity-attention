"""DeepGaze IIE saliency maps: the strongest public free-viewing saliency model (Linardos, Kuemmerer, Press & Bethge, 2021),
the same kind of 'where will people look' prediction that commercial attention tools sell.

Runs in its own environment (it needs torch + the deepgaze_pytorch package):
    python -m venv --system-site-packages .venv-deepgaze
    .venv-deepgaze/Scripts/python -m pip install git+https://github.com/matthias-k/DeepGaze.git einops
    .venv-deepgaze/Scripts/python -I pipeline/deepgaze_maps.py

Input images are halved to fit a 6 GB GPU (maps are compared on a coarse grid anyway), and the standard MIT1003
centre bias is used, as in the official usage example.
Writes data/processed/deepgaze/<img>.npy: log-density at half display resolution (float16).
"""
import sys, pathlib, types
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.modules.setdefault("clip", types.ModuleType("clip"))   # the package imports CLIP for another model we do not use
import json, urllib.request
import cv2, numpy as np, torch
from scipy.ndimage import zoom
from scipy.special import logsumexp
import deepgaze_pytorch
from config import PROCESSED

CB_URL = "https://github.com/matthias-k/DeepGaze/releases/download/v1.0.0/centerbias_mit1003.npy"


def main():
    out = PROCESSED / "deepgaze"; out.mkdir(exist_ok=True)
    cb_path = out / "centerbias_mit1003.npy"
    if not cb_path.exists():
        urllib.request.urlretrieve(CB_URL, cb_path)
    cb0 = np.load(cb_path)
    imgs = {t["img"] for t in json.loads((PROCESSED / "tasks.json").read_text()) if t["split"] == "eval"}
    imgs |= {t["img"] for t in json.loads((PROCESSED / "tasks_redesign.json").read_text())}
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = deepgaze_pytorch.DeepGazeIIE(pretrained=True).to(dev).eval()
    for i, name in enumerate(sorted(imgs)):
        dst = out / f"{name}.npy"
        if dst.exists():
            continue
        bgr = cv2.imread(str(PROCESSED / "img" / f"{name}.png"))
        rgb = cv2.cvtColor(cv2.resize(bgr, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        cb = zoom(cb0, (h / cb0.shape[0], w / cb0.shape[1]), order=0, mode="nearest")
        cb -= logsumexp(cb)
        with torch.no_grad():
            x = torch.tensor(rgb.transpose(2, 0, 1)[None].astype(np.float32)).to(dev)
            c = torch.tensor(cb[None].astype(np.float32)).to(dev)
            ld = model(x, c)[0, 0].cpu().numpy()
        np.save(dst, ld.astype(np.float16))
        print(i + 1, len(imgs), name, ld.shape, flush=True)


if __name__ == "__main__":
    main()
