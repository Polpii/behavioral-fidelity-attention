import { useState } from "react";
import type { EpisodeFile, TaskMeta } from "../types";
import { AGENT_INFO, AGENTS, OUTCOME_LABEL } from "../types";
import { useClock } from "../data";
import { COLORS, Stage } from "./Stage";
import { Cue, pickHuman } from "./Replay";

type Mode = "paths" | "heat" | "diverge";

export function Compare({ task, ep }: { task: TaskMeta; ep: EpisodeFile }) {
  const [mode, setMode] = useState<Mode>("paths");
  const [run, setRun] = useState(0);
  const eps = AGENTS.map((a) => ep.agents[a].find((e) => e.run === run) ?? ep.agents[a][0]);
  const human = pickHuman(ep, eps[1].cue);
  const max = Math.max(human.fix.length, ...eps.map((e) => Math.max(1, e.fixations.length))) + 0.999;
  const clock = useClock(max, 2.3, [task.task_id, run, mode]);
  const t = mode === "paths" ? clock.t : max;
  const sp = task.spatial;
  const wide = task.W / task.H > 1.2;
  const cols = wide ? 3 : 6;
  const rows = wide ? 2 : 1;
  const mh = Math.max(200, (window.innerHeight - 330) / rows - 70);

  return (
    <div className="compare">
      <div className="compare-bar">
        <div className="seg">
          {([["paths", "Scanpaths"], ["heat", "Attention maps"], ["diverge", "Human − agent divergence"]] as [Mode, string][]).map(([m, l]) =>
            <button key={m} className={mode === m ? "on" : ""} onClick={() => setMode(m)}>{l}</button>)}
        </div>
        {mode === "paths" && <button className="ghost" onClick={clock.restart}>↺ replay</button>}
        <label className="ghost">Run <select value={run} onChange={(e) => setRun(+e.target.value)}>
          {[0, 1, 2].map((r) => <option key={r} value={r}>{r + 1}</option>)}</select></label>
        {mode === "diverge" && <span className="div-legend"><i style={{ background: "#eb6263" }} /> humans look, agent doesn't <i style={{ background: "#338ced" }} /> agent looks, humans don't</span>}
        <div className="compare-cue"><Cue task={task} cue={eps[1].cue} src={ep.cue} /></div>
      </div>
      <div className="grid4" style={{ gridTemplateColumns: `repeat(${cols}, 1fr)` }}>
        {mode !== "diverge" && (
          <Cell title="Humans" color={COLORS.Human} sub={`${ep.human.length} participants · median ${task.summary.Human.nfix} fixations`}
            outcome={mode === "paths" && t >= human.fix.length ? human.outcome : undefined}>
            <Stage task={task} t={t} human={mode === "paths" ? human : null} ghosts={mode === "paths" ? ep.human.filter((h) => h !== human) : undefined}
              heat={mode === "heat" ? "H" : null} heats={ep.heat} maxHeight={mh} showTarget={t >= max - 1} />
          </Cell>
        )}
        {AGENTS.map((a, k) => (
          <Cell key={a} title={`${a} · ${AGENT_INFO[a].name}`} color={COLORS[a]}
            sub={mode === "paths" ? `${a === "A" ? 1 : Math.min(Math.floor(t) + 1, eps[k].fixations.length)} fixations` :
              `CC ${fmt(sp[`${a}_cc`])} · NSS ${fmt(sp[`${a}_nss`])}  (humans ${fmt(sp.human_cc)} · ${fmt(sp.human_nss)})`}
            outcome={mode === "paths" && t >= Math.max(1, eps[k].fixations.length) ? eps[k].outcome : undefined}>
            <Stage task={task} t={t} agent={mode === "paths" ? { id: a, ep: eps[k] } : null} foveate={false}
              heat={mode === "heat" ? a : null} heats={ep.heat} diverge={mode === "diverge" ? a : null} maxHeight={mh} showTarget={t >= max - 1} />
          </Cell>
        ))}
      </div>
    </div>
  );
}

const fmt = (v: number | null | undefined) => (v == null ? "–" : v.toFixed(2));

function Cell({ title, color, sub, outcome, children }: { title: string; color: string; sub: string; outcome?: string; children: any }) {
  const good = outcome === "hit" || outcome === "correct_reject";
  return (
    <div className="cell">
      <div className="cell-head">
        <span className="dot" style={{ background: color }} /><b>{title}</b>
        {outcome && <span className={`chip ${good ? "good" : "bad"}`}>{good ? "✓" : "✕"} {OUTCOME_LABEL[outcome]}</span>}
      </div>
      {children}
      <div className="cell-sub">{sub}</div>
    </div>
  );
}
