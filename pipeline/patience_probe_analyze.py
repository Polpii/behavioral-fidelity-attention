"""Analysis of the patience probe, as pre-registered in docs/patience_probe_prereg.md.

Probe 1 (first fixation): per screen, mean distance between first targets asked for at two levels, minus the mean
distance between first targets asked for at the same level; statistic = mean over screens. p value from level labels
permuted within each screen; 95% interval from a bootstrap over screens. Main contrast 10 vs 60, placebo 28 vs 29,
secondary: all four levels.
Probe 2 (compliance): per-screen difference in fixations before "absent" (60 minus 10), Wilcoxon over screens.

Run: python -I pipeline/patience_probe_analyze.py [--tag patience_probe]
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import argparse, glob, itertools, json
from collections import defaultdict
import numpy as np
from config import RUNS

N_PERM = N_BOOT = 10_000
SMALLEST = 75.0   # px, the 2-degree fovea radius


def load(tag, probe):
    return [json.loads(open(f, encoding="utf-8").read()) for f in glob.glob(str(RUNS / tag / probe / "*.json"))]


def level_stat(D, L):
    """between-level minus within-level mean distance for one screen, for each labelling in L (perms x calls x levels).
    between = mean over level pairs of the mean distance between their calls; within = mean over all same-level pairs."""
    n = L[0].sum(0)                                   # calls per level (the same in every permutation)
    S = np.einsum("pia,ij,pjb->pab", L, D, L, optimize=True)
    pairs = list(itertools.combinations(range(len(n)), 2))
    between = np.mean([S[:, i, j] / (n[i] * n[j]) for i, j in pairs], axis=0)
    within = np.einsum("paa->p", S) / 2 / (n * (n - 1) / 2).sum()
    return between - within


def contrast(by_screen, levels, rng):
    obs, perm, within, dropped = [], np.zeros(N_PERM), [], 0
    for calls in by_screen.values():
        use = [c for c in calls if c["patience"] in levels and c["first_decision"] == "fixate"]
        lab = np.array([levels.index(c["patience"]) for c in use], int)
        if len(use) == 0 or np.bincount(lab, minlength=len(levels)).min() < 2:
            dropped += 1
            continue
        P = np.array([c["first_xy"] for c in use], float)
        D = np.hypot(*(P[:, None] - P[None]).transpose(2, 0, 1))
        eye = np.eye(len(levels))
        obs.append(level_stat(D, eye[lab][None])[0])
        shuffled = rng.permuted(np.tile(lab, (N_PERM, 1)), axis=1)
        perm += level_stat(D, eye[shuffled])
        i, j = np.triu_indices(len(lab), 1)
        within += list(D[i, j][lab[i] == lab[j]])
    obs = np.array(obs); perm /= len(obs); stat = float(obs.mean())
    p = float((np.sum(np.abs(perm) >= abs(stat) - 1e-12) + 1) / (N_PERM + 1))
    boots = obs[rng.integers(len(obs), size=(N_BOOT, len(obs)))].mean(1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return dict(levels=levels, screens=len(obs), screens_dropped=dropped, stat_px=round(stat, 1),
                ci95_px=[round(float(lo), 1), round(float(hi), 1)], p_perm=round(p, 4),
                mean_within_px=round(float(np.mean(within)), 1), median_within_px=round(float(np.median(within)), 1))


def probe1(tag, rng):
    rows = load(tag, "first")
    by_screen = defaultdict(list)
    for r in rows:
        by_screen[r["task_id"]].append(r)
    dec = defaultdict(lambda: defaultdict(int))
    for r in rows:
        dec[r["patience"]][r["first_decision"]] += 1
    out = {"episodes": len(rows), "screens": len(by_screen),
           "step1_decisions": {lv: dict(d) for lv, d in sorted(dec.items())}}
    out["main_10_vs_60"] = contrast(by_screen, [10, 60], rng)
    out["placebo_28_vs_29"] = contrast(by_screen, [28, 29], rng)
    out["secondary_all_levels"] = contrast(by_screen, sorted(dec), rng)
    return out


def probe2(tag):
    rows = load(tag, "full")
    if not rows:
        return None
    from scipy.stats import wilcoxon, spearmanr
    per = defaultdict(lambda: defaultdict(list))
    ends = defaultdict(lambda: defaultdict(int))
    for r in rows:
        ends[r["patience"]][r["decision"]] += 1
        if r["decision"] == "absent":
            per[r["task_id"]][r["patience"]].append(r["n_fix"])
    diffs = [np.mean(v[60]) - np.mean(v[10]) for v in per.values() if v[10] and v[60]]
    w = wilcoxon(diffs) if len(diffs) >= 5 and any(diffs) else None
    xs = [(lv, n) for v in per.values() for lv, ns in v.items() for n in ns]
    rho = spearmanr([x[0] for x in xs], [x[1] for x in xs]).correlation if xs else None
    med = {lv: float(np.median([n for v in per.values() for n in v[lv]])) for lv in (10, 60)
           if any(v[lv] for v in per.values())}
    return dict(episodes=len(rows), endings={lv: dict(d) for lv, d in sorted(ends.items())},
                median_fixations_before_absent=med, screens_with_both=len(diffs),
                median_diff_60_minus_10=round(float(np.median(diffs)), 1) if diffs else None,
                wilcoxon_p=round(float(w.pvalue), 5) if w else None,
                spearman_descriptive=round(float(rho), 3) if rho is not None else None)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", default="patience_probe"); a = ap.parse_args()
    rng = np.random.default_rng(20261230)
    res = {"probe1": probe1(a.tag, rng), "probe2": probe2(a.tag), "smallest_shift_px": SMALLEST}
    (RUNS / a.tag / "results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
