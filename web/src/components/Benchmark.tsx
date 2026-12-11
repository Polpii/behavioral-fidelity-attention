import { useState } from "react";
import { COLORS } from "./Stage";
import { AGENT_INFO } from "../types";

const AG = ["A", "B", "C", "D", "E"] as const;
const f2 = (v: number | null | undefined, d = 2) => (v == null || Number.isNaN(v) ? "–" : v.toFixed(d));
const pct = (v: number | null | undefined) => (v == null ? "–" : `${Math.round(v * 100)}%`);

type Tip = { x: number; y: number; html: string } | null;
function TipBox({ tip }: { tip: Tip }) {
  if (!tip) return null;
  return <div className="tip" style={{ left: tip.x, top: tip.y }} dangerouslySetInnerHTML={{ __html: tip.html }} />;
}

export function Benchmark({ R, onOpen }: { R: any; onOpen: (task: string) => void }) {
  const p = R.provenance;
  return (
    <div className="bench">
      <section className="tiles">
        <Tile label="Humans" value={f2(R.effort.human_split_half.median_fix, 0)} unit="fixations" color={COLORS.Human}
          foot={`find ${pct(R.accuracy.Human.hit)} of targets`} />
        {AG.map((a) => (
          <Tile key={a} label={`${a} · ${AGENT_INFO[a].name}`} value={f2(R.effort[a].median_fix, 0)} unit="fixations" color={COLORS[a]}
            foot={`find ${pct(R.accuracy[a].hit)} of targets`} />
        ))}
        <div className="tiles-cap">Median fixations to finish a target-present search · {p.n_tasks} held-out tasks</div>
      </section>

      <section className="card wide">
        <h3>Fidelity scorecard: which agent behaves most like people?</h3>
        <p className="card-sub">Each row is one behaviour measured on the same {p.n_tasks} held-out tasks. The agent closest to humans on each row is marked. No single agent wins everywhere.</p>
        <Scorecard R={R} />
      </section>

      <div className="charts">
        <Card title="Do agents struggle where humans struggle?" sub="Spearman ρ across target-present tasks: each predictor vs the median of 3 random participants (like-for-like with the human split-half). 95% bootstrap CI">
          <Forest rows={[
            { label: "Human vs human (split-half)", v: R.effort.human_split_half.rho, ci: R.effort.human_split_half.ci, color: COLORS.Human, ref: true },
            { label: "Clutter metric only (AIM blocks)", v: R.effort.clutter_baseline.rho, ci: R.effort.clutter_baseline.ci, color: "#8a8a8a", ref: true },
            ...(R.effort.deepgaze_baseline ? [{ label: "DeepGaze IIE (target salience)", v: R.effort.deepgaze_baseline.rho, ci: R.effort.deepgaze_baseline.ci, color: "#8a8a8a", ref: true }] : []),
            ...AG.map((a) => ({ label: `${a} · ${AGENT_INFO[a].name}`, v: R.effort[a].rho, ci: R.effort[a].ci, color: COLORS[a],
              note: a === "A" && R.effort[a].rho == null ? "always 1 look: no variance to correlate" : undefined })),
          ]} domain={[-0.4, 1]} />
        </Card>

        <Card title="Search effort, task by task" sub="Median fixations per task, log scales. Dots on the diagonal = human-like effort. Click a dot to replay it.">
          <ScatterSM data={R.scatter} onOpen={onOpen} />
        </Card>

        <Card title="Where do they look?" sub="Correlation (CC) of agent fixation maps with human maps; human split-half = noise ceiling">
          <Forest rows={[
            { label: "Human vs human (split-half)", v: R.spatial.human.cc.mean, ci: R.spatial.human.cc.ci, color: COLORS.Human, ref: true },
            ...AG.map((a) => ({ label: `${a} · ${AGENT_INFO[a].name}`, v: R.spatial[a].cc.mean, ci: R.spatial[a].cc.ci, color: COLORS[a] })),
            { label: "Centre / layout prior (dev humans)", v: R.spatial.center_prior.cc.mean, ci: R.spatial.center_prior.cc.ci, color: "#8a8a8a", ref: true },
            { label: "Bottom-up saliency (spectral residual)", v: R.spatial.saliency.cc.mean, ci: R.spatial.saliency.cc.ci, color: "#8a8a8a", ref: true },
            ...(R.spatial.deepgaze?.cc ? [{ label: "Saliency model (DeepGaze IIE)", v: R.spatial.deepgaze.cc.mean, ci: R.spatial.deepgaze.cc.ci, color: "#8a8a8a", ref: true }] : []),
          ]} domain={[0, 1]} />
          <div className="fine">Scanpath distance (DTW, °, lower = closer): humans {f2(R.scanpath.human?.mean, 1)}{["B", "C", "D", "E"].map((a) => ` · ${a} ${f2(R.scanpath[a]?.mean, 1)}`).join("")}.
            NSS: humans {f2(R.spatial.human.nss.mean)}{AG.map((a) => ` · ${a} ${f2(R.spatial[a]?.nss?.mean)}`).join("")}{R.spatial.deepgaze?.nss ? ` · DeepGaze ${f2(R.spatial.deepgaze.nss.mean)}` : ""}.</div>
        </Card>

        <Card title="Patience: when the target is not there" sub={`Fixations before giving up on target-absent trials (budget ${p.max_steps})`}>
          <Patience P={R.patience} />
        </Card>

        <Card title="Classic visual-search effects" sub="Do agents reproduce what humans do? Human reference from all 10k VSGUI10K trials">
          <Effects E={R.effects} />
        </Card>

        <Card title="Too homogeneous?" sub="Variability of effort across runs (agents) vs across people (humans), same tasks and cue mix">
          <Homog H={R.homogeneity} acc={R.accuracy} mix={R.outcome_mix_tvd} />
        </Card>
      </div>
    </div>
  );
}

function Scorecard({ R }: { R: any }) {
  const cols = ["Human", ...AG];
  // [label, value getter, display, distance to the human value (smaller = closer)]
  const lg = (a: number, b: number) => Math.abs(Math.log(Math.max(a, 1e-3) / Math.max(b, 1e-3)));
  const TAG: Record<string, string> = {
    "Effort to find a target (median fixations)": "tuned: blur and crowding strength chosen on dev screens to match this",
    "Patience when absent (median fixations)": "built in for E: each run is told one participant's patience",
  };
  const rows: [string, (w: string) => number | null | undefined, (v: number) => string, (a: number, h: number) => number][] = [
    ["Effort to find a target (median fixations)", (w) => w === "Human" ? R.effort.human_split_half.median_fix : R.effort[w]?.median_fix, (v) => f2(v, 1), lg],
    ["Struggles where people struggle (ρ)", (w) => w === "Human" ? R.effort.human_split_half.rho : R.effort[w]?.rho, (v) => f2(v), (a, h) => Math.abs(a - h)],
    ["Absent vs present search time", (w) => R.effects[w]?.absent_present_ratio, (v) => `${f2(v, 1)}×`, lg],
    ["Image cue vs text cue (fixations)", (w) => R.effects[w]?.cue?.t == null ? null : R.effects[w].cue.i / R.effects[w].cue.t, (v) => `${f2(v, 2)}`, lg],
    ["Patience when absent (median fixations)", (w) => R.patience[w]?.median, (v) => f2(v, 0), lg],
    ["Variability across runs / people (CV)", (w) => R.homogeneity[w]?.cv_nfix, (v) => f2(v), (a, h) => Math.abs(a - h)],
    ["Finds the target (target present)", (w) => R.accuracy[w]?.hit, (v) => pct(v), (a, h) => Math.abs(a - h)],
    ["Says 'there' when it is absent (false alarm)", (w) => R.accuracy[w]?.false_alarm, (v) => pct(v), (a, h) => Math.abs(a - h)],
    ["Looks where people look (map CC)", (w) => w === "Human" ? R.spatial.human.cc.mean : R.spatial[w]?.cc?.mean, (v) => f2(v), (a, h) => Math.abs(a - h)],
  ];
  return (
    <div className="scorecard-wrap">
      <table className="effects scorecard">
        <thead><tr><th />{cols.map((c) => <th key={c} style={{ color: c === "Human" ? undefined : COLORS[c] }}>{c === "Human" ? "Humans" : `${c} · ${AGENT_INFO[c as "A"].name}`}</th>)}</tr></thead>
        <tbody>{rows.map(([label, get, fmt, dist]) => {
          const h = get("Human");
          const ds = AG.map((a) => { const v = get(a); return v == null || h == null ? Infinity : dist(v, h); });
          const best = Math.min(...ds);
          return (
            <tr key={label}><td>{label}<span className={`tag ${TAG[label] ? "tuned" : ""}`}>{TAG[label] ?? "not tuned: emerged"}</span></td>{cols.map((c, i) => {
              const v = get(c);
              const win = i > 0 && ds[i - 1] === best && best !== Infinity;
              return <td key={c} className={win ? "best" : c === "Human" ? "ref" : ""}>{v == null ? "–" : fmt(v)}{win && <span className="yes"> ●</span>}</td>;
            })}</tr>);
        })}</tbody>
      </table>
      <div className="fine">● = closest to humans on that row (ties all marked). "Image vs text cue" is the ratio of median fixations; below 1 means the image cue is faster, as for people. Human ρ is the split-half noise ceiling; human CC is split-half.</div>
    </div>
  );
}

function Tile({ label, value, unit, color, foot }: { label: string; value: string; unit: string; color: string; foot: string }) {
  return (
    <div className="tile" style={{ ["--c" as any]: color }}>
      <div className="eyebrow"><span className="dot" />{label}</div>
      <div className="hero-num">{value}<span>{unit}</span></div>
      <div className="sub">{foot}</div>
    </div>
  );
}

function Card({ title, sub, children }: { title: string; sub: string; children: any }) {
  return <section className="card"><h3>{title}</h3><p className="card-sub">{sub}</p>{children}</section>;
}

type Row = { label: string; v: number | null; ci?: (number | null)[]; color: string; ref?: boolean; note?: string };
function Forest({ rows, domain }: { rows: Row[]; domain: [number, number] }) {
  const [tip, setTip] = useState<Tip>(null);
  const W = 560, L = 230, rowH = 34, H = rows.length * rowH + 28;
  const x = (v: number) => L + ((v - domain[0]) / (domain[1] - domain[0])) * (W - L - 20);
  const ticks = [domain[0], (domain[0] + domain[1]) / 2, domain[1]].concat(domain[0] < 0 ? [0] : []);
  return (
    <div className="chart" onMouseLeave={() => setTip(null)}>
      <svg viewBox={`0 0 ${W} ${H}`} className="svgc">
        {ticks.map((t) => <g key={t}><line x1={x(t)} x2={x(t)} y1={4} y2={H - 22} className={t === 0 ? "axis" : "grid"} />
          <text x={x(t)} y={H - 6} className="tick" textAnchor="middle">{t.toFixed(1)}</text></g>)}
        {rows.map((r, i) => {
          const y = 18 + i * rowH;
          return (
            <g key={r.label} onMouseMove={(e) => setTip({ x: e.nativeEvent.offsetX + 12, y: e.nativeEvent.offsetY - 10,
              html: `<b>${r.label}</b><br/>${r.v == null ? "n/a" : r.v.toFixed(3)}${r.ci ? ` [${f2(r.ci[0])}, ${f2(r.ci[1])}]` : ""}` })}>
              <rect x={0} y={y - rowH / 2} width={W} height={rowH} fill="transparent" />
              <text x={L - 12} y={y + 4} className={`lbl ${r.ref ? "muted" : ""}`} textAnchor="end">{r.label}</text>
              {r.v == null ? <text x={x(domain[0]) + 6} y={y + 4} className="lbl muted">{r.note ?? "n/a"}</text> : <>
                {r.ci && r.ci[0] != null && <line x1={x(r.ci[0]!)} x2={x(r.ci[1]!)} y1={y} y2={y} stroke={r.color} strokeWidth={2} strokeOpacity={0.7} />}
                <circle cx={x(r.v)} cy={y} r={r.ref ? 5 : 7} fill={r.ref ? "none" : r.color} stroke={r.color} strokeWidth={2} />
                <text x={x(r.v)} y={y - 11} className="val" textAnchor="middle">{r.v.toFixed(2)}</text>
              </>}
            </g>
          );
        })}
      </svg>
      <TipBox tip={tip} />
    </div>
  );
}

function ScatterSM({ data, onOpen }: { data: any[]; onOpen: (t: string) => void }) {
  const [tip, setTip] = useState<Tip>(null);
  const S = 200, pad = 30, lo = Math.log(1), hi = Math.log(80);
  const sc = (v: number) => pad + ((Math.log(Math.max(v, 1)) - lo) / (hi - lo)) * (S - pad - 8);
  const ticks = [1, 3, 10, 30];
  return (
    <div className="chart sm3" onMouseLeave={() => setTip(null)}>
      {AG.map((a) => (
        <div key={a} className="sm">
          <div className="sm-title"><span className="dot" style={{ background: COLORS[a] }} />{a} · {AGENT_INFO[a].name}</div>
          <svg viewBox={`0 0 ${S} ${S}`} className="svgc">
            {ticks.map((t) => <g key={t}>
              <line x1={sc(t)} x2={sc(t)} y1={8} y2={S - pad} className="grid" /><line x1={pad} x2={S - 8} y1={S - sc(t)} y2={S - sc(t)} className="grid" />
              <text x={sc(t)} y={S - pad + 12} className="tick" textAnchor="middle">{t}</text>
              <text x={pad - 4} y={S - sc(t) + 3} className="tick" textAnchor="end">{t}</text></g>)}
            <line x1={sc(1)} y1={S - sc(1)} x2={sc(80)} y2={S - sc(80)} className="diag" />
            {data.filter((d) => d[a] != null && d.human != null).map((d) => (
              <circle key={d.task} cx={sc(d.human)} cy={S - sc(d[a])} r={4.2} fill={d.absent ? "none" : COLORS[a]} fillOpacity={0.8}
                stroke={COLORS[a]} strokeWidth={1.5} style={{ cursor: "pointer" }} onClick={() => onOpen(d.task)}
                onMouseMove={(e) => setTip({ x: e.nativeEvent.offsetX + 12, y: e.nativeEvent.offsetY - 10,
                  html: `<b>${d.task.split("_")[0]}</b> ${d.absent ? "(target absent)" : ""}<br/>humans ${d.human} · agent ${a} ${d[a]} fixations` })} />
            ))}
            <text x={S / 2 + 10} y={S - 2} className="axis-t" textAnchor="middle">humans</text>
          </svg>
        </div>
      ))}
      <div className="fine">Filled = target present · ring = target absent · y = agent fixations</div>
      <TipBox tip={tip} />
    </div>
  );
}

function Patience({ P }: { P: any }) {
  const [tip, setTip] = useState<Tip>(null);
  const bins: number[] = P.bins;
  const whos = ["Human", "B", "C", "D", "E"].filter((w) => P[w]);
  const W = 180, H = 110;
  return (
    <div className="chart sm3" onMouseLeave={() => setTip(null)}>
      {whos.map((w) => {
        const h: number[] = P[w].hist, tot = h.reduce((s, v) => s + v, 0) || 1, mx = Math.max(...h.map((v) => v / tot), 0.01);
        const bw = (W - 10) / h.length;
        return (
          <div key={w} className="sm">
            <div className="sm-title"><span className="dot" style={{ background: COLORS[w] }} />{w === "Human" ? "Humans" : `${w} · ${AGENT_INFO[w as "B"].name}`}</div>
            <svg viewBox={`0 0 ${W} ${H + 18}`} className="svgc">
              <line x1={5} x2={W - 5} y1={H} y2={H} className="axis" />
              {h.map((v, i) => {
                const bh = (v / tot / mx) * (H - 10);
                return <rect key={i} x={5 + i * bw + 1} y={H - bh} width={bw - 2} height={bh} rx={2} fill={COLORS[w]} fillOpacity={0.85}
                  onMouseMove={(e) => setTip({ x: e.nativeEvent.offsetX + 12, y: e.nativeEvent.offsetY - 10,
                    html: `${bins[i]}–${bins[i + 1] - 1} fixations<br/>${Math.round((100 * v) / tot)}% of trials` })} />;
              })}
              {[0, 35, 70].map((t) => <text key={t} x={5 + (t / bins[bins.length - 1]) * (W - 10)} y={H + 13} className="tick" textAnchor="middle">{t}</text>)}
            </svg>
            <div className="sm-foot">median {f2(P[w].median, 0)} · {pct(P[w].timeouts)} hit the budget</div>
          </div>
        );
      })}
      <TipBox tip={tip} />
    </div>
  );
}

function Effects({ E }: { E: any }) {
  const cols = ["Human_full_dataset", "Human", "A", "B", "C", "D", "E"];
  const head = ["Humans (all 10k)", "Humans (these tasks)", "A", "B", "C", "D", "E"];
  // [name, value formatter, direction of the effect (true / false / null = not measurable)]
  const rows: [string, (e: any) => string, (e: any) => boolean | null][] = [
    ["Absent trials take longer", (e) => `${f2(e?.absent_present_ratio, 1)}×`, (e) => e?.absent_present_ratio == null ? null : e.absent_present_ratio > 1.5],
    ["Image cue faster than text", (e) => `${f2(e?.cue?.i, 0)} vs ${f2(e?.cue?.t, 0)}`, (e) => e?.cue?.i == null || e?.cue?.t == null ? null : e.cue.i < e.cue.t],
    ["Colour helps a text cue", (e) => `${f2(e?.cue?.tc, 0)} vs ${f2(e?.cue?.t, 0)}`, (e) => e?.cue?.tc == null || e?.cue?.t == null ? null : e.cue.tc < e.cue.t],
    ["More clutter, more effort (ρ)", (e) => (e?.clutter_rho == null ? "–" : f2(e.clutter_rho)), (e) => e?.clutter_rho == null ? null : e.clutter_rho > 0.1],
  ];
  return (
    <>
      <table className="effects">
        <thead><tr><th />{head.map((h, i) => <th key={h} style={{ color: i > 1 ? COLORS[cols[i]] : undefined }}>{h}</th>)}</tr></thead>
        <tbody>{rows.map(([name, fmt, dir]) => {
          const ref = dir(E.Human_full_dataset) ?? dir(E.Human);
          return (
            <tr key={name}><td>{name}</td>{cols.map((c, i) => {
              const d = dir(E[c]);
              const mark = i < 2 || d == null || ref == null ? null : d === ref;
              return <td key={c}>{fmt(E[c])} {mark == null ? "" : <span className={mark ? "yes" : "no"}>{mark ? "✓" : "✕"}</span>}</td>;
            })}</tr>);
        })}</tbody>
      </table>
      <div className="fine">✓ = same direction as humans · ✕ = differs from humans. Effort in median fixations.</div>
    </>
  );
}

function Homog({ H, acc, mix }: { H: any; acc: any; mix: any }) {
  const whos = ["Human", "A", "B", "C", "D", "E"];
  const mx = Math.max(...whos.map((w) => H[w]?.cv_nfix ?? 0), 0.1);
  return (
    <div className="homog">
      {whos.map((w) => (
        <div key={w} className="hrow">
          <span className="hl"><span className="dot" style={{ background: COLORS[w] }} />{w === "Human" ? "Humans" : `Agent ${w}`}</span>
          <div className="hbar"><div style={{ width: `${((H[w]?.cv_nfix ?? 0) / mx) * 100}%`, background: COLORS[w] }} /></div>
          <span className="hv">CV {f2(H[w]?.cv_nfix)}</span>
          <span className="hv muted">same outcome {pct(H[w]?.outcome_agreement)}</span>
        </div>
      ))}
      <div className="fine">CV = coefficient of variation of fixation counts within a task, every group scored on 3 trials per task (runs for agents, people for humans). Outcome mix gap vs humans (total-variation distance, target present / absent; 0% = identical): {AG.map((a) => `${a} ${pct(mix?.[a]?.present)} / ${pct(mix?.[a]?.absent)}`).join(" · ")}. Correct rejections on absent trials: humans {pct(acc.Human.correct_reject)}{AG.map((a) => `, ${a} ${pct(acc[a]?.correct_reject)}`).join("")}.</div>
    </div>
  );
}
