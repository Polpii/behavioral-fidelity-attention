"""Three agent architectures on the same model (claude-haiku-5-5).

A  full view      : sees the whole screenshot sharply, answers in one shot.
B  foveated       : sharp 2 deg fovea + blurred periphery, moves its gaze step by step, NO memory
                    (each step sees only the current view and how much budget is left).
C  foveated+memory: same perception as B, plus a visual memory (already-fixated regions stay sharp,
                    numbered) and its own notes, and is told to pick fixations that reduce its uncertainty.
D  C + crowding   : the periphery is also spatially scrambled (foveate.py), so peripheral text cannot be read.
E  D + individuals: each episode embodies one real participant's habits (personas.py, fitted on non-eval trials)
                    and the eye lands imprecisely (saccade landing error, LANDING_SD of the saccade amplitude).

Every episode is cached as JSON in data/runs/<agent>/<task>__<cue>__r<run>.json.
Run:  python -I pipeline/agents.py --split dev --agents A,B,C --runs 1
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import argparse, asyncio, base64, hashlib, json, time
from datetime import datetime, timezone
import cv2, numpy as np
import anthropic
import foveate
from config import PROCESSED, RUNS, MODEL, MAX_STEPS, PX_PER_DEG, FOVEA_DEG, CROWDING, LANDING_SD
from foveate import render, _pyramid

CUES = ["i", "t", "tc"]            # run r uses CUES[r % 3]: image / text / text+colour, as in the human study
EFFORT = "low"

SCHEMA_A = {"type": "object", "additionalProperties": False,
            "required": ["observation", "decision", "x", "y", "belief_present"],
            "properties": {"observation": {"type": "string"},
                           "decision": {"type": "string", "enum": ["found", "absent"]},
                           "x": {"type": "integer"}, "y": {"type": "integer"},
                           "belief_present": {"type": "integer"}}}
SCHEMA_BC = {**SCHEMA_A, "properties": {**SCHEMA_A["properties"],
             "decision": {"type": "string", "enum": ["fixate", "found", "absent"]}}}

SYSTEM = """You are a participant in a visual search experiment on user interfaces.
A screenshot of a user interface is shown on a monitor. Find the target element as quickly as you can,
or decide that it is not on the screen. Roughly one trial in ten has no target.
Coordinates are pixels in the screenshot image you are given: x from 0 (left) to width-1, y from 0 (top) to height-1.
Reply with JSON only. Keep "observation" under 15 words. "belief_present" is your belief (0-100) that the target is somewhere on this screen."""

PERCEPTION = {
    "A": "You see the whole screenshot at once.",
    "B": f"""Your vision is human-like: only a small region around your gaze point (inside the red circle, radius {round(FOVEA_DEG * PX_PER_DEG)} px)
is sharp; everything else is blurred peripheral vision, where only large shapes, colours and layout are visible.
To read or check an element you must move your gaze onto it. You have no memory of where you looked before.""",
    "C": f"""Your vision is human-like: only a small region around your gaze point (inside the red circle, radius {round(FOVEA_DEG * PX_PER_DEG)} px)
is sharp; everything else is blurred peripheral vision, where only large shapes, colours and layout are visible.
To read or check an element you must move your gaze onto it. Regions you already inspected stay sharp in your visual memory
and are marked with numbered blue dots. Plan each fixation where it most reduces your uncertainty about the target's location,
using the layout seen in the periphery; avoid re-inspecting regions you have already seen.""",
}
PERCEPTION["D"] = PERCEPTION["C"].replace("everything else is blurred peripheral vision, where only large shapes, colours and layout are visible.",
                                          "everything else is blurred, jumbled peripheral vision, where only large shapes, colours and layout are visible\n"
                                          "(text and small details outside the circle cannot be read).")
PERCEPTION["E"] = PERCEPTION["D"]
PERSONA = """About you: you are one particular participant, with your own search habits measured in an earlier session.
- When the target is not on the screen, you usually give up and answer "absent" after about {patience} fixations.
- You search {speed}.
- {hasty}"""
SPEED_TXT = {"slow": "more slowly and thoroughly than most people", "fast": "faster and more hastily than most people",
             "avg": "at an average pace"}
HASTY_TXT = {True: "You tend to answer as soon as something looks like the target, without always checking it closely.",
             False: "You usually check an element closely before answering."}


def persona_for(task, run):
    ps = json.loads((PROCESSED / "personas.json").read_text())
    key = task.get("base_task", task["task_id"])   # redesign variants reuse the original screen's persona and noise seed
    rng = np.random.default_rng(int(hashlib.sha1(f"{key}|{run}".encode()).hexdigest()[:8], 16))
    p = ps[rng.integers(len(ps))]
    sp = "slow" if p["speed"] > 0.1 else "fast" if p["speed"] < -0.1 else "avg"
    return p, PERSONA.format(patience=p["patience"], speed=SPEED_TXT[sp], hasty=HASTY_TXT[p["hasty_above_median"]]), rng


def b64png(img):
    ok, buf = cv2.imencode(".png", img)
    return base64.standard_b64encode(buf.tobytes()).decode()


def img_block(img):
    return {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64png(img)}}


def cue_blocks(task, cue):
    if cue == "i":
        crop = cv2.imread(str(PROCESSED / "cue" / f"{task['task_id']}.png"))
        return [{"type": "text", "text": "TARGET (exactly as it looks on screen):"}, img_block(crop)]
    txt = f'TARGET: the element labelled "{task["cue_text"]}"'
    if cue == "tc":
        txt += f', on a {task["cue_color"]} background'
    return [{"type": "text", "text": txt + "."}]


def prompt_hash():
    abc = {k: PERCEPTION[k] for k in "ABC"}
    return hashlib.sha1(json.dumps([SYSTEM, abc, SCHEMA_A, SCHEMA_BC, EFFORT, MODEL]).encode()).hexdigest()[:10]


def prompt_hash_for(agent):
    h = prompt_hash()
    if agent in "DE":
        h = hashlib.sha1(json.dumps([h, PERCEPTION["D"]]).encode()).hexdigest()[:10]
    if agent == "E":
        h = hashlib.sha1(json.dumps([h, PERSONA, SPEED_TXT, list(HASTY_TXT.values())]).encode()).hexdigest()[:10]
    return h


class Runner:
    def __init__(self, concurrency, tag):
        self.tag = tag
        self.client = anthropic.AsyncAnthropic(max_retries=8)
        self.sem = asyncio.Semaphore(concurrency)
        self.usage = {"input": 0, "output": 0, "calls": 0}

    async def call(self, content, schema):
        async with self.sem:
            r = await self.client.messages.create(
                model=MODEL, max_tokens=4000, system=SYSTEM,
                output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": schema}},
                messages=[{"role": "user", "content": content}])
        self.usage["input"] += r.usage.input_tokens; self.usage["output"] += r.usage.output_tokens; self.usage["calls"] += 1
        if r.stop_reason == "refusal":
            raise RuntimeError("refusal")
        text = next(b.text for b in r.content if b.type == "text")
        return json.loads(text), r.usage

    async def episode(self, agent, task, cue, run):
        out = RUNS / self.tag / agent / f"{task['task_id']}__{cue}__r{run}.json"
        if out.exists():
            return
        img = cv2.imread(str(PROCESSED / "img" / f"{task['img']}.png"))
        H, W = img.shape[:2]
        head = cue_blocks(task, cue)
        steps, t0 = [], time.time()
        if agent == "A":
            content = head + [{"type": "text", "text": f"{PERCEPTION['A']}\nSCREENSHOT ({W}x{H} px):"}, img_block(img),
                              {"type": "text", "text": 'Decide "found" (give the target centre x, y) or "absent".'}]
            res, u = await self.call(content, SCHEMA_A)
            steps.append({**res, "fx": None, "fy": None, "in_tok": u.input_tokens, "out_tok": u.output_tokens})
            fixations, intended, persona, crowd = [], [], None, 0.0
        else:
            pyr = _pyramid(img)
            fixations = [(W / 2, H / 2)]          # trials start on a central fixation cross, as for participants
            notes, intended = [], []
            remember = agent in "CDE"
            crowd = CROWDING if agent in "DE" else 0.0
            persona = persona_txt = None
            if agent == "E":
                persona, persona_txt, rng = persona_for(task, run)
            while True:
                k = len(fixations)
                cur, mem = fixations[-1], (fixations[:-1] if remember else [])
                view = await asyncio.to_thread(render, img, cur, mem, pyr, True, crowd)
                txt = PERCEPTION[agent] + (f"\n{persona_txt}" if persona_txt else "")
                txt += (f"\nYour gaze is at ({int(cur[0])}, {int(cur[1])}). "
                        f"This is fixation {k} of at most {MAX_STEPS}.")
                if remember and notes:
                    txt += "\nYour notes from earlier fixations:\n" + "\n".join(notes)
                txt += ('\nChoose: "fixate" (move your gaze to x, y), "found" (the target is at x, y; only once you have seen it '
                        'clearly), or "absent" (you are confident it is not on the screen).')
                content = head + [{"type": "text", "text": f"WHAT YOU SEE NOW ({W}x{H} px):"}, img_block(view),
                                  {"type": "text", "text": txt}]
                res, u = await self.call(content, SCHEMA_BC)
                steps.append({**res, "fx": round(cur[0], 1), "fy": round(cur[1], 1),
                              "in_tok": u.input_tokens, "out_tok": u.output_tokens})
                notes.append(f"{k}. at ({int(cur[0])}, {int(cur[1])}): {res['observation']}")
                if res["decision"] != "fixate":
                    break
                if k >= MAX_STEPS:
                    steps[-1]["decision"] = "timeout"
                    break
                tx, ty = float(np.clip(res["x"], 0, W - 1)), float(np.clip(res["y"], 0, H - 1))
                if agent == "E":                    # the eye does not land exactly where it aimed
                    amp = float(np.hypot(tx - cur[0], ty - cur[1]))
                    intended.append([round(tx, 1), round(ty, 1)])
                    tx = float(np.clip(tx + rng.normal(0, LANDING_SD * amp), 0, W - 1))
                    ty = float(np.clip(ty + rng.normal(0, LANDING_SD * amp), 0, H - 1))
                fixations.append((tx, ty))
        final = steps[-1]
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({
            "agent": agent, "task_id": task["task_id"], "cue": cue, "run": run, "model": MODEL, "effort": EFFORT,
            "prompt_hash": prompt_hash_for(agent), "landing_sd": LANDING_SD if agent == "E" else 0, "tag": self.tag, "periphery_slope": foveate.SLOPE, "crowding": crowd, "max_steps": MAX_STEPS,
            "persona": persona, "intended": intended, "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "seconds": round(time.time() - t0, 1), "W": W, "H": H,
            "fixations": [[round(x, 1), round(y, 1)] for x, y in fixations],
            "decision": final["decision"], "answer": [final["x"], final["y"]], "steps": steps}, indent=1))


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev"); ap.add_argument("--agents", default="A,B,C")
    ap.add_argument("--runs", type=int, default=1); ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--tag", default="main"); ap.add_argument("--slope", type=float, default=None)
    ap.add_argument("--present-only", action="store_true")
    ap.add_argument("--max-cost", type=float, default=None, help="start no new episode past this list-price cost ($)")
    ap.add_argument("--crowd", type=float, default=None); ap.add_argument("--run-offset", type=int, default=0)
    a = ap.parse_args()
    src = PROCESSED / ("tasks_redesign.json" if a.split == "redesign" else "tasks.json")
    tasks = [t for t in json.loads(src.read_text()) if t["split"] == a.split]
    if a.slope is not None:
        foveate.SLOPE = a.slope
    if a.crowd is not None:
        global CROWDING
        CROWDING = a.crowd
    if a.present_only:
        tasks = [t for t in tasks if not t["absent"]]
    if a.limit:
        tasks = tasks[: a.limit]
    R = Runner(a.concurrency, a.tag)
    jobs = [(ag, t, CUES[r % 3], r) for r in range(a.run_offset, a.run_offset + a.runs) for t in tasks for ag in a.agents.split(",")]
    print(flush=True); print(f"{len(jobs)} episodes, model {MODEL}, effort {EFFORT}, prompt {prompt_hash()}, slope {foveate.SLOPE}, crowd {CROWDING}, tag {a.tag}")
    t0 = time.time(); done = 0

    ep_sem = asyncio.Semaphore(a.concurrency)   # bound live episodes (each holds a blur pyramid in memory)

    async def one(j):
        nonlocal done
        try:
            async with ep_sem:
                spent = R.usage["input"] / 1e6 * 0.10 + R.usage["output"] / 1e6 * 0.50
                if a.max_cost is not None and spent > a.max_cost:
                    return
                await R.episode(*j)
        except Exception as e:
            print("FAILED", j[0], j[1]["task_id"], j[2], repr(e)[:200])
        done += 1
        if done % 10 == 0 or done == len(jobs):
            cost = R.usage["input"] / 1e6 * 0.10 + R.usage["output"] / 1e6 * 0.50
            print(f"{done}/{len(jobs)} episodes | {R.usage['calls']} calls | ${cost:.3f} | {time.time() - t0:.0f}s", flush=True)

    await asyncio.gather(*[one(j) for j in jobs])
    print("usage", R.usage)


if __name__ == "__main__":
    asyncio.run(main())
