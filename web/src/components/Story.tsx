// Tutorial-style walkthrough used only to record the demo video (open the app with #story).
// The recording script drives it with window.__scene(i). Every replay is a recorded run; numbers come from results.json.
import { useEffect, useState } from "react";
import type { ReactNode } from "react";
import type { AgentId, Episode, EpisodeFile, HumanTrial, Persona, TaskMeta } from "../types";
import { useClock, useEpisode, useResults, useTasks } from "../data";
import { COLORS, Stage } from "./Stage";

const MAIN = "5fb771_Lyiwb7RPms";     // news site, find the SPORTS button (one screen for every step)
const MAIN_RUN = 0;                   // image cue, like the people shown
const MAIN_PERSON = "dbda";           // a participant with the image cue (7 looks; people's median here is 6.5)
const VAR_TASK = "449b4f_bbjw8A9pie"; // "Seat map": typical spread for people and for the final AI
const DUO2 = { task: "81627a_PjpBzTIlgY", run: 0, person: "7a2012" };   // "Electronics", Dell site
const DUO3 = { task: "9aabba_kaWCpRrsL9", run: 0, person: "25e98b" };   // target not on the page

const STEPS: [string, string, string][] = [
  ["Human", "Real person", "our reference"],
  ["A", "Perfect vision", "the AI as it is today"],
  ["B", "+ Human eye", "only the center is sharp"],
  ["C", "+ Memory", "remembers where it looked"],
  ["D", "+ Real side vision", "can't read from the side"],
  ["E", "+ Personality", "copies one real person"],
];

const SPEED = 1.7;   // looks per second in replays
const INTRO = 5.5;   // seconds of explanation before each AI replay starts

type Scene =
  | { kind: "title" } | { kind: "person" }
  | { kind: "step"; step: number; intro: string; result: string }
  | { kind: "variety" }
  | { kind: "duo"; which: 1 | 2 | 3; caption: string }
  | { kind: "numbers" } | { kind: "limit" } | { kind: "end" };

export function Story() {
  const R = useResults();
  const tasks = useTasks();
  const ep = useEpisode(MAIN);
  const vep = useEpisode(VAR_TASK);
  const ep2 = useEpisode(DUO2.task);
  const ep3 = useEpisode(DUO3.task);
  const [i, setI] = useState(0);
  useEffect(() => { (window as any).__scene = (n: number) => setI(n); }, []);
  if (!R || !tasks || !ep || !vep || !ep2 || !ep3) return <div className="loading">Loading…</div>;
  const T = (id: string) => tasks.find((t) => t.task_id === id)!;
  const person = (e: EpisodeFile, pid: string) => e.human.find((h) => h.pid.startsWith(pid))!;
  const run = (e: EpisodeFile, a: AgentId, r: number) => e.agents[a].find((x) => x.run === r)!;
  const main = T(MAIN), mainPerson = person(ep, MAIN_PERSON);
  const n = (a: AgentId) => run(ep, a, MAIN_RUN).fixations.length || 1;
  const pn = mainPerson.fix.length;

  const scenes: Scene[] = [
    { kind: "title" },
    { kind: "person" },
    { kind: "step", step: 1, intro: "Step 1. This is how an AI sees a page today: all of it at once, perfectly sharp.",
      result: `It finds the button in 1 look. Too easy: the person needed ${pn}.` },
    { kind: "step", step: 2, intro: "Step 2. We give it a human eye. Only the center of its gaze is sharp, the rest is blurry, like our eyes.",
      result: "Now it has to move its eye to read words, one look at a time. But it has no memory of where it already looked." },
    { kind: "step", step: 3, intro: "Step 3. We give it a memory. The places it already looked at stay sharp.",
      result: `With a memory it searches faster: ${n("C")} looks. Too fast, because it can still read blurry words from the side.` },
    { kind: "step", step: 4, intro: "Step 4. We make its side vision real. Outside the center, words get scrambled: it sees shapes and colors but can't read them.",
      result: `Now it must look straight at a word to read it, like us: ${n("D")} looks. We set how scrambled it is by testing on other pages.` },
    { kind: "step", step: 5, intro: "Step 5. We give it a personality. We measured each of the 84 people on other pages: how patient, how fast, how careful.",
      result: `Each search copies one of those people. Its eye also lands a bit off target, like ours. Result: ${n("E")} looks, like the person.` },
    { kind: "variety" },
    { kind: "duo", which: 1, caption: "The final AI next to the real person, on the same page. Similar path, similar number of looks." },
    { kind: "duo", which: 2, caption: "A page neither of them had seen before. The AI copies one person's habits, not this person's path." },
    { kind: "duo", which: 3, caption: "Here the button is not on the page. Both search, then give up at about the same moment." },
    { kind: "numbers" }, { kind: "limit" }, { kind: "end" },
  ];
  const s = scenes[Math.min(i, scenes.length - 1)];

  return (
    <div className="story-page" key={i}>
      <div className="story-brand"><span className="logo">◉</span> Can an AI search a page like a person?</div>
      {(s.kind === "person" || s.kind === "step") && <StepBar active={s.kind === "step" ? s.step : 0} />}
      {s.kind === "title" && <Title R={R} />}
      {s.kind === "person" && <Solo task={main} cueSrc={ep.cue} who="Human" human={mainPerson}
        intro="" result={`A real person looks for this button. Each dot is a place where their eyes stopped. ${pn} looks.`} />}
      {s.kind === "step" && <Solo key={s.step} task={main} cueSrc={ep.cue} who={STEPS[s.step][0] as AgentId} ep={run(ep, STEPS[s.step][0] as AgentId, MAIN_RUN)}
        refN={pn} intro={s.intro} result={s.result} persona={s.step === 5 ? run(ep, "E", MAIN_RUN).persona ?? undefined : undefined} />}
      {s.kind === "variety" && <Variety task={T(VAR_TASK)} ep={vep} />}
      {s.kind === "duo" && s.which === 1 && <Duo task={main} human={mainPerson} ep={run(ep, "E", MAIN_RUN)} caption={s.caption} cueSrc={ep.cue} />}
      {s.kind === "duo" && s.which === 2 && <Duo task={T(DUO2.task)} human={person(ep2, DUO2.person)} ep={run(ep2, "E", DUO2.run)} caption={s.caption} cueSrc={ep2.cue} />}
      {s.kind === "duo" && s.which === 3 && <Duo task={T(DUO3.task)} human={person(ep3, DUO3.person)} ep={run(ep3, "E", DUO3.run)} caption={s.caption} speed={4} absent cueSrc={ep3.cue} />}
      {s.kind === "numbers" && <Numbers R={R} />}
      {s.kind === "limit" && <Limit R={R} />}
      {s.kind === "end" && <End R={R} />}
    </div>
  );
}

function StepBar({ active }: { active: number }) {
  return (
    <div className="stepbar six">
      {STEPS.map(([a, name, desc], k) => (
        <div key={a} className={`step ${k === active ? "on" : k < active && k > 0 ? "done" : ""} ${k === 0 ? "ref" : ""}`} style={{ ["--c" as any]: COLORS[a] }}>
          <div className="step-n">{k === 0 ? "◉" : k < active ? "✓" : k}</div>
          <div><div className="step-name">{name}</div><div className="step-desc">{desc}</div></div>
        </div>
      ))}
    </div>
  );
}

function Caption({ text, tone }: { text: string; tone?: "intro" }) {
  return <div className={`story-cap ${tone ?? ""}`} key={text}><div className="story-cap-main">{text}</div></div>;
}

function Counter({ color, label, n, done, ok, dim }: { color: string; label: string; n: number | string; done: boolean; ok: boolean; dim?: boolean }) {
  return (
    <div className={`story-counter ${dim ? "dim" : ""}`} style={{ ["--c" as any]: color }}>
      <div className="sc-label"><span className="dot" />{label}</div>
      <div className="sc-n">{n}<span>looks</span></div>
      <div className={`sc-done ${done ? "show" : ""}`}>{ok ? "✓ found it" : "✕ missed"}</div>
    </div>
  );
}

function Solo({ task, cueSrc, who, human, ep, refN, intro, result, persona }: {
  task: TaskMeta; cueSrc: string; who: AgentId | "Human"; human?: HumanTrial; ep?: Episode; refN?: number;
  intro: string; result: string; persona?: Persona }) {
  const len = human ? human.fix.length : who === "A" ? 1 : ep!.fixations.length;
  const delay = intro ? INTRO * SPEED : 0;
  const clock = useClock(len + delay + 0.999, SPEED, [who]);
  const t = Math.max(0, clock.t - delay);
  const playing = clock.t >= delay;
  const n = !playing ? 0 : who === "A" ? (t >= 1 ? 1 : 0) : Math.min(Math.floor(t) + 1, len);
  const done = playing && t >= len;
  const ok = human ? human.outcome === "hit" : ep!.outcome === "hit";
  // before the replay starts, show what the eye sees from its starting point (the centre of the page)
  const view: Episode | undefined = ep && !playing ? { ...ep, fixations: ep.fixations.slice(0, 1) } : ep;
  return (
    <>
      <div className="story-main">
        <div className="story-stage">
          <Stage task={task} t={t} human={human ?? null} agent={!human && view && (playing || who !== "A") ? { id: who as AgentId, ep: view } : null}
            foveate={!human && who !== "A"} maxHeight={700} showTarget={done} />
        </div>
        <div className="story-side">
          <div className="find"><span>Find this button</span><img src={cueSrc} /></div>
          {human ? <Counter color={COLORS.Human} label="Real person" n={n} done={done} ok={ok} /> : <>
            <Counter color={COLORS[who]} label={who === "E" ? "Final AI" : "AI"} n={n} done={done} ok={ok} />
            <Counter color={COLORS.Human} label="Real person" n={refN ?? 0} done={false} ok dim />
          </>}
          {persona && <PersonaNote p={persona} show={playing} />}
        </div>
      </div>
      {playing || !intro ? <Caption text={result} /> : <Caption text={intro} tone="intro" />}
    </>
  );
}

function PersonaNote({ p, show }: { p: Persona; show: boolean }) {
  const pace = p.speed > 0.1 ? "slower than most" : p.speed < -0.1 ? "faster than most" : "average speed";
  return (
    <div className={`persona-note ${show ? "show" : ""}`}>
      <div className="pn-head">This search copies participant {p.pid.slice(0, 4)}</div>
      <div>Gives up after about <b>{p.patience}</b> looks</div>
      <div>Searches at <b>{pace}</b></div>
      <div><b>{p.hasty_above_median ? "Sometimes clicks too fast" : "Checks before clicking"}</b></div>
    </div>
  );
}

function Duo({ task, human, ep, caption, cueSrc, speed = SPEED, absent }: { task: TaskMeta; human: HumanTrial; ep: Episode; caption: string; cueSrc: string; speed?: number; absent?: boolean }) {
  const max = Math.max(human.fix.length, ep.fixations.length) + 0.999;
  const clock = useClock(max, speed, [task.task_id]);
  const t = clock.t;
  const okH = human.outcome === "hit" || human.outcome === "correct_reject";
  const okA = ep.outcome === "hit" || ep.outcome === "correct_reject";
  const doneTxt = absent ? "said “not here”" : "found it";
  const sides: [string, string, number, boolean, boolean, ReactNode, boolean][] = [
    ["Real person", COLORS.Human, Math.min(Math.floor(t) + 1, human.fix.length), t >= human.fix.length, okH,
      <Stage task={task} t={t} human={human} maxHeight={640} showTarget={!absent && t >= max - 0.9} />, false],
    ["Final AI", COLORS.E, Math.min(Math.floor(t) + 1, ep.fixations.length), t >= ep.fixations.length, okA,
      <Stage task={task} t={t} agent={{ id: "E", ep }} foveate={false} maxHeight={640} showTarget={!absent && t >= max - 0.9} />, true],
  ];
  return (
    <>
      <div className="duo-find">Find this button <img src={cueSrc} /></div>
      <div className="duo">
        {sides.map(([label, color, n, done, ok, stage, hero]) => (
          <div key={label} className={`duo-side ${hero ? "star" : ""}`} style={{ ["--c" as any]: color }}>
            <div className="duo-head">
              <span className="dot" />{label}<span className="duo-n"><b>{n}</b> looks</span>
              {done && <span className={`chip ${ok ? "good" : "bad"}`}>{ok ? "✓" : "✕"} {doneTxt}</span>}
            </div>
            {stage}
          </div>
        ))}
      </div>
      <Caption text={caption} />
    </>
  );
}

function Variety({ task, ep }: { task: TaskMeta; ep: EpisodeFile }) {
  const runs: Episode[] = [...ep.agents.E].sort((a, b) => a.fixations.length - b.fixations.length);
  const used = new Set<string>();
  const people = runs.map((r) => {   // one person per AI run, with the same kind of clue when possible
    const h = ep.human.filter((x) => x.outcome === "hit" && !used.has(x.pid)).sort((a, b) =>
      (a.cue === r.cue ? 0 : 1) - (b.cue === r.cue ? 0 : 1) || a.n_fix - b.n_fix)[0];
    used.add(h.pid); return h;
  }).sort((a, b) => a.n_fix - b.n_fix);
  const max = Math.max(...people.map((h) => h.fix.length), ...runs.map((e) => e.fixations.length)) + 0.999;
  const clock = useClock(max, SPEED, ["variety"]);
  const t = clock.t;
  const cell = (key: string, label: string, color: string, n: number, stage: ReactNode) => (
    <div key={key} className="var-cell">
      <div className="var-head" style={{ ["--c" as any]: color }}><span className="dot" />{label}<b>{n}</b></div>
      {stage}
    </div>
  );
  return (
    <>
      <div className="variety">
        <div className="var-group">
          <div className="var-title">3 real people</div>
          <div className="var-row">{people.map((h, k) => cell(`h${k}`, `Person ${k + 1}`, COLORS.Human, Math.min(Math.floor(t) + 1, h.fix.length),
            <Stage task={task} t={t} human={h} maxHeight={560} />))}</div>
        </div>
        <div className="var-group">
          <div className="var-title" style={{ color: COLORS.E }}>The final AI, 3 personalities</div>
          <div className="var-row">{runs.map((e, k) => cell(`a${k}`, `Personality ${k + 1}`, COLORS.E, Math.min(Math.floor(t) + 1, e.fixations.length),
            <Stage task={task} t={t} agent={{ id: "E", ep: e }} foveate={false} maxHeight={560} />))}</div>
        </div>
      </div>
      <Caption text="People don't all search the same way. Each AI search copies a different person, so the AI doesn't either." />
    </>
  );
}

function Title({ R }: { R: any }) {
  return (
    <div className="story-title">
      <h1>Can an AI search a page <em>like a person?</em></h1>
      <p>We recorded the eyes of 84 people searching {R.provenance.n_tasks} real web pages and apps.<br />Then we taught an AI to see like them, one step at a time.</p>
    </div>
  );
}

function Numbers({ R }: { R: any }) {
  const half = (v: number) => (Math.round(v * 2) / 2).toString();
  return (
    <div className="story-title">
      <h2 className="num-h">On {R.provenance.n_tasks} pages the AI had never seen</h2>
      <div className="num-grid">
        <div className="num-row"><div className="num-label">Looks to find a button</div>
          <div className="num-v h"><b>{half(R.effort.human_split_half.median_fix)}</b><span>people</span></div>
          <div className="num-v a"><b>{half(R.effort.E.median_fix)}</b><span>final AI</span></div>
          <div className="num-v o"><b>{half(R.effort.A.median_fix)}</b><span>AI today</span></div></div>
        <div className="num-row"><div className="num-label">Looks before giving up when the button isn't there</div>
          <div className="num-v h"><b>{half(R.patience.Human.median)}</b><span>people</span></div>
          <div className="num-v a"><b>{half(R.patience.E.median)}</b><span>final AI</span></div>
          <div className="num-v o"><b>{half(R.patience.A.median)}</b><span>AI today</span></div></div>
      </div>
    </div>
  );
}

function Limit({ R }: { R: any }) {
  return (
    <div className="story-title small">
      <div className="eyebrow">Current limit</div>
      <h1>When the button is not there, many people click something that looks like it.</h1>
      <div className="limit-nums">
        <div><b>{Math.round(R.accuracy.Human.false_alarm * 100)}%</b><span>of people</span></div>
        <div style={{ color: COLORS.E }}><b>{Math.round(R.accuracy.E.false_alarm * 100)}%</b><span>of AI searches</span></div>
      </div>
      <p>The AI almost never makes this mistake. That is what we want to fix next.</p>
    </div>
  );
}

function End({ R }: { R: any }) {
  return (
    <div className="story-title">
      <h1>Same AI model at every step. <em>We only changed how it sees.</em></h1>
      <p>Eye-tracking data: VSGUI10K study (84 people, CC BY 4.0). AI: {R.provenance.model}.<br />
        Every AI search shown here was really recorded. Nothing is made up.</p>
    </div>
  );
}
