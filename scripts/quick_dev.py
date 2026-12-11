import sys, json, glob, numpy as np, pandas as pd
sys.path.insert(0, "pipeline")
from config import PROCESSED, RUNS, PX_PER_DEG
tasks = {t["task_id"]: t for t in json.loads((PROCESSED / "tasks.json").read_text())}
def dist_box(x, y, b):
    bx, by, bw, bh = b
    return np.hypot(max(bx - x, 0, x - bx - bw), max(by - y, 0, y - by - bh))
rows = []
for f in glob.glob(str(RUNS / sys.argv[2] / "*" / "*.json")):
    e = json.load(open(f)); t = tasks[e["task_id"]]
    if t["split"] != sys.argv[1]: continue
    d = e["decision"]
    if t["absent"]: out = "correct_reject" if d in ("absent", "timeout") else "false_alarm"
    elif d in ("absent", "timeout"): out = "miss"
    else: out = "hit" if dist_box(*e["answer"], t["target_box"]) <= 3 * PX_PER_DEG else "wrong_location"
    rows.append(dict(agent=e["agent"], task=e["task_id"], cat=t["category"], absent=t["absent"], cue=e["cue"],
                     n=len(e["steps"]), out=out, h_nfix=t["human"]["nfix_median"], h_acc=t["human"]["acc"], dec=d,
                     dist=None if t["absent"] or d != "found" else dist_box(*e["answer"], t["target_box"]) / PX_PER_DEG))
df = pd.DataFrame(rows)
print(df.groupby(["agent", "absent"]).out.value_counts().unstack(fill_value=0))
print(df.groupby(["agent", "absent"]).n.describe()[["mean", "50%", "max"]])
print(df[df.agent != "A"].pivot_table(index="task", columns="agent", values="n").join(df.groupby("task")[["h_nfix", "absent", "cat"]].first()))
print("A wrong-location distances (deg):", df[(df.agent == "A") & (df.out == "wrong_location")].dist.round(1).tolist())
