export type AgentId = "A" | "B" | "C" | "D" | "E";
export const AGENTS: AgentId[] = ["A", "B", "C", "D", "E"];
export type Who = "Human" | AgentId;

export interface Summary { nfix: number | null; acc: number | null }
export interface TaskMeta {
  task_id: string; img: string; category: string; absent: boolean; W: number; H: number;
  target_box: [number, number, number, number] | null; cue_text: string; cue_color: string; cue_resampled: boolean;
  summary: Record<Who, Summary>; spatial: Record<string, number | null>;
}
export interface Step { fx: number | null; fy: number | null; decision: string; x: number; y: number; belief_present: number; observation: string }
export interface Persona { pid: string; patience: number; speed: number; hasty: number; hasty_above_median: boolean }
export interface Episode { run: number; cue: string; persona?: Persona | null; decision: string; answer: [number, number]; outcome: string; fixations: [number, number][]; steps: Step[]; recorded_at: string }
export interface HumanTrial { pid: string; cue: string; n_fix: number; time: number; outcome: string; fix: [number, number, number][] }
export interface EpisodeFile { task: any; heat: Record<string, string>; cue: string; human: HumanTrial[]; agents: Record<AgentId, Episode[]>; spatial: Record<string, number | null> }

export const AGENT_INFO: Record<AgentId, { name: string; short: string; desc: string }> = {
  A: { name: "Full view", short: "A", desc: "Sees the whole screen at once. No perceptual limits." },
  B: { name: "Foveated", short: "B", desc: "Sharp 2° fovea, blurred periphery, must move its gaze. No memory." },
  C: { name: "Foveated + memory", short: "C", desc: "Same eyes as B, plus visual memory and uncertainty-driven gaze." },
  D: { name: "+ crowding", short: "D", desc: "C plus crowding: peripheral text is jumbled, as in human vision. It cannot read what it is not looking at." },
  E: { name: "+ individuals", short: "E", desc: "D plus individual differences: each run embodies one real participant's habits (patience, pace, care), and the eye lands imprecisely." },
};
export const CUE_LABEL: Record<string, string> = { i: "image cue", t: "text cue", tc: "text + colour cue" };
export const OUTCOME_LABEL: Record<string, string> = {
  hit: "Found", wrong_location: "Wrong element", miss: "Gave up (missed)", correct_reject: "Correctly said absent",
  false_alarm: "False alarm", no_response: "No response",
};
