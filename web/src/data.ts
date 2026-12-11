import { useEffect, useState } from "react";
import type { EpisodeFile, TaskMeta } from "./types";

const BASE = `${import.meta.env.BASE_URL}data`;
export const imgUrl = (img: string) => `${BASE}/img/${img}.jpg`;

const cache = new Map<string, Promise<any>>();
function getJSON<T>(path: string): Promise<T> {
  if (!cache.has(path)) cache.set(path, fetch(`${BASE}/${path}`).then((r) => r.json()));
  return cache.get(path)!;
}

export function useJSON<T>(path: string | null): T | null {
  const [v, setV] = useState<T | null>(null);
  useEffect(() => {
    let live = true;
    setV(null);
    if (path) getJSON<T>(path).then((d) => live && setV(d));
    return () => { live = false; };
  }, [path]);
  return v;
}

export const useTasks = () => useJSON<TaskMeta[]>("tasks.json");
export const useResults = () => useJSON<any>("results.json");
export const useEpisode = (id: string | null) => useJSON<EpisodeFile>(id ? `episodes/${id}.json` : null);

/** Shared playback clock in "fixation ticks" (1 tick = one fixation). */
export function useClock(max: number, ticksPerSec = 2.3, deps: any[] = []) {
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(true);
  useEffect(() => { setT(0); setPlaying(true); }, deps);
  useEffect(() => {
    if (!playing) return;
    let raf = 0, last = performance.now();
    const loop = (now: number) => {
      const dt = Math.max(0, (now - last) / 1000); last = now;
      setT((x) => {
        const n = x + dt * ticksPerSec;
        if (n >= max) { setPlaying(false); return max; }
        return n;
      });
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, [playing, max, ticksPerSec]);
  return { t, setT, playing, setPlaying, restart: () => { setT(0); setPlaying(true); } };
}
