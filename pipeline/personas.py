"""Personas for agent E: the search habits of the 84 real participants, measured ONLY on trials whose image is not
in the eval split (so nothing about the eval screens leaks into the agents).

Per participant:
  patience   median fixations before answering "absent" on target-absent trials
  speed      mean log fixation count on target-present trials, relative to other people on the same task
             (>0 = slower than average, <0 = faster)
  hasty      share of target-present trials answered on the wrong element

Writes data/processed/personas.json.  Run: python -I pipeline/personas.py
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import json
import numpy as np, pandas as pd
from config import PROCESSED


def build():
    h = pd.read_csv(PROCESSED / "human_trials_all.csv")
    tasks = json.loads((PROCESSED / "tasks.json").read_text())
    eval_imgs = {t["img"] for t in tasks if t["split"] == "eval"}
    h["img"] = h.img_name.map(lambda s: pathlib.Path(s).stem)   # .png, .jpg and .jpeg, as in data.py
    tr = h[~h.img.isin(eval_imgs)]
    p = tr[~tr.absent].copy()
    key = p.img + "_" + p.tgt_id
    lg = np.log(p.n_fix.clip(lower=1))
    p["rel"] = lg - lg.groupby(key).transform("mean")
    per = p.groupby("pid").agg(speed=("rel", "mean"), hasty=("outcome", lambda s: float((s == "wrong_location").mean())))
    ab = tr[tr.absent].groupby("pid").n_fix.median().rename("patience")
    per = per.join(ab).dropna()
    med_h = per.hasty.median()
    out = [{"pid": pid, "patience": int(round(r.patience)), "speed": round(float(r.speed), 3),
            "hasty": round(float(r.hasty), 3), "hasty_above_median": bool(r.hasty > med_h)}
           for pid, r in per.iterrows()]
    (PROCESSED / "personas.json").write_text(json.dumps(out, indent=1))
    print(len(out), "personas from", len(tr), "non-eval trials; patience median", per.patience.median(),
          "IQR", per.patience.quantile([.25, .75]).tolist())


if __name__ == "__main__":
    build()
