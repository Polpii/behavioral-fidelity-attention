import { useEffect, useLayoutEffect, useRef, useState } from "react";
import type { AgentId, Episode, HumanTrial, TaskMeta } from "../types";
import { imgUrl } from "../data";

export const COLORS: Record<string, string> = { Human: "#f4f4f5", A: "#338ced", B: "#e76624", C: "#00a888", D: "#d28e05", E: "#e24d8b" };
const RGB: Record<string, [number, number, number]> = { Human: [244, 244, 245], A: [51, 140, 237], B: [231, 102, 36], C: [0, 168, 136], D: [210, 142, 5], E: [226, 77, 139] };
const MEMORY = new Set(["C", "D", "E"]);
const CROWDED = new Set(["D", "E"]);
export const FOVEA_PX = 74.5; // 2 deg at ~37.3 display px / deg

type Pt = [number, number];
const lerp = (a: Pt, b: Pt, f: number): Pt => [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f];

/** Where the eye is at time t (ticks), given a fixation list. Saccade = last 25% of each tick. */
export function gazeAt(fix: Pt[], t: number): { pos: Pt; idx: number } | null {
  if (!fix.length) return null;
  t = Math.max(0, t);
  const i = Math.min(Math.floor(t), fix.length - 1);
  const f = t - Math.floor(t);
  if (i < fix.length - 1 && f > 0.75) return { pos: lerp(fix[i], fix[i + 1], (f - 0.75) / 0.25), idx: i };
  return { pos: fix[i], idx: i };
}

export interface StageProps {
  task: TaskMeta;
  t: number;
  maxHeight?: number;
  agent?: { id: AgentId; ep: Episode } | null;
  human?: HumanTrial | null;
  ghosts?: HumanTrial[];
  foveate?: boolean;
  heat?: string | null;              // "H" | "A" | "B" | "C"
  heats?: Record<string, string>;    // data URLs of the heatmaps, from the episode file
  diverge?: AgentId | null;
  showTarget?: boolean;
  label?: string;
  img?: string;                      // override the screenshot (redesign variants)
}

export function Stage({ task, t, maxHeight = 640, agent, human, ghosts, foveate, heat, heats, diverge, showTarget, label, img }: StageProps) {
  const src = imgUrl(img ?? task.img);
  const wrap = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState(0.5);
  const { W, H } = task;
  useLayoutEffect(() => {
    const el = wrap.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setScale(Math.min(el.clientWidth / W, maxHeight / H)));
    ro.observe(el);
    return () => ro.disconnect();
  }, [W, H, maxHeight]);

  const aFix: Pt[] = agent && agent.id !== "A" ? (agent.ep.fixations as Pt[]) : [];
  const aG = gazeAt(aFix, t);
  const aDone = agent ? t >= Math.max(1, aFix.length) : false;
  const hFix: Pt[] = human ? human.fix.map((f) => [f[0], f[1]] as Pt) : [];
  const hDone = human ? t >= hFix.length : false;

  // foveated view: sharp layer masked around current gaze (+ remembered fixations for C)
  let mask: string | undefined;
  if (foveate && agent && agent.id !== "A" && aG) {
    const pts: Pt[] = [aG.pos, ...(MEMORY.has(agent.id) ? aFix.slice(0, aG.idx) : [])];
    mask = pts.map(([x, y]) => `radial-gradient(circle at ${x}px ${y}px, #000 0 ${FOVEA_PX}px, rgba(0,0,0,.55) ${FOVEA_PX * 1.45}px, transparent ${FOVEA_PX * 2.1}px)`).join(",");
  }
  const dim = !!heat || !!diverge;

  return (
    <div className="stage-outer" ref={wrap}>
    <div className="stage-wrap" style={{ width: W * scale, height: H * scale }}>
      <div className="stage" style={{ width: W, height: H, transform: `scale(${scale})` }}>
        <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden>
          <filter id="crowd" x="0" y="0" width="100%" height="100%">
            <feTurbulence type="fractalNoise" baseFrequency="0.09" numOctaves="2" seed="7" />
            <feDisplacementMap in="SourceGraphic" scale="26" xChannelSelector="R" yChannelSelector="G" />
          </filter>
        </svg>
        <img className="stage-img" src={src} draggable={false}
          style={{ filter: mask ? (CROWDED.has(agent!.id) ? "url(#crowd) blur(3.5px) saturate(.75) brightness(.8)" : "blur(7px) saturate(.75) brightness(.8)")
            : dim ? "brightness(.38) saturate(.4)" : undefined }} />
        {mask && <img className="stage-img" src={src} draggable={false} style={{ maskImage: mask, WebkitMaskImage: mask }} />}
        {heat && heats && <HeatLayer task={task} who={heat} heats={heats} />}
        {diverge && heats && <DivergeLayer task={task} agent={diverge} heats={heats} />}
        <svg className="stage-svg" viewBox={`0 0 ${W} ${H}`} width={W} height={H}>
          <defs>
            <filter id="halo" x="-50%" y="-50%" width="200%" height="200%">
              <feDropShadow dx="0" dy="0" stdDeviation="2.2" floodColor="#000" floodOpacity="0.9" />
            </filter>
          </defs>
          {showTarget && task.target_box && (
            <rect x={task.target_box[0] - 4} y={task.target_box[1] - 4} width={task.target_box[2] + 8} height={task.target_box[3] + 8}
              rx={6} fill="none" stroke="#f2c94c" strokeWidth={3 / Math.max(scale, 0.3)} strokeDasharray="10 6" filter="url(#halo)" />
          )}
          {ghosts?.map((g, k) => (
            <g key={k} opacity={0.5}>
              {g.fix.slice(0, Math.floor(t) + 1).map((f, i) => <circle key={i} cx={f[0]} cy={f[1]} r={5} fill={COLORS.Human} opacity={0.55} />)}
            </g>
          ))}
          {human && <Path fix={hFix} t={t} color={COLORS.Human} durations={human.fix.map((f) => f[2])} scale={scale} done={hDone} />}
          {agent && agent.id !== "A" && (
            <>
              <Path fix={aFix} t={t} color={COLORS[agent.id]} scale={scale} numbered={MEMORY.has(agent.id)} done={aDone} />
              {aG && !aDone && <circle cx={aG.pos[0]} cy={aG.pos[1]} r={FOVEA_PX} fill="none" stroke={COLORS[agent.id]} strokeWidth={2.5 / scale} filter="url(#halo)" />}
            </>
          )}
          {agent && aDone && agent.ep.decision === "found" && <Reticle x={agent.ep.answer[0]} y={agent.ep.answer[1]} color={COLORS[agent.id]} scale={scale} />}
        </svg>
      </div>
      {label && <div className="stage-label">{label}</div>}
    </div>
    </div>
  );
}

function Path({ fix, t, color, durations, scale, numbered, done }: { fix: Pt[]; t: number; color: string; durations?: number[]; scale: number; numbered?: boolean; done: boolean }) {
  const g = gazeAt(fix, t);
  if (!g) return null;
  const vis = fix.slice(0, g.idx + 1);
  const sw = 2 / scale;
  const d = vis.map((p, i) => `${i ? "L" : "M"}${p[0]},${p[1]}`).join(" ") + (done ? "" : ` L${g.pos[0]},${g.pos[1]}`);
  return (
    <g filter="url(#halo)">
      <path d={d} fill="none" stroke={color} strokeWidth={sw} strokeOpacity={0.85} strokeLinejoin="round" />
      {vis.map((p, i) => {
        const r = durations ? 5 + Math.min(durations[i] ?? 0.25, 1.2) * 16 : 7;
        const last = i === vis.length - 1 && !done;
        return (
          <g key={i}>
            <circle cx={p[0]} cy={p[1]} r={r / Math.sqrt(scale)} fill={color} fillOpacity={last ? 0.9 : 0.35} stroke={color} strokeWidth={sw * 0.8} />
            {numbered && <text x={p[0] + 10 / scale} y={p[1] - 8 / scale} fontSize={13 / scale} fill={color} fontWeight={700}>{i + 1}</text>}
          </g>
        );
      })}
    </g>
  );
}

function Reticle({ x, y, color, scale }: { x: number; y: number; color: string; scale: number }) {
  const s = 1 / scale;
  return (
    <g filter="url(#halo)" className="reticle">
      <circle cx={x} cy={y} r={22 * s} fill="none" stroke={color} strokeWidth={3 * s} />
      <circle cx={x} cy={y} r={4 * s} fill={color} />
      {[0, 90, 180, 270].map((a) => (
        <line key={a} x1={x + Math.cos((a * Math.PI) / 180) * 28 * s} y1={y + Math.sin((a * Math.PI) / 180) * 28 * s}
          x2={x + Math.cos((a * Math.PI) / 180) * 40 * s} y2={y + Math.sin((a * Math.PI) / 180) * 40 * s} stroke={color} strokeWidth={3 * s} />
      ))}
    </g>
  );
}

function loadGray(src: string): Promise<{ data: Float32Array; w: number; h: number }> {
  return new Promise((res) => {
    const im = new Image();
    im.onload = () => {
      const c = document.createElement("canvas"); c.width = im.width; c.height = im.height;
      const ctx = c.getContext("2d")!; ctx.drawImage(im, 0, 0);
      const px = ctx.getImageData(0, 0, im.width, im.height).data;
      const data = new Float32Array(im.width * im.height);
      for (let i = 0; i < data.length; i++) data[i] = px[i * 4] / 255;
      res({ data, w: im.width, h: im.height });
    };
    im.src = src;
  });
}

function paint(canvas: HTMLCanvasElement | null, w: number, h: number, f: (i: number) => [number, number, number, number]) {
  if (!canvas) return;
  canvas.width = w; canvas.height = h;
  const ctx = canvas.getContext("2d")!;
  const img = ctx.createImageData(w, h);
  for (let i = 0; i < w * h; i++) { const [r, g, b, a] = f(i); img.data.set([r, g, b, a], i * 4); }
  ctx.putImageData(img, 0, 0);
}

function HeatLayer({ task, who, heats }: { task: TaskMeta; who: string; heats: Record<string, string> }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    loadGray(heats[who]).then(({ data, w, h }) => {
      const [r, g, b] = RGB[who === "H" ? "Human" : who];
      paint(ref.current, w, h, (i) => { const v = Math.pow(data[i], 0.6); return [r, g, b, Math.round(255 * Math.min(1, v * 1.05))]; });
    });
  }, [task.task_id, who]);
  return <canvas ref={ref} className="stage-heat" />;
}

/** Red = humans look here, the agent does not. Blue = the agent looks here, humans do not. */
function DivergeLayer({ task, agent, heats }: { task: TaskMeta; agent: AgentId; heats: Record<string, string> }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    Promise.all([loadGray(heats.H), loadGray(heats[agent])]).then(([h, a]) => {
      const sh = h.data.reduce((s, v) => s + v, 0) || 1, sa = a.data.reduce((s, v) => s + v, 0) || 1;
      const d = h.data.map((v, i) => v / sh - a.data[i] / sa);
      const m = d.reduce((s, v) => Math.max(s, Math.abs(v)), 1e-9);
      paint(ref.current, h.w, h.h, (i) => {
        const v = d[i] / m, al = Math.round(255 * Math.min(1, Math.pow(Math.abs(v), 0.7)));
        return v > 0 ? [235, 98, 99, al] : [51, 140, 237, al];
      });
    });
  }, [task.task_id, agent]);
  return <canvas ref={ref} className="stage-heat" />;
}
