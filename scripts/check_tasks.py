import sys, pandas as pd
d = sys.argv[1]
f = pd.read_csv(f"{d}/vsgui10k_fixations.csv", usecols=["pid","img_type","img_name","tgt_id","absent","cue","tgt_x","tgt_y","tgt_width","tgt_height","original_width","original_height","scale_x","scale_y","tgt_text","tgt_color"])
s = f[f.img_type == 2].drop_duplicates(["pid","img_name","tgt_id"])
g = s.groupby(["img_name","tgt_id"])
print("tasks", g.ngroups, "| cue unique per task:", (g.cue.nunique()==1).mean(), "| absent unique:", (g.absent.nunique()==1).mean())
print("participants/task:", g.size().describe().round(1).to_dict())
t = pd.read_csv(f"{d}/vsgui10k_targets.csv")
m = s.drop_duplicates("tgt_id").merge(t, on="tgt_id", suffixes=("", "_t"))
print(m[["absent","img_name","ueyes_img_name","tgt_x","tgt_x_t","tgt_y","tgt_y_t","tgt_width","tgt_width_t"]].head(6))
print("display scale (screen px per image px):", (s.scale_x*1920/s.original_width).describe().round(2).to_dict())
print("absent tasks:", g.absent.first().sum())
