# Rakez — Product Video Script & Production Kit

**Format:** 16:9 (1920×1080), ~4:00, English voiceover, burned-in English on-screen text
**Look:** SITE123 template `12272582` "Breathe & Balance" — cream `#FAF9F6`, sage `#4A6B53` / `#588157`, soft `#F1F4EB`, serif display type with italic sage second lines, arched frames, soft sage/sand orbs, glass pill buttons.
**Rule of the edit:** every product visual is a **real capture** of the Rakez app or website (listed by exact file below). AI is used only for background b-roll, gentle camera motion and transitions — never to redraw the UI.

---

## 1. At a glance

| # | Timecode | Scene | Real assets used |
|---|---|---|---|
| 1 | 0:00–0:10 | Cold open / title | `video/assets/cover-16x9.png` |
| 2 | 0:10–0:30 | The promise | `video/assets/hero-app.png`, `website-hero-en.png` |
| 3 | 0:30–0:52 | Floating Pomodoro above every app | `widget-glass-pill.png`, `app-pomodoro-dark.png` |
| 4 | 0:52–1:16 | Four widget designs | `widget-glass-pill.png`, `widget-neon-card.png`, `widget-split-flip.png`, `widget-typewriter.png`, `app-settings-widget-dark.png` |
| 5 | 1:16–1:38 | Projects & tasks with live progress | `app-tasks-light.png`, `app-tasks-dark.png` |
| 6 | 1:38–1:58 | Hermes AI coach (online + offline) | `app-coach-dark.png` |
| 7 | 1:58–2:22 | Two-way sync: Joplin, Google Tasks, Notion, Calendar | `app-settings-integrations-dark.png`, `website-integrations-en.png` |
| 8 | 2:22–2:38 | Analytics, categories & streaks | `app-analytics-dark.png`, `app-analytics-light.png` |
| 9 | 2:38–3:00 | Themes, accents, backgrounds, opacity | `app-settings-appearance-dark.png`, `app-settings-appearance-light.png`, `app-settings-widget-light.png`, `widget-glass-pill-light.png`, `widget-neon-card-light.png` |
| 10 | 3:00–3:18 | Arabic RTL + English, instantly | `app-tasks-ar.png`, `app-settings-general-ar.png`, `website-hero-ar.png` |
| 11 | 3:18–3:40 | Cloud, Telegram, CLI/API, one-click updates | `app-settings-cloud-dark.png`, `app-settings-api-dark.png`, `app-settings-updates-dark.png` |
| 12 | 3:40–4:00 | Website, download & end card | `website-download-en.png`, `website-designs-en.png`, `video/assets/end-card-16x9.png` |

All paths are relative to `video/shots/` unless prefixed with `video/assets/` or `website/`.
Backgrounds for text-only moments: `video/assets/bg-cream-16x9.png`, `video/assets/bg-sage-16x9.png`.

---

## 2. Global style rules (apply to every scene)

**Palette (template 12272582)**

| Role | Hex |
|---|---|
| Page cream | `#FAF9F6` |
| Soft surface / alt sections | `#F1F4EB` |
| Footer / deepest sage tint | `#EAEEDF` |
| Primary sage | `#4A6B53` |
| Accent sage | `#588157` |
| Dark sage (italic display / emphasis) | `#3A5A40` |
| Soft sage (pills, orbs) | `#C0CFB2` |
| Hover sage | `#A5BA95` |
| Ink (headlines) | `#1F2E23` |
| Muted body text | `#4B6353` |
| Sand / terracotta accents | `#C9A98A` · `#E7D6C2` |
| White glass card | `#FFFFFF` at 72–92% opacity, 1px border `rgba(88,129,87,.18)` |

**Typography**

- Logo / wordmark: **Playfair Display** SemiBold (`#4A6B53`).
- Headlines: **Lora** SemiBold, tight tracking (−0.03em); the emotional second line in **Lora Italic**, sage `#4A6B53` (e.g. *"Let Rakez handle the rest."*).
- Kickers / labels / buttons: **Montserrat** SemiBold–Bold, uppercase, letter-spaced (`.16–.22em`), with a short 30px rule before the kicker.
- Arabic on-screen text: **Amiri** for headings, **Cairo** for body/labels.
- Never use blue/orange/navy template-wrapper colours — the real template is cream + sage.

**Layout & motion**

- Generous whitespace; one idea per scene; headline top-left or centred; real screenshot inside a rounded card (radius 22–28px) or inside an arch frame (`50% 50% 30px 30px / 44% 44% 30px 30px`).
- Soft sage and sand orbs drift slowly behind content (10–20s loops, 4–8% opacity change).
- Screenshot "camera": 100% → 106% slow push-in over the scene, or a gentle pan between two callout areas; never shake, never fast zoom.
- Transitions: 0.5–0.8s cross-dissolve or a soft cream wipe with a thin sage rule. No glitch/zoom-flash transitions.
- On-screen text: fade-up 12px over 0.5s, 0.2s after the VO line starts. Keep text to ≤ 7 words per card.
- Lower-third label chip: white glass pill, sage dot, Montserrat 600 — e.g. `● Floating Pomodoro`.
- Music: soft ambient piano / felt keys / light pads at −22 LUFS under VO (VO −16 LUFS), 70–80 BPM. Gentle "ding" on the timer and a soft whoosh on section transitions only.

---

## 3. Scene-by-scene script

### Scene 1 — Cold open / title
**0:00–0:10 · 10s**

**Visual:** `video/assets/cover-16x9.png` (1920×1080). Slow 100% → 104% push-in. The real floating widget inside the arch keeps its real look; animate the two chips ("4 cycles done", "Streak: 12 days") floating ±6px.

**On-screen text:** already baked into the cover:
`FOCUS & FLOW` · **Focus on what matters.** · *Let Rakez handle the rest.* · `Floating Pomodoro · Projects & tasks · AI coach`

**Voiceover:**
> Meet Rakez — one calm, local-first productivity system that keeps you focused on what matters, and quietly handles the rest.

**Motion & edit notes:** 0.4s fade in from cream `#FAF9F6`; after the line, hold 0.5s on the cover before dissolving to Scene 2. Sound: soft ambient pad enters, one gentle chime on "Rakez".

**AI prompt (image-to-video, start frame = `cover-16x9.png`):**
> Use this exact image as the first frame. Do not redraw, restyle, or change any text, logo, or UI element. Animate only: a very slow 4% camera push-in, soft sage and sand watercolour orbs drifting gently in the background, and the two small floating white chips bobbing up and down by a few pixels. Calm, airy, bright cream-and-sage aesthetic, natural light, 10 seconds, no text changes, no morphing.

---

### Scene 2 — The promise
**0:10–0:30 · 20s**

**Visual:** Open on `video/assets/bg-cream-16x9.png` with a centred kicker + headline. At "Rakez does the opposite", dissolve to `website-hero-en.png` (restyled real website hero, arch frame with real app screenshot). Then push in on the arch visual (`website/assets/hero-app.png` region) so the app window + dark Glass Pill widget + "This week 5h 00m" card fill the frame. Close on `website-hero-en.png` again.

**On-screen text:**
- `THE PROMISE`
- **One app. No account.** *Your data stays with you.*
- Small chip row: `Windows 10/11` · `Linux` · `Free` · `Offline-first`

**Voiceover:**
> Most productivity tools ask you to sign up, upload your life to someone else's cloud, and open five different apps. Rakez does the opposite. It's a single lightweight desktop app for Windows and Linux that brings your timer, tasks, projects, AI coach and sync together — and your data never leaves your computer.

**Motion & edit notes:** cross-dissolve (0.6s) at ~0:17. Slow push-in on the hero screenshot. The browser chrome is not visible in the capture (clean page screenshot) — frame it on `#FAF9F6` with a 28px rounded mask and soft shadow.

**AI prompt (b-roll, 4s, for the opening beat under the first sentence):**
> Minimal abstract b-roll in cream #FAF9F6 and sage green #588157: five translucent glass app icons drifting apart and dissolving into soft watercolour sage and sand orbs, then a single calm white rounded card settling in the centre. Bright, airy, soft daylight, shallow depth of field, no text, no logos, 16:9, slow gentle motion, 4 seconds.

---

### Scene 3 — Floating Pomodoro above every app
**0:30–0:52 · 22s**

**Visual:**
1. 0:30–0:36 — `widget-glass-pill.png` (real transparent capture) centred on `bg-cream-16x9.png`, scaled to ~70% width, with a soft drop shadow. Callout arrows/chips point to: progress ring `25%`, task `Design the landing p...`, category `Deep Work`, clock `18:42`, `FOCUS`, progress bar.
2. 0:36–0:46 — `app-pomodoro-dark.png` (real 1280×800 window capture) in a rounded card, slow push-in on the top half: task picker, `Focus (min): 25`, `Break (min): 5`, `Cycles completed: 0 (long break every 4)`, `Log finished focus to Google Calendar`, big green `Send Task to Floating Widget_Start` button.
3. 0:46–0:52 — back to `widget-glass-pill.png`, slightly larger, with the chip row `Pause · Reset · Switch task · Complete` fading in under it.

**On-screen text:**
- `FLOATING POMODORO` (kicker)
- **Always on top.** *Never in your way.*
- Callout chips: `25 / 5 min focus & break` · `Long break every 4 cycles` · `Sound + notifications` · `Live progress bar`

**Voiceover:**
> At the heart of Rakez is a Pomodoro timer that floats above every other app. Pick a task, choose your focus and break lengths, and send it to the widget. Focus, short break, long break every four cycles — with sound alerts, notifications and a live progress bar. Pause, reset, switch tasks, or finish a task right from the widget.

**Motion & edit notes:** widget pops in with a 0.4s scale 96%→100% + fade. Callout chips appear one per beat, connected by thin sage lines (1.5px). Keep the screenshot's real pixels crisp — scale by integer-friendly factors where possible and use Lanczos.

**AI prompt (image-to-video, start frame = `widget-glass-pill.png` on cream background):**
> Use the provided widget image as a fixed element. Do not alter, redraw, or re-letter any part of the widget UI. Animate only the surrounding background: slow-drifting soft sage and sand watercolour orbs on warm cream #FAF9F6, a faint breathing glow behind the widget, and a subtle shadow shift as if the widget floats a few millimetres above the surface. Calm, minimal, bright, 6 seconds, 16:9.

---

### Scene 4 — Four widget designs
**0:52–1:16 · 24s**

**Visual:** A four-beat showcase on `bg-sage-16x9.png` (so the dark widgets and the paper widget all read clearly). Each design appears centred on its own glass card, ~1.6s hold, with a soft slide-in from the right and a Montserrat label underneath:
1. `widget-glass-pill.png` — **Glass Pill** · *"Frosted glass, coloured rim, circular progress ring."*
2. `widget-neon-card.png` — **Neon Card** · *"Bold lime-on-charcoal with a neon outline."*
3. `widget-split-flip.png` — **Split Flip** · *"Flip-clock split layout in violet."*
4. `widget-typewriter.png` — **Typewriter (retro)** · *"A paper notepad that lists tasks in phases."*
5. Close (1:10–1:16) on `app-settings-widget-dark.png` — real Settings → Floating widget: `Style: Glass Pill`, `Color: Tokyo Night`, `Width 370 × Height 104`, `Opacity 95%`.

**On-screen text:**
- `FOUR DESIGNS` (kicker)
- **Pick the look of your timer.** *One click in Settings.*
- Labels: `Glass Pill` · `Neon Card` · `Split Flip` · `Typewriter`

**Voiceover:**
> And the widget doesn't have to look the same for everyone. Choose between four designs. Glass Pill: frosted glass with a progress ring. Neon Card: bold, bright and high contrast. Split Flip: a retro flip-clock layout. Or Typewriter: a paper notepad that lists your tasks in phases. Each one works in both dark and light themes, with its own size, background and opacity.

**Motion & edit notes:** hard cut on the beat between designs is fine here, but soften each entrance with a 0.35s fade + 20px slide. Sync the four design names to the VO. For Typewriter, add a tiny 1.03 push-in so the checklist is readable.

**AI prompt (transition sting, 1.5s, between designs):**
> Abstract cream-and-sage paper texture wipe: a soft brush of pale sage #C0CFB2 sweeping diagonally across a warm cream #FAF9F6 background with a thin dark-sage line #4A6B53 trailing behind it, 16:9, gentle, 1.5 seconds, no text.

---

### Scene 5 — Projects & tasks with live progress
**1:16–1:38 · 22s**

**Visual:**
1. 1:16–1:24 — `app-tasks-light.png` (real Paper-theme capture) in a rounded card on `bg-cream-16x9.png`. Push in on the project headers: `Website Redesign — 2/5 (40%)`, `Q4 Content Plan — 1/3 (33%)`, `Personal Health — 0/2 (0%)`, and the ungrouped section `1 open`.
2. 1:24–1:32 — `app-tasks-dark.png` (Tokyo Night) on `bg-sage-16x9.png`, slightly zoomed on the add-task bar, the action buttons (`New project`, `Delete`, `Move to project`, `Add`, `Delete done`) and the Joplin / Google Tasks sync buttons along the bottom.
3. 1:32–1:38 — split-screen: light on the left, dark on the right, same layout — showing it is the same app in two themes.

**On-screen text:**
- `PROJECTS & TASKS` (kicker)
- **Progress you can see.** *Every project, every task.*
- Chips: `2/5 · 40%` · `Grouped by project` · `Move or create projects inline` · `Enter to add · double-click to complete`

**Voiceover:**
> In the Tasks tab, your work is organised into projects with live progress. Every project header shows exactly how far along you are — like two of five tasks, forty percent. Group tasks under a project, move existing ones in, or create a new project on the spot. And deleting a project never deletes your tasks.

**Motion & edit notes:** highlight the percentage numbers with a soft sage underline drawn on (0.4s). The split-screen beat should land on "the same app in two themes" feel without extra VO — keep it purely visual.

**AI prompt:** not needed (use real captures). If a background is wanted for the split-screen: use `bg-cream-16x9.png` still.

---

### Scene 6 — Hermes AI coach (online + offline)
**1:38–1:58 · 20s**

**Visual:** `app-coach-dark.png` in a rounded card on `bg-cream-16x9.png`. Push in on the three mode tabs: `Morning Plan`, `Resolve Snag / Excuse`, `Daily Review`. Then pan down slightly to show the real offline output: `Rakez Morning Sequence (Hermes Protocol)` with `Phase 1 (Fresh Energy / High Friction)`, `Phase 2 (Moderate Energy / Execution)`, `Phase 3 (High Continuation Momentum)`, the `Rule: Begin Phase 1 before 1:00 PM...` line, and the footer `(offline mode — set GEMINI_API_KEY for AI plan)`. Overlay a small white glass chip: `Offline plan — no key needed` and a second chip `Gemini key = online coach`.

**On-screen text:**
- `HERMES AI COACH` (kicker)
- **A coach in your corner.** *Online with Gemini. Useful offline, too.*
- Tabs as text: `Morning Plan` · `Resolve Snag / Excuse` · `Daily Review`

**Voiceover:**
> Stuck? Hermes, the built-in AI coach, has your back. Ask for a morning plan, work through an excuse, or get a daily review. Connect a Gemini API key and Hermes runs online. Without one, it still gives you a genuinely useful offline plan built from your real tasks.

**Motion & edit notes:** emphasise the "offline mode" footer with a soft spotlight vignette (cream dim outside an ellipse) rather than a hard box.

**AI prompt (background b-roll, 5s, optional behind the callout chips):**
> Soft abstract morning light: warm cream room with gentle sage-green plant shadows swaying slowly on a pale wall, dust motes in a sunbeam, extremely soft focus, calm and airy, 16:9, 5 seconds, no people, no text.

---

### Scene 7 — Two-way sync: Joplin, Google Tasks, Notion, Calendar
**1:58–2:22 · 24s**

**Visual:**
1. 1:58–2:08 — `app-settings-integrations-dark.png` on `bg-sage-16x9.png`. Slow vertical pan from `Two-way sync with Google Tasks, Joplin and Notion` down through the Joplin card (`Base: http://127.0.0.1:41184`, `Folder: Projects/Lifebot/Tasks`, `Tags: task,lifebot`), the Google Calendar + Tasks card (`Authorize`, `Test connection`) and the Notion card (`Database ID`, `Test`, `Sync now`).
2. 2:08–2:16 — a clean 4-tile diagram on `bg-cream-16x9.png` built from the real integration names, with thin sage connector lines and arrows both ways: `Joplin` ⇄ `Rakez` ⇄ `Google Tasks`, `Notion`, and `Google Calendar` (one-way out for finished sessions). Tile colours: Joplin `#1560A8`, Google Tasks `#34A853`, Google Calendar `#1A73E8`, Notion `#1F2E23`, Rakez `#4A6B53`. (These are the same brand colours the website uses.)
3. 2:16–2:22 — `website-integrations-en.png` briefly, as proof it is documented on the site.

**On-screen text:**
- `TWO-WAY SYNC` (kicker)
- **One action. Every service.** *Change it once, it changes everywhere.*
- Chips: `Joplin` · `Google Tasks` · `Notion` · `Google Calendar`
- Sub-line: `Checked every 2 minutes, at startup, and on Sync now`

**Voiceover:**
> Rakez syncs in both directions with the tools you already use. Joplin, Google Tasks and Notion — add, edit, complete or delete a task once, and every connected service follows in the background. Complete a task in Google Tasks or tick Done in Notion, and Rakez marks it done locally. Finished focus sessions can even be logged to Google Calendar automatically.

**Motion & edit notes:** animate the diagram arrows as a continuous flowing dash (marching-ants, 1.2s loop, sage). Keep the real screenshot pan slow and linear; pause on `Sync now` when the VO says "in the background".

**AI prompt (optional diagram background):**
> Minimal cream #FAF9F6 backdrop with very soft sage #C0CFB2 and sand #E7D6C2 watercolour orbs in opposite corners, faint paper grain, lots of empty space in the centre for a diagram overlay, 16:9, static, bright and calm.

---

### Scene 8 — Analytics, categories & streaks
**2:22–2:38 · 16s**

**Visual:**
1. 2:22–2:30 — `app-analytics-dark.png` in a rounded card on `bg-cream-16x9.png`; push in on the stats lines: `Total sessions: 13 | Last 7d: 12`, `Focus minutes (7d): 300`, `Tasks: 3/11 done | Open: 8 | Streak: 7d`, and the `Minutes by category (7d)` bars (`Deep Work 125m`, `Scripting 75m`, `Exercise 25m`, `Project 25m`, `Admin 25m`, `Ops 25m`).
2. 2:30–2:38 — cut to `app-analytics-light.png` (Paper theme), same framing, then both shrink into two cards side-by-side.

**On-screen text:**
- `ANALYTICS` (kicker)
- **See where your attention goes.** *7 days, categories, streak.*
- Three big serif numbers counting up: `300 min` · `7-day streak` · `3/11 tasks`

**Voiceover:**
> Analytics turns all of that into insight: focus minutes over the last seven days, time per category, completed tasks and your current streak — so you can see where your attention actually goes.

**Motion & edit notes:** the three big numbers count up in Lora SemiBold, ink `#1F2E23` with the unit in sage italic. Keep the real screenshot visible behind/beside them — the numbers are only a graphic echo of the screenshot, never a replacement.

**AI prompt:** not needed.

---

### Scene 9 — Themes, accents, backgrounds, opacity
**2:38–3:00 · 22s**

**Visual:** Fast, satisfying before/after montage:
1. 2:38–2:46 — `app-settings-appearance-dark.png` then `app-settings-appearance-light.png` (same crop, cross-dissolve 0.4s) showing `Theme: Dark (Tokyo Night)` → `Light (Paper)` and `Accent color: Tokyo Blue`. Push in on the Theme + Accent controls.
2. 2:46–2:52 — `app-settings-widget-light.png` (real Settings → Floating widget in Paper theme).
3. 2:52–2:57 — `widget-glass-pill-light.png` → `widget-neon-card-light.png` → `widget-glass-pill.png` → `widget-neon-card.png` in a 2×2 grid on `bg-cream-16x9.png`: light and dark versions of the widget designs.
4. 2:57–3:00 — pull back to a full grid of all six widget captures: `widget-glass-pill.png`, `widget-neon-card.png`, `widget-split-flip.png`, `widget-typewriter.png`, `widget-glass-pill-light.png`, `widget-neon-card-light.png`.

**On-screen text:**
- `MAKE IT YOURS` (kicker)
- **Dark or light.** *Your accent, your size, your opacity.*
- Labels: `Dark · Tokyo Night` · `Light · Paper` · `Accent colour` · `Widget size` · `Opacity`

**Voiceover:**
> Make Rakez feel like yours. Switch between Dark Tokyo Night and Light Paper for both the dashboard and the widget. Pick a custom accent colour, resize the widget, change its background or dial its opacity up and down — and changes preview and save immediately.

**Motion & edit notes:** the 2×2/3×2 widget grid is the visual climax of the "multiple designs" story — give it a clean staggered pop-in (60ms between tiles) on the beat "widget". Cross-dissolves between dark/light must be frame-aligned (same crop, same size).

**AI prompt (transition, 1s):**
> A soft radial ripple of pale sage #C0CFB2 spreading across warm cream #FAF9F6, like a watercolour drop on paper, 16:9, 1 second, no text, gentle.

---

### Scene 10 — Arabic RTL + English, instantly
**3:00–3:18 · 18s**

**Visual:**
1. 3:00–3:08 — `app-tasks-ar.png` (real Arabic RTL capture) in a rounded card on `bg-cream-16x9.png`. Let the viewer read the mirrored layout: `ركّز — نظام الإنتاجية` top-right, tabs right-to-left (`بومودورو`, `المهام`, `مدرب Hermes`, `التحليلات`, `الإعدادات`), project headers and tasks right-aligned, buttons mirrored.
2. 3:08–3:13 — `app-settings-general-ar.png` (real Arabic Settings → General), push in on the language control.
3. 3:13–3:18 — `website-hero-ar.png` (restyled real Arabic website hero, Amiri display type, arch-framed real app screenshot, `٤` widget designs / `١٤٣` automated tests stat strip).

**On-screen text:**
- `ENGLISH ⇄ العربية` (kicker)
- **Bilingual to the core.** *Instant switch. Full RTL. No restart.*
- Small note: `Same switch in the CLI: python -m cli.app --lang ar projects`

**Voiceover:**
> Rakez speaks Arabic and English. Switch language in Settings and the window, the widget and every message flip instantly — right to left for Arabic — with no restart. It's there in the command line too.

**Motion & edit notes:** for the Arabic app card, use a subtle right-to-left wipe reveal (0.5s) to mirror the reading direction. Keep Arabic on-screen headings in Amiri and labels in Cairo. Do not italicise Arabic.

**AI prompt (background, 4s):**
> Elegant abstract cream #FAF9F6 background with delicate geometric arabesque line pattern in very pale sage #C0CFB2 at 15% opacity, slow parallax drift, soft sand-coloured orb in the lower corner, 16:9, calm, 4 seconds, no text.

---

### Scene 11 — Cloud, Telegram, CLI/API, one-click updates
**3:18–3:40 · 22s**

**Visual:** Four quick cards on `bg-sage-16x9.png`, each a real Settings capture in a rounded card with a white glass label chip:
1. 3:18–3:24 — `app-settings-cloud-dark.png` — chip `Optional · self-hosted Cloud` · sub-line `Local by default · Google or GitHub sign-in · server/ with Docker`.
2. 3:24–3:30 — `app-settings-api-dark.png` — chip `Local HTTP API + API keys` · sub-line `Port · Bearer token · Start / Test / Copy URL`.
3. 3:30–3:35 — `app-settings-updates-dark.png` — chip `One-click updates` · sub-line `Download & Install from inside the app`.
4. 3:35–3:40 — a clean terminal-style glass card on cream listing real CLI commands in `Cascadia Mono` / `Consolas`:
   `python -m cli.app list` · `add "Design the landing page" -p Website` · `projects` · `stats --days 7` · `sync` · `serve --port 8765` · `--lang ar projects`
   Plus a floating chip: `Telegram bot · /add · /done 3 · /tasks · /report · daily report`.

**On-screen text:**
- `BEYOND THE CORE` (kicker)
- **Extras that respect your time.** *Optional. Self-hosted. Yours.*

**Voiceover:**
> Beyond the core: optional, self-hosted cloud sync across your devices with Google or GitHub sign-in. A Telegram bot that sends daily reports and lets you add or finish tasks from your phone. A full command-line interface, and a local HTTP API for your own scripts. And one-click updates from inside the app.

**Motion & edit notes:** card swap every ~5s with a soft cream wipe; the terminal card types out its commands (40ms/char) rather than showing them all at once. Keep the real Settings captures at ≥55% width so they remain legible.

**AI prompt:** not needed (real captures + simple typographic terminal card). Optional 1s wipe: same sage paper wipe as Scene 4.

---

### Scene 12 — Website, download & end card
**3:40–4:00 · 20s**

**Visual:**
1. 3:40–3:46 — `website-download-en.png` (restyled real website download section: `Ready to start?`, `Download installer 2.5.1`, `Run from source`, `Version 2.5.1 · Size 74 MB · Released 13 December 2026 · Publisher Mostafa Elwakil`, `Windows 10/11 — 64-bit`, `Linux x86_64 — .deb or tarball`, `No Python or dependencies`, `Fully offline capable`, `Built-in automatic updates`).
2. 3:46–3:50 — `website-designs-en.png` briefly (the live widget design demo on the site) and a small chip `mostafa-elwakil.github.io/lifebot · /ar/`.
3. 3:50–4:00 — `video/assets/end-card-16x9.png` (1920×1080) with a gentle push-in and the real floating widget at the top.

**On-screen text:** baked into the end card:
`START YOUR FIRST SESSION` · **Focus on what matters.** · *Let Rakez handle the rest.* · `Download free at mostafa-elwakil.github.io/lifebot` · `Windows 10/11 & Linux · Free · No sign-up · Your data stays with you` · `github.com/mostafa-elwakil/lifebot`

**Voiceover:**
> Rakez is free, open source, and takes no sign-up. Download the Windows installer or the Linux package, and your data stays in your own folder. Explore every feature at mostafa-elwakil.github.io slash lifebot — in English or Arabic. Focus on what matters. Let Rakez handle the rest.

**Motion & edit notes:** final line ("Focus on what matters. Let Rakez handle the rest.") lands on the end card, music resolves on a soft piano chord, hold the end card for 1.5s with the URL fully readable, then fade to cream.

**AI prompt (image-to-video, start frame = `end-card-16x9.png`):**
> Use this exact image as the first frame. Do not redraw or change any text or logo. Animate only: a very slow 3% camera push-in, soft sage and sand orbs breathing in the background, and the floating widget at the top casting a gently shifting soft shadow. Bright cream-and-sage calm aesthetic, 8 seconds, 16:9.

---

## 4. Clean voiceover read-through (~540 words, ~4:00 at a calm 135 wpm)

> Meet Rakez — one calm, local-first productivity system that keeps you focused on what matters, and quietly handles the rest.
>
> Most productivity tools ask you to sign up, upload your life to someone else's cloud, and open five different apps. Rakez does the opposite. It's a single lightweight desktop app for Windows and Linux that brings your timer, tasks, projects, AI coach and sync together — and your data never leaves your computer.
>
> At the heart of Rakez is a Pomodoro timer that floats above every other app. Pick a task, choose your focus and break lengths, and send it to the widget. Focus, short break, long break every four cycles — with sound alerts, notifications and a live progress bar. Pause, reset, switch tasks, or finish a task right from the widget.
>
> And the widget doesn't have to look the same for everyone. Choose between four designs. Glass Pill: frosted glass with a progress ring. Neon Card: bold, bright and high contrast. Split Flip: a retro flip-clock layout. Or Typewriter: a paper notepad that lists your tasks in phases. Each one works in both dark and light themes, with its own size, background and opacity.
>
> In the Tasks tab, your work is organised into projects with live progress. Every project header shows exactly how far along you are — like two of five tasks, forty percent. Group tasks under a project, move existing ones in, or create a new project on the spot. And deleting a project never deletes your tasks.
>
> Stuck? Hermes, the built-in AI coach, has your back. Ask for a morning plan, work through an excuse, or get a daily review. Connect a Gemini API key and Hermes runs online. Without one, it still gives you a genuinely useful offline plan built from your real tasks.
>
> Rakez syncs in both directions with the tools you already use. Joplin, Google Tasks and Notion — add, edit, complete or delete a task once, and every connected service follows in the background. Complete a task in Google Tasks or tick Done in Notion, and Rakez marks it done locally. Finished focus sessions can even be logged to Google Calendar automatically.
>
> Analytics turns all of that into insight: focus minutes over the last seven days, time per category, completed tasks and your current streak — so you can see where your attention actually goes.
>
> Make Rakez feel like yours. Switch between Dark Tokyo Night and Light Paper for both the dashboard and the widget. Pick a custom accent colour, resize the widget, change its background or dial its opacity up and down — and changes preview and save immediately.
>
> Rakez speaks Arabic and English. Switch language in Settings and the window, the widget and every message flip instantly — right to left for Arabic — with no restart. It's there in the command line too.
>
> Beyond the core: optional, self-hosted cloud sync across your devices with Google or GitHub sign-in. A Telegram bot that sends daily reports and lets you add or finish tasks from your phone. A full command-line interface, and a local HTTP API for your own scripts. And one-click updates from inside the app.
>
> Rakez is free, open source, and takes no sign-up. Download the Windows installer or the Linux package, and your data stays in your own folder. Explore every feature at mostafa-elwakil.github.io slash lifebot — in English or Arabic. Focus on what matters. Let Rakez handle the rest.

---

## 5. Master prompt for an AI video assembler

Paste this together with the script above and the `video/` folder:

> You are assembling a 4-minute, 16:9 product explainer video for **Rakez**, a calm, local-first productivity desktop app. Use the scene table in `RAKEZ_VIDEO_SCRIPT.md` exactly: every timecode, every on-screen text line and every voiceover line. Use the **exact real screenshot files** named in each scene — never generate, redraw or substitute product UI. Place screenshots in rounded cards (radius 26px) with soft shadows on the cream `#FAF9F6` / sage `#F1F4EB` backgrounds from `video/assets/`. Add only slow push-ins (100%→106%), gentle pans, soft cross-dissolves and drifting sage/sand watercolour orbs. Typography: Lora SemiBold for headlines, Lora Italic in sage `#4A6B53` for the second headline line, Montserrat Bold uppercase letter-spaced kickers with a short rule, Playfair Display for the Rakez wordmark; for Arabic use Amiri headings and Cairo labels. Palette strictly cream `#FAF9F6`, soft `#F1F4EB`, footer `#EAEEDF`, primary `#4A6B53`, accent `#588157`, ink `#1F2E23`, muted `#4B6353`, soft sage `#C0CFB2`, sand `#C9A98A` / `#E7D6C2`. Voiceover: calm, warm, unhurried English narration at ~135 wpm synced to each scene's word count. Music: soft ambient piano/pads at −22 LUFS under VO at −16 LUFS. No glitch transitions, no neon blue/orange palette, no mockups.

---

## 6. Asset index

### Real app captures (`video/shots/`, 1280×800 window or transparent widget PNG)

| File | Shows | Used in |
|---|---|---|
| `app-pomodoro-dark.png` | Pomodoro tab, dark: task picker, 25/5 min, long break every 4, Calendar logging checkbox, green start button | 3 |
| `app-pomodoro-light.png` | Same tab in Light (Paper) theme | spare / B-roll |
| `app-tasks-dark.png` | Tasks tab, dark: projects with progress, add-task bar, sync buttons | 5 |
| `app-tasks-light.png` | Tasks tab, light: projects with progress, grouped tasks | 5 |
| `app-tasks-ar.png` | Tasks tab, Arabic RTL, light | 10 |
| `app-coach-dark.png` | Hermes AI Coach: Morning Plan / Resolve Snag / Daily Review, offline morning sequence | 6 |
| `app-analytics-dark.png` | Analytics, dark: sessions, 7-day focus minutes, tasks, streak, category bars | 8 |
| `app-analytics-light.png` | Analytics, light | 8 |
| `app-settings-appearance-dark.png` | Settings → Appearance: Theme + Accent colour | 9 |
| `app-settings-appearance-light.png` | Same, Light (Paper) | 9 |
| `app-settings-widget-dark.png` | Settings → Floating widget: size, Style, Color, Opacity | 4 |
| `app-settings-widget-light.png` | Same, light | 9 |
| `app-settings-integrations-dark.png` | Settings → Integrations: two-way toggle, Joplin, Google Calendar + Tasks, Notion | 7 |
| `app-settings-api-dark.png` | Settings → API keys / local HTTP server | 11 |
| `app-settings-cloud-dark.png` | Settings → Cloud (optional sign-in) | 11 |
| `app-settings-updates-dark.png` | Settings → Updates | 11 |
| `app-settings-general-dark.png` | Settings → General | spare |
| `app-settings-general-ar.png` | Settings → General in Arabic RTL | 10 |
| `widget-glass-pill.png` | Floating widget, Glass Pill, dark: ring 25%, task, Deep Work, 18:42, controls | 1, 2, 3, 4, 9 |
| `widget-glass-pill-light.png` | Glass Pill, light | 9 |
| `widget-neon-card.png` | Neon Card, dark (lime on charcoal) | 4, 9 |
| `widget-neon-card-light.png` | Neon Card, light | 9 |
| `widget-split-flip.png` | Split Flip, dark (violet flip-clock split) | 4, 9 |
| `widget-typewriter.png` | Typewriter / retro, paper notepad with phased task checklist + key bar | 4, 9 |

`manifest.json` in the same folder records state, language, theme and description for every capture.

### Restyled website captures (`video/shots/`, 1376×961 browser exports)

| File | Shows | Used in |
|---|---|---|
| `website-hero-en.png` | English hero: serif headline + italic sage line, arch-framed real app image, floating chips, stat strip (143 tests) | 2 |
| `website-features-en.png` | Features grid | spare |
| `website-designs-en.png` | Interactive widget design tabs (Glass Pill / Neon Card / Split Flip / Typewriter) | 12 |
| `website-how-en.png` | How it works steps | spare |
| `website-integrations-en.png` | Integrations section | 7 |
| `website-download-en.png` | Download section: version 2.5.1, 74 MB, Windows & Linux facts | 12 |
| `website-faq-en.png` | FAQ | spare |
| `website-cta-en.png` | CTA band + footer | spare |
| `website-hero-ar.png` | Arabic hero (RTL, Amiri display type, arch image, stat strip ٤ / ١٤٣) | 10 |
| `website-features-ar.png` | Arabic features | spare |
| `website-designs-ar.png` | Arabic widget designs demo | spare |
| `website-download-ar.png` | Arabic download section | spare |
| `website-footer-ar.png` | Arabic CTA + footer | spare |

### Composed assets (`video/assets/`, 1920×1080 unless noted)

| File | What it is | Used in |
|---|---|---|
| `cover-16x9.png` | Cover / thumbnail: title lockup, real arch hero, floating chips | 1 |
| `hero-app.png` (1120×1260, same file as `website/assets/hero-app.png`) | Arch-ready composition from `app-tasks-light.png` + `widget-glass-pill.png` + weekly summary card | 2 |
| `end-card-16x9.png` | Closing card: real widget, title, download pill, platform line, GitHub URL | 12 |
| `bg-cream-16x9.png` | Clean cream/sage/sand orb background for text + screenshot scenes | 2, 3, 5, 6, 7, 8, 9, 10 |
| `bg-sage-16x9.png` | Slightly deeper sage-tinted orb background | 4, 5, 7, 11 |

### Regenerating assets

```bash
python video/capture_shots.py    # re-captures the 24 real app/widget shots (opens real windows; not offscreen)
python video/make_assets.py      # rebuilds hero-app.png, cover, end card and backgrounds from those shots
```

`make_assets.py` reads fonts from `%LOCALAPPDATA%\Temp\opencode\rakez-fonts` (Lora, Montserrat, Playfair Display) and Pillow; the website itself loads its fonts from Google Fonts.

---

## 7. Production checklist

- [ ] Record VO with the clean read-through (§4) and align each line to its scene timecode.
- [ ] Lay real captures on the timeline in the order of §1; apply rounded masks + soft shadows.
- [ ] Add the four widget-design labels and the Scene 7 sync diagram from real brand names/colours.
- [ ] Add on-screen kickers/headlines in Lora / Lora Italic / Montserrat (Amiri + Cairo for Arabic text).
- [ ] Add only the AI b-roll / transitions that help (cover motion, orbs, paper wipe, ripple); keep UI pixels untouched.
- [ ] Mix music to −22 LUFS, VO to −16 LUFS; check the end card URL is on screen ≥ 2.5s.
- [ ] Export H.264 1920×1080 30fps, AAC 192 kbps; verify all on-screen claims against the app (version 2.5.1, 74 MB, 4 widget designs, 143 tests).
