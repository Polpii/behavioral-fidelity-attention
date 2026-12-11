"""Redesign test (use case): would a design change help people find the target?

For every target-present eval task we make two edited screens, identical except for one change:
  hl     the TARGET gets a salient highlight (orange outline + light tint), the classic "make the CTA stand out" fix
  decoy  the same highlight is drawn on a target-sized region elsewhere (point-mirrored through the screen centre):
         a control, vision science predicts it captures attention and slows search down
There is no human data for edited screens: these are predictions, labelled as such. The original screen
(variant "orig") reuses the eval episodes. Agent E keeps the same persona, cue and noise seed on every version of a
screen (agents.persona_for keys on base_task), so within a pair only the image differs.

Writes processed/img/<img>__<suffix>.png, processed/cue/<task_id>.png and processed/tasks_redesign.json.
Run: python -I pipeline/redesign.py
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import json, shutil
import cv2, numpy as np
from config import PROCESSED

COLOR = (0, 120, 255)   # BGR orange
PAD, THICK, TINT = 6, 4, 0.22


def highlight(img, box):
    x, y, w, h = box
    H, W = img.shape[:2]
    x0, y0 = int(max(0, x - PAD)), int(max(0, y - PAD))
    x1, y1 = int(min(W - 1, x + w + PAD)), int(min(H - 1, y + h + PAD))
    out = img.copy()
    over = out.copy()
    cv2.rectangle(over, (x0, y0), (x1, y1), COLOR, -1)
    out = cv2.addWeighted(over, TINT, out, 1 - TINT, 0)
    cv2.rectangle(out, (x0, y0), (x1, y1), COLOR, THICK, cv2.LINE_AA)
    return out


def decoy_box(t):
    x, y, w, h = t["target_box"]
    W, H = t["W"], t["H"]
    cx, cy = W - (x + w / 2), H - (y + h / 2)          # point mirror through the screen centre
    if abs(cx - (x + w / 2)) < w + 40 and abs(cy - (y + h / 2)) < h + 40:   # target near the centre: shift sideways
        cx = (cx + W / 3) % W
    nx = float(np.clip(cx - w / 2, PAD, W - w - PAD)); ny = float(np.clip(cy - h / 2, PAD, H - h - PAD))
    return [round(nx, 1), round(ny, 1), w, h]


def build():
    tasks = [t for t in json.loads((PROCESSED / "tasks.json").read_text()) if t["split"] == "eval" and not t["absent"]]
    out = []
    for t in tasks:
        img = cv2.imread(str(PROCESSED / "img" / f"{t['img']}.png"))
        for v in ["hl", "decoy"]:
            box = t["target_box"] if v == "hl" else decoy_box(t)
            name = f"{t['img']}__{t['task_id'].split('_', 1)[1]}_{v}"
            cv2.imwrite(str(PROCESSED / "img" / f"{name}.png"), highlight(img, box))
            tid = f"{t['task_id']}__{v}"
            shutil.copy(PROCESSED / "cue" / f"{t['task_id']}.png", PROCESSED / "cue" / f"{tid}.png")
            out.append({**t, "task_id": tid, "split": "redesign", "img": name, "variant": v,
                        "base_task": t["task_id"], "edit_box": box})
    (PROCESSED / "tasks_redesign.json").write_text(json.dumps(out, indent=1))
    print(len(out), "edited screens from", len(tasks), "tasks")


if __name__ == "__main__":
    build()
