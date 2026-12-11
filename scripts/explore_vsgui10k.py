import sys, pandas as pd, numpy as np
d = sys.argv[1]
f = pd.read_csv(f"{d}/vsgui10k_fixations.csv")
print("rows", len(f)); print(f.img_type.value_counts().sort_index())
s = f[f.img_type == 2]
trial = ["pid", "new_img_name"]
print("participants", s.pid.nunique(), "| GUIs", s.img_name.nunique(), "| trials", s.groupby(trial).ngroups)
t = s.groupby(trial).agg(n_fix=("FPOGID", "size"), dur=("TIME", "max"), absent=("absent", "first"),
                         cue=("cue", "first"), cat=("category", "first"), img=("img_name", "first"))
print(t[["n_fix", "dur"]].describe().round(2))
print(t.absent.value_counts()); print(t.cue.value_counts()); print(t.cat.value_counts())
print("trials per GUI:"); print(t.groupby("img").size().describe().round(1))
print("median duration by absent:"); print(t.groupby("absent").dur.median().round(2))
print("fix duration median (s):", s.FPOGD.median().round(3))
print("scaled coords range x", s.FPOGX_scaled.quantile([.01, .99]).round(2).tolist(), "y", s.FPOGY_scaled.quantile([.01, .99]).round(2).tolist())
# target hit: did any fixation land in target box (present trials)?
p = s[s.absent == False].copy()
hit = (p.FPOGX_scaled.between(p.tgt_x, p.tgt_x + p.tgt_width)) & (p.FPOGY_scaled.between(p.tgt_y, p.tgt_y + p.tgt_height))
p["hit"] = hit
h = p.groupby(trial).hit.any()
print("present trials with >=1 fixation on target box:", round(h.mean(), 3))
print("validation rows (img_type 3):"); print(f[f.img_type == 3].iloc[:2].T.head(12))
