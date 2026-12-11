# Web demo

React + TypeScript + Vite. It only replays recorded runs from `public/data` (made by `pipeline/analyze.py`); it never calls an AI.

```bash
npm install
npm run dev          # the app
# open http://localhost:5173/#story for the clean page used to record the video
node scripts/record_story.mjs "http://localhost:5173/#story" ../docs/demo_video.mp4   # needs ffmpeg and Playwright
```
