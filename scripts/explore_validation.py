import sys, pandas as pd, numpy as np
d = sys.argv[1]
f = pd.read_csv(f"{d}/vsgui10k_fixations.csv")
# trial key: in the sequence, each trial = target desc(0) -> cross(1) -> search(2) -> validation(3), new_img_name increments
s = f[f.img_type == 2]; v = f[f.img_type == 3]
print("search new_img_name example:", s.new_img_name.iloc[:3].tolist(), "validation:", v.new_img_name.iloc[:3].tolist())
# map validation to search trial: validation new_img_name = search+1? check one participant
p = f[f.pid == f.pid.iloc[0]][["img_type", "new_img_name", "img_name", "tgt_id", "absent"]].drop_duplicates().head(12)
print(p)
# validation gaze in screen coords (FPOGX/Y raw, 0-1 of screen), last 1.5 s median
vv = v.groupby(["pid", "img_name", "tgt_id"]).agg(vx=("FPOGX_debias", "median"), vy=("FPOGY_debias", "median"),
     vxs=("FPOGX_scaled", "median"), vys=("FPOGY_scaled", "median"), absent=("absent", "first"),
     tx=("tgt_x", "first"), ty=("tgt_y", "first"), tw=("tgt_width", "first"), th=("tgt_height", "first"))
print(vv.groupby("absent")[["vx", "vy", "vxs", "vys"]].describe().T.round(2))
