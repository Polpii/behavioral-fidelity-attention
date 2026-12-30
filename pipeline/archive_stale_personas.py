"""Set aside the agent E episodes whose persona text changed when personas.json was fixed.

An episode is stale if the persona text it was run with differs from the text agents.persona_for gives now. The others
were run with a byte-identical prompt, so they stay. Stale episodes are moved, never deleted, to
data/runs/<tag>_before_persona_fix/E; agents.py then reruns only the missing ones.
Run once: python -I pipeline/archive_stale_personas.py [--apply]
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import argparse, json
import agents
from config import PROCESSED, RUNS


def text(p):
    sp = "slow" if p["speed"] > 0.1 else "fast" if p["speed"] < -0.1 else "avg"
    return agents.PERSONA.format(patience=p["patience"], speed=agents.SPEED_TXT[sp],
                                 hasty=agents.HASTY_TXT[p["hasty_above_median"]])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--apply", action="store_true"); a = ap.parse_args()
    for tag, src in (("main", "tasks.json"), ("redesign", "tasks_redesign.json")):
        tasks = {t["task_id"]: t for t in json.loads((PROCESSED / src).read_text())}
        files = sorted((RUNS / tag / "E").glob("*.json")); stale = []
        for f in files:
            e = json.loads(f.read_text(encoding="utf-8"))
            p, new, _ = agents.persona_for(tasks[e["task_id"]], e["run"])
            assert p["pid"] == e["persona"]["pid"], f"{f.name}: a different participant is drawn"
            if text(e["persona"]) != new:
                stale.append(f)
        print(tag, len(files), "episodes,", len(stale), "stale")
        if a.apply:
            out = RUNS / f"{tag}_before_persona_fix" / "E"; out.mkdir(parents=True, exist_ok=True)
            for f in stale:
                assert not (out / f.name).exists(), f"{f.name} already archived"
                f.rename(out / f.name)
