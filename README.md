# Behavioral fidelity: can an AI search a screen like a person?

AI "test users" are used to check websites and apps before real people see them. But an AI sees the whole
screen at once, perfectly sharp. People don't. We only see a small sharp spot, we forget, we get tired of
searching, and we are all different. So an AI tester can say "this page is easy" when real users would struggle.

In this project I took one AI model and changed **only how it sees**, step by step, until its eye movements
looked like those of real people. I compared every step with eye-tracking data from 84 people.

[![Demo video](docs/preview.jpg)](docs/demo_video.mp4)

**Demo video (2 min 26 s):** [docs/demo_video.mp4](docs/demo_video.mp4)

---

## The task

The data comes from [VSGUI10K](https://osf.io/hmg9b/) (Putkonen et al., 2025, CC BY 4.0). 84 people searched for
a button on 900 real web pages, desktop apps and phone screens while an eye-tracker recorded where their eyes stopped.
Each "look" (a fixation) is one place where the eyes stopped. Sometimes the button was not on the screen, and people
had to say "not here".

I used 96 of these screens to test the AI (72 with the button, 24 without), and 18 other screens to set up the AI.
The test screens were never used to tune anything.

The AI plays the same game: it gets the same clue (a picture of the button, its text, or its text and color),
starts looking at the center of the screen like people did, and has at most 70 looks (about the 30 seconds people had).

## How I built the final AI, step by step

The same model is used at every step (`claude-haiku-5-5`). Only what it sees changes.

At each look, the AI gets an image of **what its eye sees right now** and answers with one of three choices:
move my eye to (x, y), the button is at (x, y), or the button is not here. Then the next image is drawn from
where its eye landed. This repeats until it answers or runs out of looks.

| Step | What I add | Why |
|---|---|---|
| 1. Perfect vision | Nothing. The AI sees the full screenshot in one go. | This is how AI testers work today. |
| 2. Human eye | Only a small circle around the gaze is sharp (2 degrees of vision, about 75 pixels). The rest gets more and more blurry with distance. | Our eyes are only sharp in the center. To read a word, we have to look at it. |
| 3. Memory | Places it already looked at stay sharp, with small numbered dots, and it keeps short notes of what it saw. | Without memory it keeps going back to the same places. |
| 4. Real side vision | Outside the sharp circle, pixels are also shuffled a little, more and more with distance. Shapes and colors survive, letters don't. | Blur alone was not enough: the AI could still read blurry words, so it was twice as fast as people. In human vision, letters on the side get jumbled with their neighbors (this is called "crowding"). |
| 5. Personality | Each search copies the habits of one real participant, and the eye lands a bit off target. | People are all different, and the same person is never exactly the same twice. |

Two numbers were set on the 18 setup screens, never on the test screens:
- how fast the blur grows (I tried 3 values and kept the one closest to people),
- how strong the shuffling is (I tried 2 values; both gave about 6 looks like people, I kept the one that was also closer when the button was missing).

The code for the eye is in [pipeline/foveate.py](pipeline/foveate.py) and the agents are in [pipeline/agents.py](pipeline/agents.py).

### How the AI gets a personality

1. **Measure real people.** For each of the 84 participants, I looked only at their searches on screens that are
   **not** in the test set, and measured three habits ([pipeline/personas.py](pipeline/personas.py)):
   - **patience**: how many looks they usually take before saying "not here",
   - **speed**: whether they need more or fewer looks than other people on the same screen,
   - **care**: how often they pick the wrong element.
2. **Copy one person per search.** Before each search, one participant is picked at random. Their habits are written
   into the AI's instructions as plain text. For example:

   ```
   About you: you are one particular participant, with your own search habits measured in an earlier session.
   - When the target is not on the screen, you usually give up and answer "absent" after about 25 fixations.
   - You search faster and more hastily than most people.
   - You tend to answer as soon as something looks like the target, without always checking it closely.
   ```
3. **Add a shaky eye.** When the AI decides to look somewhere, its eye does not land exactly there. It lands
   a bit off, by about 10% of the distance it moved, which is the usual error for human eye movements.

Why both? In the data, only about 16% of the differences between searches come from *who* is searching.
The other 84% come from the moment: the same person is fast once and slow the next time.
The personality covers the first part, the shaky eye helps with the second.

![Step 5 in the demo](docs/step_personality.jpg)

## Results

On the 96 test screens (3 searches per screen for each AI step):

| | People | 1. Perfect vision | 2. Human eye | 3. + Memory | 4. + Side vision | 5. Final AI |
|---|---|---|---|---|---|---|
| Looks to find the button (median) | 6.5 | 1 | 3 | 3 | 6 | **6** |
| Looks before giving up when it is not there | 25 | 1 | 68 | 24 | 21 | **27** |
| How much longer when the button is missing | 3.6x | 1x | 22.7x | 8x | 4.1x | 4.5x |
| Picture clue vs word clue (looks) | 6 vs 9 | 1 vs 1 | 3 vs 3 | 3 vs 3 | 5 vs 6.5 | 5.5 vs 7 |
| Variety from one search to the next | 0.39 | 0 | 0.25 | 0.29 | 0.37 | 0.35 |
| Finds the button | 79% | 96% | 90% | 96% | 87% | 88% |
| Clicks something when the button is missing | 45% | 0% | 0% | 0% | 1% | 1% |

How to read this honestly:
- **Set on purpose:** the number of looks (I tuned the blur and shuffling on other screens to get close to people)
  and the patience (the final AI is told one real person's patience). Matching people here is expected.
- **Appeared on its own:** searching about 4.5 times longer when the button is missing, being faster with a picture
  clue than a word clue, the variety between searches, and the success rate. Nothing was tuned for these.
- **Still wrong:** when the button is missing, almost half of people click something that looks like it.
  The AI almost never does. That is the next thing to fix.
- The personalities come from the same 84 people, measured on other screens. So this shows that a person's habits
  carry over to new screens, not to new people.
- **Correction (December 2026):** the habits were meant to use only searches on non-test screens,
  but a bug in [pipeline/personas.py](pipeline/personas.py) removed only the `.png` extension before comparing image
  names. So 354 searches on test screens whose images are `.jpg` or `.jpeg` (out of 9,538) were counted too, and the
  patience of 35 of the 84 participants was off. The bug is fixed, and every final-AI search whose instructions changed
  was run again (138 of 288, and 210 of 432 in the redesign test); the numbers on this page are the new ones. Main
  results before the fix: 6.5 looks to find the button, 25 before giving up, 85% found, 3% wrong clicks. The match with
  people holds, but the redesign effect below does not. The replaced searches are in
  `data/runs/*_before_persona_fix`, the old summaries in `data/before_persona_fix`.
  Thanks to Yajie Yin for reporting the bug.

### Two extra experiments (in the web app)

- **Redesign test.** I made two versions of each test screen: one with the button highlighted in orange, one with
  the same highlight on a wrong spot. The final AI needed 8% fewer looks with the highlight (p = 0.19) and 5% more
  with the wrong highlight (p = 0.54), so there is no clear effect. Before the persona fix, the highlight effect was 12%
  (p = 0.025): it did not hold. The perfect-vision AI saw no difference at all. No person saw these
  edited screens, so these are predictions. I changed the setup once after a first try (to keep the same personality
  on both versions), so treat these p-values as a first result, not a proof.
- **Comparison with saliency maps.** Attention tools used in advertising predict *where* people look (heatmaps).
  I tested DeepGaze IIE, the best public model of this kind. It predicts where eyes land better than simple guesses,
  but it predicts how hard a search is less well than the AI agents (0.29 vs 0.34 to 0.47; people agree with each
  other at 0.46).

### Does the patience number change where the AI looks first?

A reader asked: with the same person and the same screen, if only the patience number changes, does even the first look
move? I wrote the plan before running it ([docs/patience_probe_prereg.md](docs/patience_probe_prereg.md)).

| What changes in the instructions | How far the first look moves | 95% interval |
|---|---|---|
| Patience 10 vs 60 | 18.9 px | 8.9 to 29.6 |
| Patience 28 vs 29 (control: almost the same number) | 17.1 px | 6.6 to 29.0 |

Distances are on top of the normal variation between two identical runs (1,920 calls, 96 screens). The first look moves a
little, but just as much when the number barely changes. So the model reacts to the text being different, not to how
patient it is told to be. Both shifts are well under the 75 px I had fixed as the smallest one that matters.

The number does change when the AI stops. On the 24 screens without the button, it gives up after 19 looks when told 10,
and after 44 when told 60 (medians, 96 searches, p = 0.00002). It follows the instruction, but not exactly.

This holds for this model and this wording. It says nothing about people. Code: `pipeline/patience_probe.py` and
`pipeline/patience_probe_analyze.py`.

## What is in this repo

```
pipeline/      Python code
  data.py          reads VSGUI10K, builds the human ground truth and the setup / test screens
  foveate.py       draws what the AI's eye sees (sharp center, blur, memory, shuffled side vision)
  personas.py      measures each participant's habits on non-test screens
  agents.py        runs the 5 AIs (every search is saved as a JSON file)
  redesign.py      makes the highlighted versions of the screens
  deepgaze_maps.py saliency maps (optional, needs PyTorch)
  analyze.py       compares AIs and people, exports the data for the web app
data/
  processed/   small tables made from the dataset (tasks, human searches, personalities)
  runs/        every recorded AI search (model, prompt version, every look, every answer)
web/           the web app (React) that replays the recorded searches, and the page used for the video
docs/          demo video and images
scripts/       small checks I used while exploring the data
```

## Run it

```bash
pip install -r requirements.txt
# download VSGUI10K from https://osf.io/hmg9b/ and unzip it into data/raw/vsgui10k/
python -I pipeline/data.py
python -I pipeline/personas.py
python -I pipeline/redesign.py
python -I pipeline/agents.py --split eval --agents A,B,C,D,E --runs 3 --tag main   # calls the AI, about $5
python -I pipeline/agents.py --split redesign --agents A,E --runs 3 --tag redesign
python -I pipeline/analyze.py --tag main
cd web && npm install && npm run dev
```

The agents are called A to E in the code: A = perfect vision, B = human eye, C = + memory, D = + side vision,
E = final AI with personality. Running the agents needs an Anthropic API key (`ANTHROPIC_API_KEY`).
All recorded searches are already in `data/runs/`, so you can skip that step and run `analyze.py` directly
(it needs the screenshots from `data.py`). The web app works on its own with the data in `web/public/data`.

The whole study (all tests and the final runs) cost about $9 with `claude-haiku-5-5`.

## Limits

- One AI step counts as one look. The AI has no timing, so I compare numbers of looks, not seconds.
- For screens where the button is missing, the dataset does not say which button people were asked to find,
  so I picked one with the authors' method. This may make the task a bit easier for the AI.
- The shuffled side vision is a simple trick, not a full model of human vision.
- 96 test screens, 3 searches per AI and one AI model: a good start, not a final answer.

## Credits

Data: Putkonen, Jiang, Zeng, Tammilehto, Jokinen & Oulasvirta, *VSGUI10K*, International Journal of Human-Computer Studies, 2025 (CC BY 4.0).
Saliency baseline: DeepGaze IIE (Linardos, Kümmerer, Press & Bethge, 2021).
