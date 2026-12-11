"""Build the human ground truth and the dev/eval task samples from VSGUI10K.

Outputs (data/processed/):
  tasks_all.csv      one row per task (image x target), human summary stats, all 1,717 tasks
  tasks.json         the selected dev/eval tasks, with cue definitions for the agents
  human.json         per-participant fixations and responses for the selected tasks
  img/<img>.png      screenshots resized to the size they had on the participant's monitor
  cue/<task>.png     target crops used for image cues

Run: python -I pipeline/data.py
"""
import json, re, sys
from pathlib import Path
import numpy as np, pandas as pd, cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import RAW, PROCESSED, SCREEN_W, SCREEN_H, PX_PER_DEG, SEED

RESP_TOL_DEG = 3.0      # validation gaze within 3 deg of the target box = correct (80th pct of answer error; same rule for agents)
GENERIC = {"search", "ok", "cancel", "home", "settings", "menu", "back", "next", "close", "save", "edit",
           "share", "more", "done", "help", "view", "file", "open", "new", "sign in", "log in", "login"}


def dist_to_box(x, y, bx, by, bw, bh):
    dx = np.maximum(np.maximum(bx - x, 0), x - (bx + bw))
    dy = np.maximum(np.maximum(by - y, 0), y - (by + bh))
    return np.hypot(dx, dy)


def main():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    f = pd.read_csv(RAW / "vsgui10k_fixations.csv")
    aim = pd.read_csv(RAW / "vsgui10k_aim_results.csv")
    targets = pd.read_csv(RAW / "vsgui10k_targets.csv")

    f["W"] = (f.scale_x * SCREEN_W).round()
    f["H"] = (f.scale_y * SCREEN_H).round()
    key = ["pid", "img_name", "tgt_id"]

    # ---------- search phase: fixations in display px ----------
    s = f[(f.img_type == 2) & (f.FPOGV == 1)].copy()
    s["x"] = s.FPOGX_scaled * s.W
    s["y"] = s.FPOGY_scaled * s.H

    # ---------- validation phase: decode the participant's answer ----------
    v = f[f.img_type == 3].groupby(key).agg(sx=("FPOGX_debias", "median"), sy=("FPOGY_debias", "median"),
                                             scx=("scale_x", "first"), scy=("scale_y", "first"))
    resp = pd.DataFrame(index=v.index)
    resp["said_absent"] = (v.sx > 0.86) & (v.sy > 0.86)          # red "absent" square, bottom-right of screen
    resp["rx"] = (v.sx - (1 - v.scx) / 2) / v.scx                  # answer location as image fraction
    resp["ry"] = (v.sy - (1 - v.scy) / 2) / v.scy

    trials = []
    for k, g in s.groupby(key, sort=False):
        r = g.iloc[0]
        box = (r.tgt_x * r.W, r.tgt_y * r.H, r.tgt_width * r.W, r.tgt_height * r.H)
        fx = g.x.to_numpy(); fy = g.y.to_numpy()
        on_tgt = dist_to_box(fx, fy, *box) <= PX_PER_DEG                      # within 1 deg of target
        rr = resp.loc[k] if k in resp.index else None
        if rr is None:
            outcome = "no_response"
        elif r.absent:
            outcome = "correct_reject" if rr.said_absent else "false_alarm"
        elif rr.said_absent:
            outcome = "miss"
        else:
            d = dist_to_box(rr.rx * r.W, rr.ry * r.H, *box)
            outcome = "hit" if d <= RESP_TOL_DEG * PX_PER_DEG else "wrong_location"
        trials.append(dict(pid=k[0], img_name=k[1], tgt_id=k[2], absent=bool(r.absent), cue=r.cue,
                           category=r.category, W=int(r.W), H=int(r.H), n_fix=len(g),
                           time=float(g.TIME.max()), outcome=outcome,
                           first_on_target=int(np.argmax(on_tgt)) + 1 if on_tgt.any() else None,
                           fix=[[round(a, 1), round(b, 1), round(float(dd), 3)] for a, b, dd in zip(fx, fy, g.FPOGD)]))
    tr = pd.DataFrame(trials)
    tr["correct"] = tr.outcome.isin(["hit", "correct_reject"])
    print("human outcomes:\n", tr.groupby("absent").outcome.value_counts(normalize=True).round(3))

    # ---------- task table ----------
    first = s.drop_duplicates(["img_name", "tgt_id"]).set_index(["img_name", "tgt_id"])
    tasks = tr.groupby(["img_name", "tgt_id"]).agg(
        absent=("absent", "first"), category=("category", "first"), W=("W", "first"), H=("H", "first"),
        n_part=("pid", "nunique"), h_nfix=("n_fix", "median"), h_time=("time", "median"),
        h_acc=("correct", "mean")).reset_index()
    for c in ["tgt_x", "tgt_y", "tgt_width", "tgt_height", "tgt_text", "tgt_color", "original_width", "original_height"]:
        tasks[c] = [first.loc[(a, b), c] for a, b in zip(tasks.img_name, tasks.tgt_id)]
    aim = aim.rename(columns={"m21_0": "aim_blocks", "m4_0": "aim_contour_density", "m8_0": "aim_feature_congestion"})
    tasks = tasks.merge(aim[["img_name", "aim_blocks", "aim_contour_density", "aim_feature_congestion"]], on="img_name", how="left")
    tasks["task_id"] = [f"{Path(i).stem}_{t}" for i, t in zip(tasks.img_name, tasks.tgt_id)]
    tasks.drop(columns=[]).to_csv(PROCESSED / "tasks_all.csv", index=False)
    print("tasks:", len(tasks), "| absent:", tasks.absent.sum())

    # ---------- sample dev / eval (disjoint images, stratified) ----------
    rng = np.random.default_rng(SEED)
    ok = tasks[(tasks.n_part >= 5) & (tasks.tgt_text.astype(str).str.len() > 0)]
    imgs = ok.img_name.unique(); rng.shuffle(imgs)
    dev_imgs = set(imgs[: len(imgs) // 5])
    pick = []
    for split, n_pres, n_abs in [("dev", 4, 2), ("eval", 24, 8)]:   # per category
        pool = ok[ok.img_name.isin(dev_imgs) == (split == "dev")]
        for cat in ["web", "desktop", "mobile"]:
            for absent, n in [(False, n_pres), (True, n_abs)]:
                c = pool[(pool.category == cat) & (pool.absent == absent)].drop_duplicates("img_name")
                sel = c.sample(n=min(n, len(c)), random_state=int(rng.integers(1e9)))
                pick.append(sel.assign(split=split))
    sel = pd.concat(pick).reset_index(drop=True)
    print(sel.groupby(["split", "category", "absent"]).size())

    # ---------- images at display size ----------
    (PROCESSED / "img").mkdir(exist_ok=True); (PROCESSED / "cue").mkdir(exist_ok=True)
    disp = tasks.drop_duplicates("img_name").set_index("img_name")[["W", "H", "original_width"]]

    def load_display(img_name):
        im = cv2.imread(str(RAW / "vsgui10k-images" / img_name))
        W, H = int(disp.loc[img_name, "W"]), int(disp.loc[img_name, "H"])
        interp = cv2.INTER_AREA if W < im.shape[1] else cv2.INTER_CUBIC
        return cv2.resize(im, (W, H), interpolation=interp)

    for img in sel.img_name.unique():
        cv2.imwrite(str(PROCESSED / "img" / f"{Path(img).stem}.png"), load_display(img))

    # ---------- cues ----------
    # Present tasks: the annotated target of the shown image.
    # Absent tasks: the public release does not include which foreign target was cued, so we re-draw one
    # following the authors' procedure (a target annotated on another screenshot), avoiding generic labels.
    targets["text_norm"] = targets.tgt_text.astype(str).str.strip().str.lower()
    shown_texts = targets.groupby("ueyes_img_name").text_norm.apply(set)
    out_tasks = []
    for r in sel.itertuples():
        if r.absent:
            shown = shown_texts.get(r.img_name, set())
            cand = targets[(targets.ueyes_img_name != r.img_name) & targets.ueyes_img_name.isin(disp.index)
                           & (targets.text_norm.str.len() >= 4) & ~targets.text_norm.isin(GENERIC | shown)]
            c = cand.sample(1, random_state=int(rng.integers(1e9))).iloc[0]
            src, bx, by, bw, bh = c.ueyes_img_name, c.tgt_x / 100, c.tgt_y / 100, c.tgt_width / 100, c.tgt_height / 100
            text, color = str(c.tgt_text), str(c.tgt_color)
        else:
            src, bx, by, bw, bh = r.img_name, r.tgt_x, r.tgt_y, r.tgt_width, r.tgt_height
            text, color = str(r.tgt_text), str(r.tgt_color)
        im = load_display(src)
        Hs, Ws = im.shape[:2]
        crop = im[int(by * Hs): int(np.ceil((by + bh) * Hs)), int(bx * Ws): int(np.ceil((bx + bw) * Ws))]
        cv2.imwrite(str(PROCESSED / "cue" / f"{r.task_id}.png"), crop)
        out_tasks.append(dict(
            task_id=r.task_id, split=r.split, img=Path(r.img_name).stem, category=r.category, absent=bool(r.absent),
            W=int(r.W), H=int(r.H),
            target_box=None if r.absent else [round(r.tgt_x * r.W, 1), round(r.tgt_y * r.H, 1),
                                               round(r.tgt_width * r.W, 1), round(r.tgt_height * r.H, 1)],
            cue_text=text, cue_color=color, cue_source=Path(src).stem, cue_resampled=bool(r.absent),
            human=dict(n=int(r.n_part), nfix_median=float(r.h_nfix), time_median=float(r.h_time), acc=float(r.h_acc)),
            aim=dict(blocks=None if pd.isna(r.aim_blocks) else float(r.aim_blocks),
                     contour_density=None if pd.isna(r.aim_contour_density) else float(r.aim_contour_density),
                     feature_congestion=None if pd.isna(r.aim_feature_congestion) else float(r.aim_feature_congestion))))
    (PROCESSED / "tasks.json").write_text(json.dumps(out_tasks, indent=1))

    ids = set(zip(sel.img_name, sel.tgt_id))
    hum = tr[[(a, b) in ids for a, b in zip(tr.img_name, tr.tgt_id)]].copy()
    hum["task_id"] = [f"{Path(i).stem}_{t}" for i, t in zip(hum.img_name, hum.tgt_id)]
    cols = ["task_id", "pid", "cue", "n_fix", "time", "outcome", "correct", "first_on_target", "fix"]
    (PROCESSED / "human.json").write_text(json.dumps(hum[cols].to_dict("records")))
    tr.drop(columns=["fix"]).to_csv(PROCESSED / "human_trials_all.csv", index=False)
    print("wrote", len(out_tasks), "tasks,", len(hum), "human trials")


if __name__ == "__main__":
    main()
