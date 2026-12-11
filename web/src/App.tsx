import { useEffect, useMemo, useState } from "react";
import type { AgentId } from "./types";
import { AGENT_INFO, AGENTS } from "./types";
import { imgUrl, useEpisode, useResults, useTasks } from "./data";
import { Replay } from "./components/Replay";
import { Compare } from "./components/Compare";
import { Benchmark } from "./components/Benchmark";
import { Redesign } from "./components/Redesign";
import { COLORS } from "./components/Stage";

type Tab = "replay" | "compare" | "bench" | "redesign" | "method";
const STORIES: [string, string, string][] = [
  ["superhuman", "Superhuman perception", "Humans search long; the full-view agent finds it in one look"],
  ["memory_matters", "Memory matters", "Without memory, foveated agent B re-explores; C does not"],
  ["crowding", "Can't read the periphery", "C still reads blurred text; with crowding (D, E) the search is as long as a person's"],
  ["patience", "Patience", "Target absent: when do you give up? E embodies a real participant's patience"],
  ["agent_fails", "Agents overlook", "Humans find it, agent E does not"],
];
const STORY_AGENT: Record<string, AgentId> = { superhuman: "A", memory_matters: "B", crowding: "E", patience: "E", agent_fails: "E" };

export default function App() {
  const tasks = useTasks();
  const R = useResults();
  const [tab, setTab] = useState<Tab>("replay");
  const [story, setStory] = useState("superhuman");
  const [taskId, setTaskId] = useState<string | null>(null);
  const [agent, setAgent] = useState<AgentId>("A");

  useEffect(() => {
    if (R && !taskId) setTaskId(R.highlights.superhuman[0]);
  }, [R, taskId]);
  const task = useMemo(() => tasks?.find((t) => t.task_id === taskId) ?? null, [tasks, taskId]);
  const ep = useEpisode(taskId);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).tagName === "SELECT" || (e.target as HTMLElement).tagName === "INPUT") return;
      const k = "12345".indexOf(e.key); if (k >= 0) setAgent(AGENTS[k]);
      if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && tasks && taskId) {
        const i = tasks.findIndex((t) => t.task_id === taskId);
        setTaskId(tasks[(i + (e.key === "ArrowRight" ? 1 : tasks.length - 1)) % tasks.length].task_id);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [tasks, taskId]);

  if (!tasks || !R) return <div className="loading">Loading recorded runs…</div>;
  const p = R.provenance;
  const date = new Date(p.recorded_to).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  const open = (id: string) => { setTaskId(id); setTab("replay"); window.scrollTo({ top: 0, behavior: "smooth" }); };

  return (
    <div className="app">
      <header className={`hero ${tab !== "replay" ? "compact" : ""}`}>
        <div className="hero-left">
          <div className="eyebrow brand"><span className="logo">◉</span> Behavioral fidelity lab · visual attention</div>
          <h1>Synthetic users <em>see too well.</em></h1>
          <p className="lede">
            {p.n_tasks} real UI search tasks. {p.n_human_trials} human eye-tracking recordings. Five LLM agents with the
            <b> same model</b> and <b>different eyes</b>: what does it take for machine attention to behave like ours?
          </p>
        </div>
        <div className="hero-right">
          <div className="kpis">
            <Kpi who="Human" v={R.effort.human_split_half.median_fix} l="fixations" />
            <Kpi who="A" v={R.effort.A.median_fix} l="look" />
            <Kpi who="C" v={R.effort.C.median_fix} l="fixations" />
            <Kpi who="E" v={R.effort.E.median_fix} l="fixations" />
          </div>
          <div className="kpi-cap">median effort to find a target</div>
          <div className="prov"><span className="live" /> Recorded runs · {p.model} · {date} · real human data (VSGUI10K) · nothing simulated</div>
        </div>
      </header>

      <nav className="tabs">
        {([["replay", "Replay"], ["compare", "Compare all"], ["bench", "Benchmark"], ["redesign", "Redesign test"], ["method", "Method"]] as [Tab, string][]).map(([k, l]) =>
          <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>)}
        <span className="kbd-hint">keys: 1–5 agent · ← → task</span>
      </nav>

      {(tab === "replay" || tab === "compare") && (
        <div className="stories">
          {STORIES.map(([k, name, desc]) => (
            <div key={k} className={`story ${story === k ? "on" : ""}`}>
              <button className="story-name" onClick={() => { setStory(k); setTaskId(R.highlights[k][0]); setAgent(STORY_AGENT[k]); }} title={desc}>{name}</button>
              {story === k && <div className="thumbs">
                {R.highlights[k].map((id: string) => {
                  const t = tasks.find((x) => x.task_id === id)!;
                  return <button key={id} className={`thumb ${id === taskId ? "on" : ""}`} onClick={() => setTaskId(id)}>
                    <img src={imgUrl(t.img)} /><span>{t.category}{t.absent ? " · absent" : ""}</span></button>;
                })}
              </div>}
            </div>
          ))}
          <select className="all-tasks" value={taskId ?? ""} onChange={(e) => setTaskId(e.target.value)}>
            {tasks.map((t, i) => <option key={t.task_id} value={t.task_id}>#{i + 1} {t.category} · {t.absent ? "absent" : `“${t.cue_text.slice(0, 24)}”`}</option>)}
          </select>
        </div>
      )}

      <main>
        {tab === "replay" && task && ep && <Replay task={task} ep={ep} agent={agent} setAgent={setAgent} />}
        {tab === "compare" && task && ep && <Compare task={task} ep={ep} />}
        {tab === "bench" && <Benchmark R={R} onOpen={open} />}
        {tab === "redesign" && <Redesign />}
        {tab === "method" && <Method R={R} />}
        {(tab === "replay" || tab === "compare") && (!task || !ep) && <div className="loading">Loading task…</div>}
      </main>
      <footer>Data: VSGUI10K (Putkonen, Jiang, Zeng, Tammilehto, Jokinen & Oulasvirta, IJHCS 2025), CC BY 4.0 · Agents: {p.model} · {p.n_agent_episodes} recorded episodes, {p.cost.calls} model calls, ${p.cost.usd}</footer>
    </div>
  );
}

function Kpi({ who, v, l }: { who: string; v: number; l: string }) {
  return (
    <div className="kpi" style={{ ["--c" as any]: COLORS[who] }}>
      <div className="kpi-v">{v == null ? "–" : Math.round(v)}</div>
      <div className="kpi-l"><span className="dot" />{who === "Human" ? "Humans" : `Agent ${who}`}<br /><small>{l}</small></div>
    </div>
  );
}

function Method({ R }: { R: any }) {
  const p = R.provenance;
  return (
    <div className="method">
      <section className="m-agents">
        {AGENTS.map((a) => (
          <div key={a} className="m-agent" style={{ ["--c" as any]: COLORS[a] }}>
            <div className="m-badge">{a}</div><h3>{AGENT_INFO[a].name}</h3><p>{AGENT_INFO[a].desc}</p>
          </div>
        ))}
        <div className="m-note">Same model ({p.model}, effort {p.effort}), same prompt skeleton, same JSON output. Only perception changes, so differences are attributable to the attention mechanism.</div>
      </section>
      <section className="m-grid">
        <div><h4>Human ground truth</h4><p>VSGUI10K: 84 participants, 900 real web/desktop/mobile UIs, Gazepoint GP3 HD at 150 Hz. Each trial: target cue (image, text, or text+colour), 1 s central fixation cross, free search up to 30 s, then gaze-based answer. We use real fixations, not mouse or clicks.</p></div>
        <div><h4>Task & protocol</h4><p>{p.n_tasks} held-out eval tasks (stratified by UI type, ~25% target-absent) on images never used for tuning. 3 runs per agent per task, one per cue type, matching the human cue mix. Agents start at the screen centre, like participants.</p></div>
        <div><h4>Perception model</h4><p>Screens are shown at the exact pixel size participants saw (1° ≈ {p.px_per_deg} px). Fovea {p.fovea_deg}° sharp; blur grows with eccentricity (slope {p.periphery_slope}). Blur alone leaves peripheral text readable to a vision model, so D and E add <b>crowding</b>: a spatial scramble that grows with eccentricity ({p.crowding} px/°), which keeps layout and colour but destroys letters. Each strength was tuned on separate dev images only. Budget: {p.max_steps} fixations (~30 s of human search).</p></div>
        <div><h4>Individual differences (E)</h4><p>84% of the variance in human search effort is moment-to-moment, 16% is person-to-person. E models both: each run embodies one real participant (patience before giving up, pace, tendency to answer without checking), measured only on that person's trials on <i>other</i> screens; and every gaze shift lands with a random error of {Math.round(p.landing_sd * 100)}% of its length, the usual figure for human saccades.</p></div>
        <div><h4>Scoring</h4><p>Same rule for humans and agents: an answer counts if it lands within 3° of the target box. Effort fidelity = Spearman across tasks vs a human split-half ceiling and a clutter-only baseline. Maps: NSS / CC / SIM vs split-half ceiling, a centre prior, bottom-up saliency and DeepGaze IIE, the leading free-viewing saliency model. Scanpaths: DTW in degrees.</p></div>
        <div><h4>Limitations</h4><ul>{p.notes.map((n: string) => <li key={n}>{n}</li>)}
          <li>No agent reproduces people's false alarms when the target is absent (humans {Math.round(R.accuracy.Human.false_alarm * 100)}%, E {Math.round(R.accuracy.E.false_alarm * 100)}%): people click a look-alike, agents rarely do.</li>
          <li>Crowding makes effort, patience and classic effects human-like but lowers map agreement (CC: C {R.spatial.C.cc.mean.toFixed(2)}, E {R.spatial.E.cc.mean.toFixed(2)}): the scramble is a crude stand-in for peripheral vision.</li>
          <li>One agent step is treated as one fixation; agents have no saccade timing, so effort is compared in fixations, not seconds.</li>
          <li>"Belief" and "reports" are the model's self-reports, not calibrated uncertainty.</li>
          <li>Small sample ({p.n_tasks} tasks, 3 runs); one model. Results are preliminary.</li></ul></div>
        <div><h4>Why it matters for simulation</h4><ul>
          <li>A synthetic user with superhuman perception under-reports friction: it never fails to notice.</li>
          <li>Production data has clicks, not gaze: target-search time and misses are cheap proxies we can validate against gaze here.</li>
          <li>Fidelity is a distribution, not an average: a synthetic population should disagree with itself as much as people do.</li>
          <li>Next: validate the redesign predictions with a small human A/B test; replace gaze with clickstream signals that production data has.</li></ul></div>
      </section>
      <div className="prov big"><span className="live" /> Provenance: {p.n_agent_episodes} episodes recorded {new Date(p.recorded_from).toUTCString().slice(5, 22)} – {new Date(p.recorded_to).toUTCString().slice(5, 22)} UTC, {p.cost.calls} calls, {(p.cost.input_tokens / 1e6).toFixed(1)}M input tokens, total ${p.cost.usd}. Tag “{p.tag}”.</div>
    </div>
  );
}
