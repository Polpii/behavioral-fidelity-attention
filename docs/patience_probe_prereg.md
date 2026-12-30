# Patience probe: pre-registration (written 2026-12-30, before any run)

Question (from YaJie Yin): if only the patience number in agent E's persona changes, for the same persona and the same
screen, does even the first place the model chooses to look change?

Code: `pipeline/patience_probe.py`. Personas: `data/processed/personas.json` after the extension fix (commit be31cca).
Model `claude-haiku-5-5`, effort `low`, no sampling parameters set (so sampling is stochastic), max 70 fixations,
crowding 3.5, landing SD 0.10, text cue (`t`) for every episode. The prompt is agent E's prompt from `pipeline/agents.py`
with only the number in "you usually give up and answer "absent" after about {patience} fixations" changed. The speed
and haste lines come from the screen's run-0 persona and do not depend on the patience number. Job order is shuffled
with a fixed seed, so levels are interleaved in one session.

## Probe 1: first fixation (main)

- All 96 eval screens; levels 10, 28, 29, 60; 5 repeats per level; the episode stops after step 1 (1,920 calls).
- Outcome: the target the model asks for at step 1 (`x, y`, before landing noise), on calls whose step-1 decision is
  `fixate`.
- Main contrast: 10 vs 60. Per screen: mean distance between a 10-call and a 60-call, minus the mean distance between two
  calls of the same level. Statistic: the mean of this difference over screens. p value: level labels permuted within
  each screen (10,000 permutations). 95% interval: bootstrap over screens.
- Placebo: the same statistic for 28 vs 29. Any edit of the prompt can move a sampled output, so a 10-vs-60 effect is
  read as a patience effect only if it is clearly larger than the placebo (its interval above the placebo's estimate).
- Smallest shift that matters: 75 px (the 2-degree fovea radius used by the agents). A null is reported as "no effect
  larger than X px" using the upper end of the interval, not as p > 0.05.
- Step-1 decisions (`found` / `absent` / `fixate`) are reported per level. If the share of non-`fixate` calls differs
  between levels by more than 5 points, the distance result is reported with that caveat.
- Parse failures: the SDK retries; an episode that still fails is reported as missing, not retried by hand.
- Secondary: the four-level version of the same statistic.

## Probe 2: compliance check (does the stopping point follow the number?)

- The 24 target-absent eval screens; levels 10 and 60; 2 repeats (96 full episodes). First, 4 pilot episodes at
  patience 60 to measure the cost; hard spending cap via `--max-cost`.
- Outcome: number of fixations before "absent". Test: per-screen difference (60 minus 10, mean of repeats), Wilcoxon
  signed-rank over the 24 screens. Episodes that end in a false "found" or at the 70-fixation cap are reported.
- Probe 2 runs whatever probe 1 shows: a null at step 1 together with an effect on stopping would mean the number is
  read but acts on when to stop, not on where to look first.

## Scope

This holds for this model, this effort, this wording and one persona per screen. It says nothing about whether patience
changes the first fixation in people.

## Separate: agent E rerun on the fixed personas

The persona bug (354 test-screen searches counted) is fixed. Agent E's eval and redesign episodes will be rerun with the
fixed personas. Old and new results are both reported, whichever looks better. This is separate from the answer above.

Budget for everything: a few dollars at Claude Haiku 5.5 list price ($0.10 / $0.50 per million tokens).

## Addendum, 2026-12-30: rerun rule (written before the agent E rerun, after probe 1 was analysed)

Only the agent E episodes whose persona text changed with the fix are rerun: 138 of 288 eval episodes and 210 of 432
redesign episodes. The others were run with a byte-identical prompt (same participant, same prompt hash
`b193166dd6`, same model id), so they stay. The choice depends only on the persona text, never on an outcome. The
replaced episodes are kept in `data/runs/main_before_persona_fix` and `data/runs/redesign_before_persona_fix`.
A first launch of probe 1 ran out of memory before saving any episode; the script was fixed (bounded number of live
episodes) and the whole probe was run again. The permutation code was vectorised, same statistic.
