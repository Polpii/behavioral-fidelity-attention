"""Patience probe for agent E: does changing ONLY the patience number in the persona change the search?

Question (from a reader): "If you varied only the patience cue for the same persona and screen, would it change even
the first place the model chooses to look?"

For each eval screen, the persona (speed, haste) and the cue type are fixed; only the patience number in the persona
text changes (--levels). Repeat r uses the same landing-noise seed at every level, so within a repeat the only
difference between levels is the patience number. The model's own sampling is not seeded, so repeats of the same level
measure the sampling noise that a patience effect has to beat.

  first : stop after step 1 and record the first fixation the model asks for (before landing noise), all eval screens
  full  : full episodes on target-absent eval screens (does the stopping point follow the patience number?)

Episodes are cached in data/runs/<tag>/<probe>/<task>__p<patience>__r<rep>.json. Existing runs are never touched.
Run:  python -I pipeline/patience_probe.py --probe first [--levels 10,28,29,60] [--repeats 5] [--dry-run]
Pre-registration: docs/patience_probe_prereg.md (written and committed before any run).
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import argparse, asyncio, hashlib, json, time
from datetime import datetime, timezone
import cv2, numpy as np
import foveate
from foveate import render, _pyramid
from config import PROCESSED, RUNS, MODEL, MAX_STEPS, CROWDING, LANDING_SD
import agents
from agents import Runner, PERCEPTION, PERSONA, SPEED_TXT, HASTY_TXT, SCHEMA_BC, EFFORT, cue_blocks, img_block


def cost_of(u):
    """Claude Haiku 5.5 list price for prompts under 100K tokens: $0.10 / $0.50 per million input / output tokens."""
    return u["input"] / 1e6 * 0.10 + u["output"] / 1e6 * 0.50

CUE = "t"   # text cue for every episode, so the cue never differs between levels


def fixed_persona(task):
    """The persona agent E would get on this screen in run 0 (same draw as agents.persona_for)."""
    p, _, _ = agents.persona_for(task, 0)
    sp = "slow" if p["speed"] > 0.1 else "fast" if p["speed"] < -0.1 else "avg"
    return p, sp


async def episode(R, task, probe, patience, rep, tag):
    out = RUNS / tag / probe / f"{task['task_id']}__p{patience}__r{rep}.json"
    if out.exists():
        return
    p, sp = fixed_persona(task)
    persona_txt = PERSONA.format(patience=patience, speed=SPEED_TXT[sp], hasty=HASTY_TXT[p["hasty_above_median"]])
    rng = np.random.default_rng(int(hashlib.sha1(f"{task['task_id']}|probe|{rep}".encode()).hexdigest()[:8], 16))
    img = cv2.imread(str(PROCESSED / "img" / f"{task['img']}.png"))
    H, W = img.shape[:2]
    head = cue_blocks(task, CUE)
    pyr = _pyramid(img)
    fixations, notes, intended, steps, t0 = [(W / 2, H / 2)], [], [], [], time.time()
    max_steps = 1 if probe == "first" else MAX_STEPS
    while True:
        k = len(fixations)
        cur, mem = fixations[-1], fixations[:-1]
        view = await asyncio.to_thread(render, img, cur, mem, pyr, True, CROWDING)
        txt = PERCEPTION["E"] + f"\n{persona_txt}"
        txt += (f"\nYour gaze is at ({int(cur[0])}, {int(cur[1])}). "
                f"This is fixation {k} of at most {MAX_STEPS}.")
        if notes:
            txt += "\nYour notes from earlier fixations:\n" + "\n".join(notes)
        txt += ('\nChoose: "fixate" (move your gaze to x, y), "found" (the target is at x, y; only once you have seen it '
                'clearly), or "absent" (you are confident it is not on the screen).')
        content = head + [{"type": "text", "text": f"WHAT YOU SEE NOW ({W}x{H} px):"}, img_block(view),
                          {"type": "text", "text": txt}]
        res, u = await R.call(content, SCHEMA_BC)
        steps.append({**res, "fx": round(cur[0], 1), "fy": round(cur[1], 1),
                      "in_tok": u.input_tokens, "out_tok": u.output_tokens})
        notes.append(f"{k}. at ({int(cur[0])}, {int(cur[1])}): {res['observation']}")
        if res["decision"] != "fixate" or k >= max_steps:
            if res["decision"] == "fixate" and k >= MAX_STEPS:
                steps[-1]["decision"] = "timeout"
            break
        tx, ty = float(np.clip(res["x"], 0, W - 1)), float(np.clip(res["y"], 0, H - 1))
        amp = float(np.hypot(tx - cur[0], ty - cur[1]))
        intended.append([round(tx, 1), round(ty, 1)])
        tx = float(np.clip(tx + rng.normal(0, LANDING_SD * amp), 0, W - 1))
        ty = float(np.clip(ty + rng.normal(0, LANDING_SD * amp), 0, H - 1))
        fixations.append((tx, ty))
    first = steps[0]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "probe": probe, "task_id": task["task_id"], "absent": bool(task["absent"]), "cue": CUE, "rep": rep,
        "patience": patience, "persona_pid": p["pid"], "speed": sp, "hasty_above_median": p["hasty_above_median"],
        "model": MODEL, "effort": EFFORT, "landing_sd": LANDING_SD, "crowding": CROWDING,
        "periphery_slope": foveate.SLOPE, "max_steps": MAX_STEPS, "W": W, "H": H, "tag": tag,
        "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "seconds": round(time.time() - t0, 1),
        "first_decision": first["decision"], "first_xy": [first["x"], first["y"]],
        "n_fix": len(fixations), "decision": steps[-1]["decision"], "intended": intended,
        "fixations": [[round(x, 1), round(y, 1)] for x, y in fixations], "steps": steps}, indent=1))


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", choices=["first", "full"], required=True)
    ap.add_argument("--levels", default="10,28,29,60"); ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--tag", default="patience_probe"); ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0); ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-cost", type=float, default=3.0, help="stop launching new episodes past this estimated cost ($)")
    a = ap.parse_args()
    tasks = [t for t in json.loads((PROCESSED / "tasks.json").read_text()) if t["split"] == "eval"]
    if a.probe == "full":
        tasks = [t for t in tasks if t["absent"]]
    if a.limit:
        tasks = tasks[: a.limit]
    levels = [int(x) for x in a.levels.split(",")]
    jobs = [(t, lv, r) for r in range(a.repeats) for t in tasks for lv in levels]
    np.random.default_rng(20261230).shuffle(jobs)   # levels interleaved in one session, fixed order
    todo = [j for j in jobs if not (RUNS / a.tag / a.probe / f"{j[0]['task_id']}__p{j[1]}__r{j[2]}.json").exists()]
    print(f"{len(jobs)} episodes ({len(todo)} to run), probe {a.probe}, levels {levels}, repeats {a.repeats}, "
          f"model {MODEL}, effort {EFFORT}, tag {a.tag}", flush=True)
    if a.dry_run:
        return
    R = Runner(a.concurrency, a.tag)
    t0, done, failed = time.time(), 0, 0
    live = asyncio.Semaphore(a.concurrency)   # at most this many episodes hold an image and its pyramid at once

    async def one(j):
        nonlocal done, failed
        async with live:
            if cost_of(R.usage) > a.max_cost:
                return
            try:
                await episode(R, j[0], a.probe, j[1], j[2], a.tag)
            except Exception as e:  # noqa: BLE001
                failed += 1
                print("FAILED", j[0]["task_id"], j[1], j[2], repr(e)[:120], flush=True)
        done += 1
        if done % 20 == 0 or done == len(todo):
            print(f"{done}/{len(todo)} episodes | {R.usage['calls']} calls | ${cost_of(R.usage):.3f} | "
                  f"{time.time() - t0:.0f}s", flush=True)

    await asyncio.gather(*(one(j) for j in todo))
    print("usage", R.usage, f"cost ${cost_of(R.usage):.3f}", "failed", failed, flush=True)


if __name__ == "__main__":
    asyncio.run(main())
