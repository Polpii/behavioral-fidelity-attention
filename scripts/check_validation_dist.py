import sys, numpy as np, pandas as pd
sys.path.insert(0, "pipeline")
from config import RAW, PX_PER_DEG
f = pd.read_csv(RAW / "vsgui10k_fixations.csv")
v = f[(f.img_type == 3) & (f.absent == False)].copy()
for col in ["debias", "raw"]:
    X = v.FPOGX_debias if col == "debias" else v.FPOGX
    Y = v.FPOGY_debias if col == "debias" else v.FPOGY
    sx, sy = v.scale_x, v.scale_y
    W, H = sx * 1920, sy * 1200
    rx = (X - (1 - sx) / 2) / sx * W; ry = (Y - (1 - sy) / 2) / sy * H
    bx, by, bw, bh = v.tgt_x * W, v.tgt_y * H, v.tgt_width * W, v.tgt_height * H
    dx = np.maximum(np.maximum(bx - rx, 0), rx - (bx + bw)); dy = np.maximum(np.maximum(by - ry, 0), ry - (by + bh))
    v["d"] = np.hypot(dx, dy) / PX_PER_DEG
    m = v.groupby(["pid", "img_name", "tgt_id"]).d.agg(["median", "min"])
    print(col, "median-dist quantiles (deg):", m["median"].quantile([.25, .5, .6, .7, .8, .9]).round(2).to_dict())
    print(col, "min-dist   quantiles (deg):", m["min"].quantile([.25, .5, .6, .7, .8, .9]).round(2).to_dict())
