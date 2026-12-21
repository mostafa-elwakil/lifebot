# Rakez video pack

Everything needed to produce a ~4-minute English explainer video about Rakez using **real screenshots** of the app, styled like the marketing site (SITE123 template 12272582 "Breathe & Balance": cream + sage, serif display type, arch frames).

## Start here

1. **`RAKEZ_VIDEO_SCRIPT.md`** — the deliverable: scene-by-scene script (timecodes, voiceover, on-screen text, exact image file per scene, motion notes, AI b-roll/image-to-video prompts), a clean voiceover read-through, a master prompt for an AI video assembler, the template style guide, and the full asset index.
2. **`shots/`** — real captures, no mockups:
   - 24 app + floating-widget captures (1280×800 windows and transparent widget PNGs), described in `shots/manifest.json`.
   - 13 restyled website captures (EN + AR, 1376×961).
3. **`assets/`** — 16:9 compositions built from the real captures: `cover-16x9.png`, `end-card-16x9.png`, `hero-app.png` (arch hero, also used by the website), `bg-cream-16x9.png`, `bg-sage-16x9.png`.

## Rebuilding

```bash
python video/capture_shots.py   # opens real Rakez windows with an isolated demo profile (needs a desktop session)
python video/make_assets.py     # rebuilds hero-app.png, cover, end card and backgrounds from shots/
```

`capture_shots.py` uses a demo profile only (sample tasks, no credentials, no network). `make_assets.py` needs Pillow and the Lora / Montserrat / Playfair Display font files in `%LOCALAPPDATA%\Temp\opencode\rakez-fonts`.
