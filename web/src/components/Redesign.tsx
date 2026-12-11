import { useState } from "react";
import { useClock, useJSON } from "../data";
import { OUTCOME_LABEL } from "../types";
import { COLORS, Stage } from "./Stage";
import { PersonaCard } from "./Replay";

type V = "orig" | "hl" | "decoy";
const VLABEL: Record<V, [string, string]> = {
  orig: ["Original screen", "as participants saw it"],
  hl: ["Target highlighted", "the usual 'make it stand out' fix"],
  decoy: ["Decoy highlighted", "control: same highlight, wrong place"],
};
const pct = (v: number | null | undefined, sign = true) => (v == null ? "–" : `${sign && v > 0 ? "+" : ""}${Math.round(v)}%`);
const pv = (v: number | null | undefined) => (v == null ? "–" : v < 0.001 ? "< 0.001" : `= ${v}`);
const share = (v: number | null | undefined) => (v == null ? "–" : `${Math.round(v * 100)}%`);

export function Redesign() {
  const D = useJSON<any>("redesign.json");
  const [i, setI] = useState(0);
  const [run, setRun] = useState(0);
  const sc = D?.showcase?.[i];
  const eps = sc ? (["orig", "hl", "decoy"] as V[]).map((v) => sc.versions[v].E.find((e: any) => e.run === run) ?? sc.versions[v].E[0]) : [];
  const max = Math.max(1, ...eps.map((e: any) => e?.fixations.length ?? 1)) + 0.999;
  const clock = useClock(max, 2.3, [i, run]);
  if (!D) return <div className="loading">Loading redesign test…</div>;
  const S = D.summary;
  const P = S.E_pairs;
  const task = (v: V) => ({ task_id: `${sc.task_id}_${v}`, img: sc.versions[v].img, W: sc.W, H: sc.H, target_box: sc.target_box, absent: false } as any);
  const mh = Math.max(240, window.innerHeight - 520);

  return (
    <div className="redesign">
      <section className="red-head">
        <div>
          <div className="eyebrow">Use case · design review before any user test</div>
          <h2>Would highlighting the button help people find it?</h2>
          <p className="card-sub">Each of the {S.n_tasks} target-present test screens was edited twice: the target highlighted, or the same highlight on a decoy.
            The same agents searched every version ({S.runs_per_variant} runs each). Each run of E keeps the same cue and the same simulated participant across versions, so only the image changes. People never saw the edited screens, so these are <b>predictions</b>, not measurements.</p>
        </div>
        <div className="red-tiles">
          <div className="tile" style={{ ["--c" as any]: COLORS.E }}>
            <div className="eyebrow"><span className="dot" />E · human-calibrated agent</div>
            <div className="red-pair">
              <div><div className="hero-num">{pct(P.hl.geo_mean_change_pct)}</div><div className="sub">fixations, target highlighted<br />faster in {share(P.hl.share_faster)} of runs, slower in {share(P.hl.share_slower)}<br />targets found: +{P.hl.hits_gained} / −{P.hl.hits_lost} runs</div></div>
              <div><div className="hero-num">{pct(P.decoy.geo_mean_change_pct)}</div><div className="sub">fixations, decoy highlighted<br />slower in {share(P.decoy.share_slower)} of runs, faster in {share(P.decoy.share_faster)}<br />targets found: +{P.decoy.hits_gained} / −{P.decoy.hits_lost} runs</div></div>
            </div>
          </div>
          <div className="tile" style={{ ["--c" as any]: COLORS.A }}>
            <div className="eyebrow"><span className="dot" />A · full-view agent</div>
            <div className="red-pair">
              <div><div className="hero-num">{pct(S.A.hl.median_change_pct)}</div><div className="sub">target highlighted</div></div>
              <div><div className="hero-num">{pct(S.A.decoy.median_change_pct)}</div><div className="sub">decoy highlighted</div></div>
            </div>
            <div className="sub">Already finds everything in one look: blind to the design change.</div>
          </div>
          <div className="tile" style={{ ["--c" as any]: "#8a8a8a" }}>
            <div className="eyebrow"><span className="dot" />Saliency model (DeepGaze IIE)</div>
            <div className="red-pair">
              <div><div className="hero-num">×{S.deepgaze_target_salience.orig?.toFixed(1)} → ×{S.deepgaze_target_salience.hl?.toFixed(1)}</div><div className="sub">target salience vs screen average</div></div>
            </div>
            <div className="sub">Says where eyes go, not how long the search takes or whether people find the target.</div>
          </div>
        </div>
      </section>

      <section className="red-show">
        <div className="red-bar">
          <span className="eyebrow">Examples: the {D.showcase.length} screens people found hardest</span>
          <div className="thumbs">
            {D.showcase.map((s: any, k: number) => (
              <button key={s.task_id} className={`thumb ${k === i ? "on" : ""}`} onClick={() => setI(k)}>
                <img src={`${import.meta.env.BASE_URL}data/img/${s.versions.orig.img}.jpg`} /><span>{s.category} · “{s.cue_text.slice(0, 14)}”</span>
              </button>
            ))}
          </div>
          <label className="ghost">Run <select value={run} onChange={(e) => setRun(+e.target.value)}>
            {[0, 1, 2].map((r) => <option key={r} value={r}>{r + 1}</option>)}</select></label>
          <button className="ghost" onClick={clock.restart}>↺ replay</button>
        </div>
        <div className="red-target">Find <b>“{sc.cue_text}”</b> · humans needed a median of <b>{sc.human_nfix}</b> fixations on the original</div>
        <div className="red-grid">
          {(["orig", "hl", "decoy"] as V[]).map((v, k) => {
            const e = eps[k];
            const done = clock.t >= Math.max(1, e.fixations.length);
            const good = e.outcome === "hit";
            return (
              <div key={v} className="cell">
                <div className="cell-head"><span className="dot" style={{ background: COLORS.E }} /><b>{VLABEL[v][0]}</b><span className="muted">· {VLABEL[v][1]}</span>
                  {done && <span className={`chip ${good ? "good" : "bad"}`}>{good ? "✓" : "✕"} {OUTCOME_LABEL[e.outcome]}</span>}</div>
                <Stage task={task(v)} t={clock.t} agent={{ id: "E", ep: e }} foveate maxHeight={mh} showTarget={done} />
                <div className="cell-sub">this run {Math.min(Math.floor(clock.t) + 1, e.fixations.length)} fixations · median over 3 runs <b>{sc.versions[v].E_nfix}</b></div>
              </div>
            );
          })}
        </div>
        {eps[0]?.persona && <div className="red-persona"><PersonaCard p={eps[0].persona} /></div>}
        <p className="fine">{S.note} The paired design was adopted after a first, unpaired run of E (personas differed between versions; per-screen p = 0.28), so treat these p-values as exploratory. Examples are the screens with the longest human searches (chosen from human data only); the tiles above summarise all {S.n_tasks} screens. Each run of E is stochastic, so single screens are noisy: read the medians and the totals.
          Statistics on {P.hl.n_pairs} paired runs per edit (geometric mean of the fixation ratio; Wilcoxon signed-rank: highlight p {pv(P.hl.wilcoxon_p)}, decoy p {pv(P.decoy.wilcoxon_p)}; targets found, sign test on discordant pairs: highlight p {pv(P.hl.hits_p)}, decoy p {pv(P.decoy.hits_p)}).</p>
      </section>
    </div>
  );
}
