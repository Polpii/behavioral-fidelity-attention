import { useEffect, useMemo, useState } from "react";
import type { AgentId, EpisodeFile, HumanTrial, TaskMeta } from "../types";
import { AGENT_INFO, AGENTS, CUE_LABEL, OUTCOME_LABEL } from "../types";
import type { Persona } from "../types";
import { useClock } from "../data";
import { COLORS, Stage, gazeAt } from "./Stage";

const MAX_STEPS = 70;

export function pickHuman(ep: EpisodeFile, cue?: string): HumanTrial {
  const same = ep.human.filter((h) => h.cue === cue);
  const pool = (same.length ? same : ep.human).slice().sort((a, b) => a.n_fix - b.n_fix);
  return pool[Math.floor((pool.length - 1) / 2)];
}

export function AgentPicker({ value, onChange }: { value: AgentId; onChange: (a: AgentId) => void }) {
  return (
    <div className="agent-picker">
      {AGENTS.map((a) => (
        <button key={a} className={value === a ? "on" : ""} onClick={() => onChange(a)} style={{ ["--c" as any]: COLORS[a] }}>
          <span className="dot" /> <b>{a}</b> {AGENT_INFO[a].name}
        </button>
      ))}
    </div>
  );
}

export function Cue({ task, cue, src }: { task: TaskMeta; cue: string; src: string }) {
  return (
    <div className="cue">
      <div className="eyebrow">Find this · {CUE_LABEL[cue]}</div>
      {cue === "i" ? <img src={src} /> :
        <div className="cue-text">“{task.cue_text}”{cue === "tc" && <span className="cue-color"> on {task.cue_color}</span>}</div>}
      {task.cue_resampled && <div className="fine">Target-absent trial: cue re-drawn per the authors' procedure.</div>}
    </div>
  );
}

export function Replay({ task, ep, agent, setAgent }: { task: TaskMeta; ep: EpisodeFile; agent: AgentId; setAgent: (a: AgentId) => void }) {
  const [run, setRun] = useState(0);
  const [showHuman, setShowHuman] = useState(true);
  const [speed, setSpeed] = useState(2.3);
  const episode = ep.agents[agent].find((e) => e.run === run) ?? ep.agents[agent][0];
  const human = useMemo(() => pickHuman(ep, episode.cue), [ep, episode.cue]);
  const [hIdx, setHIdx] = useState<string>(human.pid);
  useEffect(() => setHIdx(human.pid), [human.pid]);
  const hTrial = ep.human.find((h) => h.pid === hIdx) ?? human;
  const aLen = agent === "A" ? 1 : episode.fixations.length;
  const max = Math.max(aLen, hTrial.fix.length) + 0.999;
  const clock = useClock(max, speed, [task.task_id, agent, run, hIdx]);
  const { t } = clock;

  const aG = gazeAt(episode.fixations as any, t);
  const step = agent === "A" ? (t >= 1 ? 0 : -1) : aG ? aG.idx : -1;
  const s = step >= 0 ? episode.steps[Math.min(step, episode.steps.length - 1)] : null;
  const aCount = agent === "A" ? (t >= 1 ? 1 : 0) : Math.min(Math.floor(t) + 1, aLen);
  const hCount = Math.min(Math.floor(t) + 1, hTrial.fix.length);
  const aDone = t >= aLen, hDone = t >= hTrial.fix.length;
  const beliefs = episode.steps.slice(0, Math.max(0, step + 1)).map((x) => x.belief_present);

  return (
    <div className="replay">
      <div className="replay-stage">
        <Stage task={task} t={t} agent={{ id: agent, ep: episode }} human={showHuman ? hTrial : null} foveate maxHeight={Math.max(420, window.innerHeight - 400)}
          showTarget={aDone && hDone} />
        <div className="legend-row">
          <span><i style={{ background: COLORS[agent] }} /> Agent {agent} gaze{agent !== "A" && " · ring = sharp 2° fovea, rest is what it sees blurred"}</span>
          {showHuman && <span><i style={{ background: COLORS.Human }} /> Human eye-tracking (participant {hTrial.pid.slice(0, 4)}, dot size = fixation duration)</span>}
          <span><i className="dash" /> True target (shown at the end)</span>
        </div>
      </div>

      <aside className="panel">
        <AgentPicker value={agent} onChange={setAgent} />
        <p className="agent-desc">{AGENT_INFO[agent].desc}</p>
        {episode.persona && <PersonaCard p={episode.persona} />}
        <Cue task={task} cue={episode.cue} src={ep.cue} />

        <div className="duel">
          <Counter who="Human" n={hCount} done={hDone} outcome={hTrial.outcome} sub={hDone ? `${hTrial.time.toFixed(1)} s` : "fixations"} />
          <Counter who={agent} n={aCount} done={aDone} outcome={episode.outcome} sub={agent === "A" ? "one look" : "fixations"} />
        </div>

        {agent !== "A" && (
          <div className="meter">
            <div className="meter-head"><span>Attention budget</span><span>{aCount} / {MAX_STEPS}</span></div>
            <div className="bar"><div style={{ width: `${(aCount / MAX_STEPS) * 100}%`, background: COLORS[agent] }} /></div>
          </div>
        )}
        <div className="meter">
          <div className="meter-head"><span>Belief the target is on screen <em>(self-reported)</em></span><span>{s ? s.belief_present : "–"}%</span></div>
          <Spark values={beliefs} color={COLORS[agent]} />
        </div>
        <div className="thought" key={step}>
          <div className="eyebrow">Agent's report {s && `· step ${step + 1}`}</div>
          <p>{s ? s.observation : "…"}</p>
        </div>

        <div className="controls">
          <button onClick={() => clock.setPlaying(!clock.playing)}>{clock.playing ? "❚❚" : "▶"}</button>
          <button onClick={clock.restart}>↺</button>
          <input type="range" min={0} max={max} step={0.01} value={t} onChange={(e) => { clock.setPlaying(false); clock.setT(+e.target.value); }} />
          <select value={speed} onChange={(e) => setSpeed(+e.target.value)}>
            <option value={2.3}>human pace</option><option value={6}>2.5×</option><option value={1}>slow</option>
          </select>
        </div>
        <div className="row-opts">
          <label>Run <select value={run} onChange={(e) => setRun(+e.target.value)}>
            {ep.agents[agent].map((e) => <option key={e.run} value={e.run}>{e.run + 1} · {CUE_LABEL[e.cue]}</option>)}
          </select></label>
          <label>Human <select value={hIdx} onChange={(e) => setHIdx(e.target.value)}>
            {ep.human.map((h) => <option key={h.pid} value={h.pid}>{h.pid.slice(0, 4)} · {CUE_LABEL[h.cue]} · {h.n_fix} fix</option>)}
          </select></label>
          <label className="check"><input type="checkbox" checked={showHuman} onChange={(e) => setShowHuman(e.target.checked)} /> overlay human</label>
        </div>
      </aside>
    </div>
  );
}

export function PersonaCard({ p }: { p: Persona }) {
  const pace = p.speed > 0.1 ? "searches slower than most" : p.speed < -0.1 ? "searches faster than most" : "average search pace";
  return (
    <div className="persona">
      <div className="eyebrow">This run embodies participant {p.pid.slice(0, 4)}</div>
      <div className="persona-row">
        <span><b>{p.patience}</b> fixations before giving up</span>
        <span><b>{pace}</b></span>
        <span><b>{p.hasty_above_median ? "often answers without checking" : "checks before answering"}</b></span>
      </div>
      <div className="fine">Habits measured on this person's other trials (never on these screens).</div>
    </div>
  );
}

function Counter({ who, n, done, outcome, sub }: { who: string; n: number; done: boolean; outcome: string; sub: string }) {
  const good = outcome === "hit" || outcome === "correct_reject";
  return (
    <div className="counter" style={{ ["--c" as any]: COLORS[who] }}>
      <div className="eyebrow"><span className="dot" />{who === "Human" ? "Human" : `Agent ${who}`}</div>
      <div className="big">{n}</div>
      <div className="sub">{sub}</div>
      {done && <div className={`chip ${good ? "good" : "bad"}`}>{good ? "✓" : "✕"} {OUTCOME_LABEL[outcome]}</div>}
    </div>
  );
}

function Spark({ values, color }: { values: number[]; color: string }) {
  const w = 300, h = 40, n = Math.max(values.length, 2);
  const pts = values.map((v, i) => `${(i / (n - 1)) * w},${h - (v / 100) * h}`).join(" ");
  return (
    <svg className="spark" viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none">
      <line x1={0} y1={h / 2} x2={w} y2={h / 2} className="grid" />
      {values.length > 0 && <polyline points={pts} fill="none" stroke={color} strokeWidth={2} vectorEffect="non-scaling-stroke" />}
    </svg>
  );
}
