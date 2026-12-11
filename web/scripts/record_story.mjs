// Records the clean, letter-free 1080p walkthrough from the #story page (English subtitles, no voice).
// Usage: node scripts/record_story.mjs <url> <out.mp4>     e.g. http://[::1]:5199/#story ../demo_video.mp4
import { chromium } from "playwright";
import { mkdirSync, readdirSync, rmSync } from "node:fs";
import { execFileSync } from "node:child_process";
import path from "node:path";

const url = process.argv[2] ?? "http://[::1]:5199/#story";
const out = process.argv[3] ?? "demo.mp4";
// seconds on screen per scene: title, person, 5 steps, variety, 3 side-by-sides, numbers, limit, end
const DUR = [6, 9, 11.5, 13.5, 11.5, 13.5, 15, 12, 9.5, 9.5, 11, 9, 8, 6.5];

const tmp = path.resolve("video_tmp");
rmSync(tmp, { recursive: true, force: true }); mkdirSync(tmp);
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, recordVideo: { dir: tmp, size: { width: 1920, height: 1080 } } });
const page = await ctx.newPage();
await page.goto(url);
await page.waitForSelector(".story-page", { timeout: 20000 });
await page.waitForTimeout(800);
const t0 = Date.now();
for (let i = 0; i < DUR.length; i++) {
  await page.evaluate((n) => window.__scene(n), i);
  await page.waitForTimeout(DUR[i] * 1000);
}
const lead = 0.8;   // trim the blank page before the first scene
await ctx.close(); await browser.close();
const webm = readdirSync(tmp).find((f) => f.endsWith(".webm"));
execFileSync("ffmpeg", ["-y", "-ss", String(lead), "-i", path.join(tmp, webm), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
  "-preset", "slow", "-movflags", "+faststart", out], { stdio: "inherit" });
rmSync(tmp, { recursive: true, force: true });
console.log("wrote", out, "scenes", ((Date.now() - t0) / 1000).toFixed(1), "s");
