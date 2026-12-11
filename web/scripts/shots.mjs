// Screenshot each tab of the demo for visual review. Usage: node scripts/shots.mjs <outdir> [url]
import { chromium } from "playwright";
const out = process.argv[2], url = process.argv[3] ?? "http://localhost:5199/";
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 1 });
const errs = []; p.on("pageerror", (e) => errs.push(e.message)); p.on("console", (m) => m.type() === "error" && errs.push(m.text()));
await p.goto(url); await p.waitForSelector(".replay", { timeout: 20000 });
await p.waitForTimeout(2500); await p.screenshot({ path: `${out}/1_replay_A.png` });
await p.click(`.story-name:has-text("Can't read the periphery")`); await p.waitForTimeout(500);
await p.keyboard.press("3"); await p.waitForTimeout(3500); await p.screenshot({ path: `${out}/2_replay_C.png` });
await p.keyboard.press("5"); await p.waitForTimeout(4500); await p.screenshot({ path: `${out}/2b_replay_E.png` });
await p.click("nav >> text=Compare all"); await p.waitForTimeout(5000); await p.screenshot({ path: `${out}/3_compare.png` });
await p.click("text=Attention maps"); await p.waitForTimeout(1200); await p.screenshot({ path: `${out}/4_maps.png` });
await p.click("text=Human − agent divergence"); await p.waitForTimeout(1200); await p.screenshot({ path: `${out}/5_diverge.png` });
await p.click("nav >> text=Benchmark"); await p.waitForTimeout(1200); await p.screenshot({ path: `${out}/6_bench.png`, fullPage: true });
await p.click("nav >> text=Redesign test"); await p.waitForTimeout(5000); await p.screenshot({ path: `${out}/7_redesign.png`, fullPage: true });
await p.click("nav >> text=Method"); await p.waitForTimeout(800); await p.screenshot({ path: `${out}/8_method.png`, fullPage: true });
console.log("errors:", errs.length ? errs : "none");
await b.close();
