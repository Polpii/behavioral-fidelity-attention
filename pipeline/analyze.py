"""Compare agents with humans on the eval split and export everything the web demo needs.

Fidelity is measured at three levels:
  1. Outcomes    accuracy, misses, false alarms (same 3-degree rule for humans and agents)
  2. Effort      fixations per trial; does the agent struggle on the trials where humans struggle?
                 (Spearman across tasks, vs a human split-half ceiling and a clutter-only baseline)
  3. Space/time  fixation maps (NSS, CC, SIM vs split-half human ceiling, centre prior, saliency baseline)
                 and scanpaths (DTW distance in degrees vs human-human)
plus classic visual-search effects (absent > present, cue type, clutter), stopping behaviour on
target-absent trials (patience), and run-to-run vs person-to-person variability (homogeneity).

Run: python -I pipeline/analyze.py [--tag main]
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import argparse, json, glob, shutil, base64
from collections import defaultdict
import numpy as np, pandas as pd, cv2
from config import PROCESSED, RUNS, WEB_DATA, PX_PER_DEG, MODEL, MAX_STEPS, PERIPHERY_SLOPE, FOVEA_DEG, CROWDING, LANDING_SD

TOL = 3.0 * PX_PER_DEG
GRID_W = 128
AGENTS = ["A", "B", "C", "D", "E"]
FOVEATED = ["B", "C", "D", "E"]
rng = np.random.default_rng(0)


def dist_box(x, y, b):
    bx, by, bw, bh = b
    return float(np.hypot(max(bx - x, 0, x - bx - bw), max(by - y, 0, y - by - bh)))


def outcome(task, decision, x, y):
    said_absent = decision in ("absent", "timeout")
    if task["absent"]:
        return "correct_reject" if said_absent else "false_alarm"
    if said_absent:
        return "miss"
    return "hit" if dist_box(x, y, task["target_box"]) <= TOL else "wrong_location"


# ---------------------------------------------------------------- maps
def grid_shape(t):
    return max(1, round(GRID_W * t["H"] / t["W"])), GRID_W


def density(points, t, sigma_deg=1.0):
    gh, gw = grid_shape(t)
    m = np.zeros((gh, gw), np.float32)
    s = gw / t["W"]
    for x, y in points:
        gx, gy = int(np.clip(x * s, 0, gw - 1)), int(np.clip(y * s, 0, gh - 1))
        m[gy, gx] += 1
    if m.sum() == 0:
        return np.full((gh, gw), 1.0 / (gh * gw), np.float32)
    m = cv2.GaussianBlur(m, (0, 0), sigma_deg * PX_PER_DEG * s)
    return m / m.sum()


def nss(m, points, t):
    s = m.shape[1] / t["W"]
    z = (m - m.mean()) / (m.std() + 1e-12)
    v = [z[int(np.clip(y * s, 0, m.shape[0] - 1)), int(np.clip(x * s, 0, m.shape[1] - 1))] for x, y in points]
    return float(np.mean(v)) if v else np.nan


def cc(a, b):
    return float(np.corrcoef(a.ravel(), b.ravel())[0, 1])


def sim(a, b):
    return float(np.minimum(a / a.sum(), b / b.sum()).sum())


def spectral_residual(img, t):
    """Hou & Zhang (2007) saliency: a classic non-learned bottom-up baseline."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    g = cv2.resize(g, (64, max(1, round(64 * t["H"] / t["W"]))))
    F = np.fft.fft2(g)
    logA = np.log(np.abs(F) + 1e-9)
    res = logA - cv2.blur(logA, (3, 3))
    sal = np.abs(np.fft.ifft2(np.exp(res + 1j * np.angle(F)))) ** 2
    sal = cv2.GaussianBlur(sal.astype(np.float32), (0, 0), 2.5)
    sal = cv2.resize(sal, grid_shape(t)[::-1])
    return sal / sal.sum()


def deepgaze(name, t):
    """DeepGaze IIE prediction (pipeline/deepgaze_maps.py) as a density on the analysis grid, or None."""
    f = PROCESSED / "deepgaze" / f"{name}.npy"
    if not f.exists():
        return None
    d = np.exp(np.load(f).astype(np.float64))
    return d / d.sum()


def target_salience(dens, box, W):
    """Mean predicted density inside the box relative to the image mean (>1 = more salient than average)."""
    s = dens.shape[1] / W
    x, y, w, h = box
    x0, y0 = int(x * s), int(y * s)
    x1, y1 = max(x0 + 1, int(np.ceil((x + w) * s))), max(y0 + 1, int(np.ceil((y + h) * s)))
    return float(dens[y0:y1, x0:x1].mean() / dens.mean())


def dtw(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    n, m = len(a), len(b)
    D = np.full((n + 1, m + 1), np.inf); D[0, 0] = 0
    d = np.hypot(a[:, None, 0] - b[None, :, 0], a[:, None, 1] - b[None, :, 1])
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i, j] = d[i - 1, j - 1] + min(D[i - 1, j], D[i, j - 1], D[i - 1, j - 1])
    return D[n, m] / (n + m) / PX_PER_DEG   # mean cost per aligned point, in degrees


def spearman(x, y):
    x, y = pd.Series(x), pd.Series(y)
    ok = x.notna() & y.notna()
    if ok.sum() < 4 or x[ok].nunique() < 2 or y[ok].nunique() < 2:
        return np.nan
    return float(x[ok].rank().corr(y[ok].rank()))


def boot_ci(f, n, B=1000):
    vals = [f(rng.integers(0, n, n)) for _ in range(B)]
    vals = [v for v in vals if not np.isnan(v)]
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))] if vals else [np.nan, np.nan]


def r3(v):
    return None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), 3)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", default="main"); a = ap.parse_args()
    tasks = {t["task_id"]: t for t in json.loads((PROCESSED / "tasks.json").read_text()) if t["split"] == "eval"}
    dev_tasks = [t for t in json.loads((PROCESSED / "tasks.json").read_text()) if t["split"] == "dev"]
    human = defaultdict(list)
    for h in json.loads((PROCESSED / "human.json").read_text()):
        human[h["task_id"]].append(h)

    eps = defaultdict(lambda: defaultdict(list))
    for f in glob.glob(str(RUNS / a.tag / "*" / "*.json")):
        e = json.loads(pathlib.Path(f).read_text())
        if e["task_id"] in tasks:
            eps[e["task_id"]][e["agent"]].append(e)
    tasks = {k: t for k, t in tasks.items() if all(eps[k][ag] for ag in AGENTS)}
    print("eval tasks with all agents:", len(tasks))

    # centre/layout prior from DEV human fixations (normalised coordinates)
    dev_pts = [(x / t["W"], y / t["H"]) for t in dev_tasks for h in human[t["task_id"]] for x, y, _ in h["fix"][1:]]

    rows, ep_rows, spatial, export, meta_dg = [], [], [], {}, {}
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    for sub in ["img", "cue", "heat", "episodes"]:
        shutil.rmtree(WEB_DATA / sub, ignore_errors=True)
    for sub in ["img", "episodes"]:
        (WEB_DATA / sub).mkdir(exist_ok=True)
    png64 = lambda a: "data:image/png;base64," + base64.b64encode(cv2.imencode(".png", a)[1].tobytes()).decode()

    for tid, t in tasks.items():
        H = human[tid]
        # ---- per-episode rows
        for h in H:
            ep_rows.append(dict(task=tid, who="Human", absent=t["absent"], cue=h["cue"], n_fix=h["n_fix"],
                                outcome=h["outcome"], correct=h["correct"]))
        agent_eps = {}
        for ag in AGENTS:
            L = []
            for e in sorted(eps[tid][ag], key=lambda e: e["run"]):
                oc = outcome(t, e["decision"], *e["answer"])
                n = len(e["steps"])
                ep_rows.append(dict(task=tid, who=ag, absent=t["absent"], cue=e["cue"], n_fix=n, outcome=oc,
                                    correct=oc in ("hit", "correct_reject")))
                ep_rows[-1]["patience"] = (e.get("persona") or {}).get("patience")
                L.append(dict(run=e["run"], cue=e["cue"], decision=e["decision"], answer=e["answer"], outcome=oc,
                              persona=e.get("persona"),
                              fixations=e["fixations"] if ag != "A" else [],
                              steps=[{k: s[k] for k in ("fx", "fy", "decision", "x", "y", "belief_present", "observation")}
                                     for s in e["steps"]],
                              recorded_at=e["recorded_at"]))
            agent_eps[ag] = L

        # ---- spatial: maps from fixations after the initial central one
        hpts = [[(x, y) for x, y, _ in h["fix"][1:]] for h in H]
        apts = {ag: [p for e in agent_eps[ag] for p in (e["fixations"][1:] + ([e["answer"]] if e["decision"] == "found" else [])
                                                         if ag != "A" else ([e["answer"]] if e["decision"] == "found" else []))]
                for ag in AGENTS}
        img = cv2.imread(str(PROCESSED / "img" / f"{t['img']}.png"))
        prior = density([(x * t["W"], y * t["H"]) for x, y in dev_pts], t, sigma_deg=2.0)
        sal = spectral_residual(img, t)
        models = {**{ag: density(apts[ag], t) for ag in AGENTS}, "center_prior": prior, "saliency": sal}
        dg = deepgaze(t["img"], t)
        if dg is not None:
            models["deepgaze"] = cv2.resize(dg.astype(np.float32), grid_shape(t)[::-1], interpolation=cv2.INTER_AREA)
            models["deepgaze"] /= models["deepgaze"].sum()
            if not t["absent"]:
                meta_dg[tid] = target_salience(dg, t["target_box"], t["W"])
        all_h = [p for ps in hpts for p in ps]
        rec = {"task": tid, "absent": t["absent"]}
        idx = np.arange(len(H))
        splits = [rng.permutation(idx) for _ in range(10)]
        for name, m in models.items():
            if name in AGENTS and not apts[name]:
                continue
            vals = defaultdict(list)
            for sp in splits:
                h1 = [p for i in sp[: len(sp) // 2] for p in hpts[i]]
                h1m = density(h1, t)
                vals["cc"].append(cc(m, h1m)); vals["sim"].append(sim(m, h1m))
            rec[f"{name}_nss"] = nss(m, all_h, t)
            rec[f"{name}_cc"] = float(np.mean(vals["cc"])); rec[f"{name}_sim"] = float(np.mean(vals["sim"]))
        # human split-half ceiling
        cv_, sv_, nv_ = [], [], []
        for sp in splits:
            h1 = [p for i in sp[: len(sp) // 2] for p in hpts[i]]; h2 = [p for i in sp[len(sp) // 2:] for p in hpts[i]]
            if h1 and h2:
                m1, m2 = density(h1, t), density(h2, t)
                cv_.append(cc(m1, m2)); sv_.append(sim(m1, m2)); nv_.append(nss(m1, h2, t))
        rec.update(human_cc=np.mean(cv_), human_sim=np.mean(sv_), human_nss=np.mean(nv_))
        # scanpaths (DTW in degrees), B and C only; humans vs humans as reference
        hp = [[(x, y) for x, y, _ in h["fix"]] for h in H if len(h["fix"]) >= 2]
        hh = [dtw(p, q) for i, p in enumerate(hp) for q in hp[i + 1:]]
        rec["human_dtw"] = float(np.mean(hh)) if hh else np.nan
        for ag in FOVEATED:
            d = [dtw(e["fixations"], p) for e in agent_eps[ag] for p in hp if len(e["fixations"]) >= 2]
            rec[f"{ag}_dtw"] = float(np.mean(d)) if d else np.nan
        spatial.append(rec)

        # ---- heatmaps (8-bit PNG normalised to own max) and cue, inlined as data URLs to keep the file count low
        heat = {name: png64((255 * m / (m.max() + 1e-12)).astype(np.uint8))
                for name, m in [("H", density(all_h, t)), *[(ag, models[ag]) for ag in AGENTS]]}
        cv2.imwrite(str(WEB_DATA / "img" / f"{t['img']}.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 88])
        cue = png64(cv2.imread(str(PROCESSED / "cue" / f"{tid}.png")))
        export[tid] = dict(task=t, heat=heat, cue=cue, human=[{k: h[k] for k in ("pid", "cue", "n_fix", "time", "outcome", "fix")} for h in H],
                           agents=agent_eps, spatial={k: r3(v) if isinstance(v, (float, np.floating)) else v for k, v in rec.items()})

    E = pd.DataFrame(ep_rows); S = pd.DataFrame(spatial)

    # ------------------------------------------------ 1. outcomes
    acc = {}
    for who, g in E.groupby("who"):
        p, ab = g[~g.absent], g[g.absent]
        acc[who] = dict(hit=r3((p.outcome == "hit").mean()), wrong_location=r3((p.outcome == "wrong_location").mean()),
                        miss=r3((p.outcome == "miss").mean()), correct_reject=r3((ab.outcome == "correct_reject").mean()),
                        false_alarm=r3((ab.outcome == "false_alarm").mean()), n=int(len(g)))

    # ------------------------------------------------ 2. effort fidelity
    per_task = E.groupby(["task", "who"]).n_fix.median().unstack()
    meta = pd.DataFrame([{"task": k, "absent": t["absent"], "blocks": t["aim"]["blocks"], "category": t["category"]}
                         for k, t in tasks.items()]).set_index("task")
    per_task = per_task.join(meta)
    pres = per_task[~per_task.absent]
    # Symmetric comparison: every predictor (an agent's median over its 3 runs, the clutter metric, or the median
    # of 3 participants) is correlated with the median of a random HALF (3) of the participants, re-drawn in each
    # bootstrap iteration over tasks. The human split-half is then a fair noise ceiling.
    hp_ = E[(E.who == "Human") & (~E.absent)].groupby("task").n_fix.apply(list).reindex(pres.index)

    def halves():
        a_, b_ = [], []
        for L in hp_:
            L = rng.permutation(L); a_.append(np.median(L[: len(L) // 2])); b_.append(np.median(L[len(L) // 2:]))
        return np.array(a_), np.array(b_)

    def boot_half(pred, B=1000):
        vals = []
        for _ in range(B):
            ix = rng.integers(0, len(pres), len(pres)); h1, h2 = halves()
            x = h2 if pred is None else np.asarray(pred, float)
            vals.append(spearman(x[ix], h1[ix]))
        vals = [v for v in vals if not np.isnan(v)]
        if not vals:
            return dict(rho=None, ci=[None, None])
        return dict(rho=r3(np.mean(vals)), ci=[r3(np.percentile(vals, 2.5)), r3(np.percentile(vals, 97.5))])

    effort = {ag: dict(**boot_half(pres[ag].to_numpy()), rho_vs_all=r3(spearman(pres[ag], pres["Human"])),
                       median_fix=r3(pres[ag].median())) for ag in AGENTS}
    effort["human_split_half"] = dict(**boot_half(None), median_fix=r3(pres["Human"].median()))
    effort["clutter_baseline"] = boot_half(pres["blocks"].to_numpy())
    if meta_dg:   # salient targets should be found faster: predict effort with minus the target's DeepGaze salience
        effort["deepgaze_baseline"] = boot_half(-pres.index.map(lambda k: meta_dg.get(k, np.nan)).to_numpy(float))

    # ------------------------------------------------ 3. spatial
    def msum(col):
        return dict(mean=r3(S[col].mean()), ci=[r3(v) for v in boot_ci(lambda ix: S[col].iloc[ix].mean(), len(S))]) if col in S else None
    spatial_sum = {name: {m: msum(f"{name}_{m}") for m in ("nss", "cc", "sim")}
                   for name in AGENTS + ["center_prior", "saliency", "deepgaze", "human"]}
    scan = {k: msum(f"{k}_dtw") for k in ["human"] + FOVEATED}

    # ------------------------------------------------ 4. classic search effects
    def ratio(g):
        return r3(g[g.absent].n_fix.median() / g[~g.absent].n_fix.median())
    effects = {}
    for who, g in E.groupby("who"):
        p = g[~g.absent]
        effects[who] = dict(absent_present_ratio=ratio(g),
                            cue={c: r3(p[p.cue == c].n_fix.median()) for c in ["i", "t", "tc"]},
                            clutter_rho=r3(spearman(pres["blocks"], pres[who])) if who in pres else None)
    # full-dataset human reference for the effects (all 10k trials)
    allh = pd.read_csv(PROCESSED / "human_trials_all.csv")
    effects["Human_full_dataset"] = dict(
        absent_present_ratio=r3(allh[allh.absent].n_fix.median() / allh[~allh.absent].n_fix.median()),
        cue={c: r3(allh[(~allh.absent) & (allh.cue == c)].n_fix.median()) for c in ["i", "t", "tc"]}, n_trials=int(len(allh)))

    # ------------------------------------------------ 5. patience on target-absent trials
    ab = E[E.absent]
    patience = {who: dict(median=r3(g.n_fix.median()), q=[r3(v) for v in g.n_fix.quantile([.1, .25, .75, .9])],
                          hist=np.histogram(g.n_fix.clip(upper=MAX_STEPS), bins=np.arange(0, MAX_STEPS + 6, 5))[0].tolist(),
                          timeouts=r3((g.n_fix >= MAX_STEPS).mean()))
                for who, g in ab.groupby("who")}
    patience["bins"] = np.arange(0, MAX_STEPS + 6, 5).tolist()

    # ------------------------------------------------ 6. homogeneity: run-to-run vs person-to-person variability
    def cv(s):
        v = s.to_numpy(float)
        return v.std() / v.mean() if len(v) > 1 and v.mean() > 0 else np.nan
    # matched sample size: every group is scored on random subsets of 3 trials per task (agents have 3 runs,
    # tasks have ~6 participants), so small-sample bias in the SD does not favour either side
    def sub3(g, f, reps=20):
        vals = []
        for _, s in g.groupby("task"):
            if len(s) < 3:
                continue
            vals.append(np.nanmean([f(s.iloc[rng.choice(len(s), 3, replace=False)]) for _ in range(reps if len(s) > 3 else 1)]))
        return r3(np.nanmean(vals))
    homog = {who: dict(cv_nfix=sub3(g, lambda s: cv(s.n_fix)),
                       outcome_agreement=sub3(g, lambda s: s.outcome.value_counts(normalize=True).iloc[0]))
             for who, g in E.groupby("who")}

    # outcome mix: total-variation distance between each agent's outcome distribution and the humans'
    def tvd(a_, b_):
        k = set(a_) | set(b_)
        return r3(0.5 * sum(abs(a_.get(x, 0) - b_.get(x, 0)) for x in k))
    mix = {}
    for who, g in E.groupby("who"):
        d = {}
        for ab_, gg in g.groupby("absent"):
            hh = E[(E.who == "Human") & (E.absent == ab_)]
            d["absent" if ab_ else "present"] = tvd(gg.outcome.value_counts(normalize=True).to_dict(),
                                                    hh.outcome.value_counts(normalize=True).to_dict())
        mix[who] = d

    # persona compliance (agent E): does the participant's measured patience predict E's own stopping point?
    eab = E[(E.who == "E") & E.absent & E.patience.notna()] if "patience" in E else E.iloc[:0]
    persona_check = dict(rho_patience_vs_fixations=r3(spearman(eab.patience, eab.n_fix)), n=int(len(eab)))

    # ------------------------------------------------ per-task summaries + highlights for the demo
    task_list = []
    for tid, t in tasks.items():
        ex = export[tid]
        summ = {"Human": dict(nfix=r3(per_task.loc[tid, "Human"]), acc=r3(np.mean([h["outcome"] in ("hit", "correct_reject") for h in ex["human"]])))}
        for ag in AGENTS:
            L = ex["agents"][ag]
            summ[ag] = dict(nfix=r3(per_task.loc[tid, ag]), acc=r3(np.mean([e["outcome"] in ("hit", "correct_reject") for e in L])))
        task_list.append(dict(task_id=tid, img=t["img"], category=t["category"], absent=t["absent"], W=t["W"], H=t["H"],
                              target_box=t["target_box"], cue_text=t["cue_text"], cue_color=t["cue_color"],
                              cue_resampled=t["cue_resampled"], summary=summ, spatial=ex["spatial"]))
        (WEB_DATA / "episodes" / f"{tid}.json").write_text(json.dumps(ex, separators=(",", ":")))

    def pick(key, filt=lambda x: True, n=3):
        c = [x for x in task_list if filt(x)]
        return [x["task_id"] for x in sorted(c, key=key)[:n]]
    S_ = lambda x, k, f: x["summary"][k][f]
    highlights = {
        "superhuman": pick(lambda x: -(S_(x, "Human", "nfix") or 0), lambda x: not x["absent"] and S_(x, "A", "acc") == 1),
        "memory_matters": pick(lambda x: -((S_(x, "B", "nfix") or 0) - (S_(x, "C", "nfix") or 0)), lambda x: not x["absent"]),
        # C reads the blurred periphery and finishes far too early; with crowding, E searches as long as people do
        "crowding": pick(lambda x: abs((S_(x, "E", "nfix") or 0) - (S_(x, "Human", "nfix") or 0)) - (S_(x, "E", "acc") or 0),
                         lambda x: not x["absent"] and (S_(x, "C", "nfix") or 0) <= 0.5 * (S_(x, "Human", "nfix") or 0)
                         and (S_(x, "Human", "nfix") or 0) >= 6),
        "patience": pick(lambda x: abs((S_(x, "E", "nfix") or 0) - (S_(x, "Human", "nfix") or 0)) - (S_(x, "E", "acc") or 0),
                         lambda x: x["absent"]),
        "agent_fails": pick(lambda x: (S_(x, "E", "acc") or 0) - (S_(x, "Human", "acc") or 0), lambda x: not x["absent"]),
    }

    cost = {"input_tokens": 0, "output_tokens": 0, "calls": 0}
    for f in glob.glob(str(RUNS / a.tag / "*" / "*.json")):
        for s in json.loads(pathlib.Path(f).read_text())["steps"]:
            cost["input_tokens"] += s["in_tok"]; cost["output_tokens"] += s["out_tok"]; cost["calls"] += 1
    cost["usd"] = round(cost["input_tokens"] / 1e6 * 0.10 + cost["output_tokens"] / 1e6 * 0.50, 2)
    dates = sorted(e["recorded_at"] for t in export.values() for L in t["agents"].values() for e in L)

    results = dict(
        provenance=dict(model=MODEL, effort="low", tag=a.tag, recorded_from=dates[0], recorded_to=dates[-1], cost=cost,
                        dataset="VSGUI10K (Putkonen et al., IJHCS 2025), CC BY 4.0", n_tasks=len(tasks),
                        n_human_trials=int((E.who == "Human").sum()), n_agent_episodes=int((E.who != "Human").sum()),
                        fovea_deg=FOVEA_DEG, periphery_slope=PERIPHERY_SLOPE, crowding=CROWDING, landing_sd=LANDING_SD,
                        max_steps=MAX_STEPS, px_per_deg=round(PX_PER_DEG, 1),
                        notes=["All numbers come from recorded runs on held-out eval tasks; nothing is simulated or illustrative.",
                               "Two perception parameters were tuned, each on separate dev images: blur slope (B, C) and crowding strength (D, E).",
                               "Agent E's personas come from the 84 participants' habits measured only on trials whose image is not in the eval set.",
                               "Target-absent cues were re-drawn following the authors' procedure (the public release omits them); "
                               "they may resemble on-screen elements less than the original cues, which could flatter agents' correct rejections.",
                               "Effort fidelity correlates each predictor with the median of a random half (3) of the participants, "
                               "so the human split-half is a like-for-like noise ceiling."]),
        accuracy=acc, effort=effort, spatial=spatial_sum, scanpath=scan, effects=effects, patience=patience,
        homogeneity=homog, outcome_mix_tvd=mix, persona_check=persona_check, highlights=highlights,
        scatter=[dict(task=k, absent=bool(r.absent), human=r3(r.Human), **{ag: r3(r[ag]) for ag in AGENTS})
                 for k, r in per_task.iterrows()])
    (WEB_DATA / "results.json").write_text(json.dumps(results, indent=1))
    (WEB_DATA / "tasks.json").write_text(json.dumps(task_list, separators=(",", ":")))
    print(json.dumps({k: results[k] for k in ["accuracy", "effort", "effects", "homogeneity"]}, indent=1))
    print("spatial:", json.dumps(spatial_sum)); print("scanpath:", json.dumps(scan))
    print("patience:", {k: v for k, v in patience.items() if k != "bins"})
    print("highlights:", highlights); print("cost:", cost)
    print("outcome mix TVD:", mix); print("persona check:", persona_check)
    red = redesign(tasks, eps, human)
    if red:
        results["redesign"] = red["summary"]
        (WEB_DATA / "results.json").write_text(json.dumps(results, indent=1))
        print("redesign:", json.dumps(red["summary"], indent=1))


def redesign(tasks, eps_main, human, n_show=8):
    """Use case: the same agents on edited screens (pipeline/redesign.py). Humans never saw the edits: predictions only.
    Paired by task and run (same cue), so each comparison holds everything but the edit constant."""
    from scipy.stats import wilcoxon, binomtest
    rt = {t["task_id"]: t for t in json.loads((PROCESSED / "tasks_redesign.json").read_text())}
    red = defaultdict(lambda: defaultdict(dict))          # base task -> variant -> agent -> {run: episode}
    for f in glob.glob(str(RUNS / "redesign" / "*" / "*.json")):
        e = json.loads(pathlib.Path(f).read_text())
        t = rt[e["task_id"]]
        red[t["base_task"]][t["variant"]].setdefault(e["agent"], {})[e["run"]] = e
    if not red:
        return None
    rows, per_task = [], []
    for base, V in red.items():
        if base not in tasks:
            continue
        t = tasks[base]
        V["orig"] = {ag: {e["run"]: e for e in eps_main[base][ag]} for ag in ("A", "E")}
        rec = dict(task=base, human=float(np.median([h["n_fix"] for h in human[base]])))
        for v in ("orig", "hl", "decoy"):
            for ag in ("A", "E"):
                L = V.get(v, {}).get(ag, {})
                tt = t if v == "orig" else rt[f"{base}__{v}"]
                for run, e in L.items():
                    oc = outcome(t, e["decision"], *e["answer"])
                    rows.append(dict(task=base, variant=v, agent=ag, run=run, n_fix=len(e["steps"]), hit=oc == "hit"))
                rec[f"{ag}_{v}"] = float(np.median([len(e["steps"]) for e in L.values()])) if L else np.nan
            dg = deepgaze(t["img"] if v == "orig" else rt[f"{base}__{v}"]["img"], t)
            rec[f"sal_{v}"] = target_salience(dg, t["target_box"], t["W"]) if dg is not None else np.nan
            if v == "decoy" and dg is not None:
                rec["sal_decoy_box"] = target_salience(dg, rt[f"{base}__decoy"]["edit_box"], t["W"])
        per_task.append(rec)
    R, P = pd.DataFrame(rows), pd.DataFrame(per_task).set_index("task")
    complete = P.dropna(subset=["E_orig", "E_hl", "E_decoy"])

    def paired(ag, v):
        d = (complete[f"{ag}_{v}"] - complete[f"{ag}_orig"]).to_numpy()
        nz = d[d != 0]
        p = float(wilcoxon(nz).pvalue) if len(nz) >= 5 else None
        return dict(median_orig=r3(complete[f"{ag}_orig"].median()), median_edit=r3(complete[f"{ag}_{v}"].median()),
                    mean_change_pct=r3(100 * (complete[f"{ag}_{v}"].mean() / complete[f"{ag}_orig"].mean() - 1)),
                    median_change_pct=r3(100 * float(np.median(complete[f"{ag}_{v}"] / complete[f"{ag}_orig"] - 1))),
                    share_faster=r3((d < 0).mean()), share_slower=r3((d > 0).mean()), wilcoxon_p=r3(p) if p is not None else None)
    hit = {f"{ag}_{v}": r3(g.hit.mean()) for (ag, v), g in R.groupby(["agent", "variant"])}

    def pairs(ag, v):
        """Run-level pairs (same task, cue, persona and noise seed; only the image differs)."""
        o = R[(R.agent == ag) & (R.variant == "orig")].set_index(["task", "run"])
        e = R[(R.agent == ag) & (R.variant == v)].set_index(["task", "run"])
        j = o.join(e, lsuffix="_o", rsuffix="_e", how="inner")
        if j.empty:
            return None
        lr = np.log(j.n_fix_e / j.n_fix_o)
        nz = lr[lr != 0]
        gain, loss = int((j.hit_e & ~j.hit_o).sum()), int((~j.hit_e & j.hit_o).sum())
        return dict(n_pairs=int(len(j)), geo_mean_change_pct=r3(100 * (np.exp(lr.mean()) - 1)),
                    share_faster=r3((lr < 0).mean()), share_slower=r3((lr > 0).mean()),
                    wilcoxon_p=r3(float(wilcoxon(nz).pvalue)) if len(nz) >= 5 else None,
                    hits_gained=gain, hits_lost=loss,
                    hits_p=r3(binomtest(gain, gain + loss).pvalue) if gain + loss else None)
    summary = dict(n_tasks=int(len(complete)), runs_per_variant=3, hit_rate=hit,
                   E={v: paired("E", v) for v in ("hl", "decoy")}, A={v: paired("A", v) for v in ("hl", "decoy")},
                   E_pairs={v: pairs("E", v) for v in ("hl", "decoy")},
                   deepgaze_target_salience={v: r3(complete[f"sal_{v}"].median()) for v in ("orig", "hl", "decoy")},
                   deepgaze_decoy_salience=r3(complete["sal_decoy_box"].median()) if "sal_decoy_box" in complete else None,
                   human_orig_median=r3(complete.human.median()),
                   note="Edited screens were never shown to people: these are model predictions, not measurements.")
    # showcase: the screens people found hardest (chosen from human data only, not from agent results)
    show = complete.human.sort_values(ascending=False).index[:n_show].tolist()
    out = []
    for base in show:
        t = tasks[base]
        ver = {}
        for v in ("orig", "hl", "decoy"):
            name = t["img"] if v == "orig" else rt[f"{base}__{v}"]["img"]
            cv2.imwrite(str(WEB_DATA / "img" / f"{name}.jpg"), cv2.imread(str(PROCESSED / "img" / f"{name}.png")),
                        [cv2.IMWRITE_JPEG_QUALITY, 88])
            ver[v] = dict(img=name, edit_box=None if v == "orig" else rt[f"{base}__{v}"]["edit_box"],
                          E=[dict(run=e["run"], cue=e["cue"], fixations=e["fixations"], decision=e["decision"], answer=e["answer"],
                                  outcome=outcome(t, e["decision"], *e["answer"]), n=len(e["steps"]), persona=e.get("persona"))
                             for _, e in sorted(red[base][v]["E"].items())] if v != "orig" else
                            [dict(run=e["run"], cue=e["cue"], fixations=e["fixations"], decision=e["decision"], answer=e["answer"],
                                  outcome=outcome(t, e["decision"], *e["answer"]), n=len(e["steps"]), persona=e.get("persona"))
                             for e in sorted(eps_main[base]["E"], key=lambda e: e["run"])],
                          A_nfix=r3(P.loc[base, f"A_{v}"]), E_nfix=r3(P.loc[base, f"E_{v}"]), salience=r3(P.loc[base, f"sal_{v}"]))
        out.append(dict(task_id=base, W=t["W"], H=t["H"], target_box=t["target_box"], cue_text=t["cue_text"],
                        category=t["category"], human_nfix=r3(P.loc[base, "human"]), versions=ver))
    (WEB_DATA / "redesign.json").write_text(json.dumps(dict(summary=summary, showcase=out), separators=(",", ":")))
    return dict(summary=summary)


if __name__ == "__main__":
    main()
