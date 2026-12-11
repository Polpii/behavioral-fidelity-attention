"""Shared constants. All spatial quantities are in *display pixels*: the pixels the
participant actually saw on the 1920x1200 monitor (94.3 ppi, ~57.5 cm viewing distance)."""
from pathlib import Path
import math

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "vsgui10k" / "data"
PROCESSED = ROOT / "data" / "processed"
RUNS = ROOT / "data" / "runs"          # cached LLM episodes (one JSON per episode)
WEB_DATA = ROOT / "web" / "public" / "data"

SCREEN_W, SCREEN_H = 1920, 1200
PPI = 94.3
VIEW_DIST_CM = 57.5  # pre-registration: 50-65 cm
PX_PER_DEG = math.tan(math.radians(1)) * VIEW_DIST_CM / 2.54 * PPI  # ~37.3 display px

# Agent perception (B and C)
FOVEA_DEG = 2.0          # fully sharp radius
MAX_STEPS = 70           # attention budget: humans had 30 s, i.e. ~70 fixations at their ~2.3 fixations/s
PERIPHERY_SLOPE = 2.5    # blur sigma (display px) per degree beyond the fovea; selected on dev (candidates 1.1, 2.5, 4): closest median fixation count to humans

CROWDING = 3.5           # agents D, E: crowding scramble, px per degree beyond the fovea; selected on dev (candidates 2.0, 3.5: both median 6 fixations vs human 7 on present trials; 3.5 closer on absent trials)
LANDING_SD = 0.10        # agent E: saccade landing error, SD as a fraction of saccade amplitude (~10% in the oculomotor literature)

MODEL = "claude-haiku-5-5"
SEED = 7
