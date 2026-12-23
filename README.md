<div align="center">

<img src="assets/logo.svg" width="88" alt="Rakez logo" />

# Rakez ركّز
**A complete personal productivity system: floating Pomodoro + tasks and projects + AI coach + automatic Joplin, Google Tasks and Notion sync.**

[![Release](https://img.shields.io/github/v/release/mostafa-elwakil/lifebot?label=latest&color=7aa2f7)](https://github.com/mostafa-elwakil/lifebot/releases/latest)
[![Build](https://github.com/mostafa-elwakil/lifebot/actions/workflows/build-windows.yml/badge.svg)](https://github.com/mostafa-elwakil/lifebot/actions/workflows/build-windows.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-9ece6a)](#-download)

**🌐 [العربية](README.ar.md) · [English](README.md)**

[Download](#-download) · [Features](#-features) · [Website](#-website) · [Troubleshooting](#-troubleshooting)

</div>

---

## ✨ Features

### ⏱️ A floating Pomodoro above every app
- Always-on-top timer with several designs: **Glass Pill / Neon Card / Split Flip / Typewriter**.
- Focus periods + automatic short/long breaks (long break every 4 cycles), sound alerts, notifications, and a live progress bar.
- Play/pause, reset, and switch tasks right from the widget.

### 🖥️ Notch mode, clipboard shelf & phone companion
- **Notch mode**: turn the widget into a slim top-center bar that expands on hover to show the full timer card, inline quick-add and notices. Toggle it in **Settings → Floating widget**.
- **Global shortcuts**: `Ctrl+Alt+N` opens quick add and `Ctrl+Alt+V` opens clipboard history from any app on Windows; both are customizable and can be disabled in **Settings → General**. In-app shortcuts always work, and a warning appears if Windows or another app already owns a combination.
- **Encrypted clipboard history**: searchable local clipboard shelf with pinning and *Clear unpinned*. On Windows the text is encrypted at rest with the current user's DPAPI key, and copies flagged by password managers are skipped.
- **Phone companion over Wi-Fi**: press **📱 Phone** in the header (or the tray menu), scan the QR code with your phone and manage tasks, view focus stats and start/pause/reset the timer from the browser — no app or account needed. Every URL carries a random session token, and the server stops when the dialog closes.
- **Live ticker**: push a one-line status message to the widget/notch from a script, CI job or API; it expires automatically.

### 🕳️ Rakez Notch — standalone NotchPixel-style shell
- A separate Windows app (`run_rakez_notch.py`, builds to `dist/RakezNotch/RakezNotch.exe`) that lives as a top-center notch/island overlay modelled on NotchPixel: a 400 px dark card with a blurred album-art music card, a 40 px icon toolbar of **11 tabs** (Music, Web, Notifications, Shelf, Clipboard, Widgets, **Rakez**, Controls, Launcher, Deck, Call) and a gear that opens a separate **800×740 settings window** with 16 pages (General, Accessibility, Appearance, Island, Taskbar, Panels, Widgets, Rakez, Wallpaper, Calls, Streaming, Gaming, AI agents, Tools, Keys, About), live preview and search.
- **Music**: now-playing from Windows media sessions (SMTC) with artwork, blurred album tint on the card, seek and volume. **Web**: quick sites and the Rakez dashboard. **Notifications**: live Windows toasts with clear-all. **Shelf**: drag files onto the notch or upload them from your phone through a token-protected page with a QR code.
- **Clipboard**: searchable clipboard history with snippets and grid/list toggle. **Widgets**: calendar, focus timer (shared with the main Rakez timer), weather and live CPU/GPU/RAM stats. **Controls**: brightness and volume pill sliders, Wi-Fi/Bluetooth/Night light/Focus/Mute/Battery tiles and power mode switch.
- **Launcher**: screenshot, snip and screen recording plus configurable app slots. **Deck**: phone control deck with QR code. **Call**: mic mute, audio devices, camera preview and call presets.
- **Rakez built in**: the sparkle tab embeds full Rakez inside the notch — **Tasks** (quick add with category/priority/project, make current, mark done, clear done, delete), **Projects** (create/delete with live progress), **Focus** (inline Pomodoro timer with duration steppers, cycle counter and automatic session logging), **Coach** (morning plan, daily review, unblock a snag via Gemini or offline), **Stats** (today chips, 7-day focus chart, category breakdown and recent sessions), **Reminders** (add, snooze 5 min, complete, delete) and **Sync** (status for Gemini coach, Joplin, Notion, Google Tasks, Telegram and Rakez Cloud, manual sync, dashboard/settings shortcuts). The Web tab's `rakez` shortcut and the tray menu jump straight to this tab; **Settings → Rakez** holds the Gemini key, focus lengths, sync credentials and resting-pill options.
- **Resting pill**: compact black pill at the top edge that expands on hover into the full card; in hidden mode the window stays fully transparent and click-through until the mouse dwells on the tiny top-centre hotspot under the webcam (on by default). It can also show the running focus countdown and the current task, rotating through the open tasks every few seconds (**Settings → Rakez**).
- Six themes (`black`, `glass`, `graphite`, `ocean`, `rose`, `sand`), notch/island styles, per-app rules, fullscreen-game strip mode, global hotkeys, optional custom taskbar and system tray.
- Local HTTP API (`--api`, port `8773`) and CLI: `python -m cli.app notch status|tile|clear-tiles|notify|ticker|remind|reminders|run`.

### 📁 Projects with progress
- Create **projects**, put tasks inside them, and get the progress automatically: `2/5 (40%)`.
- Tasks are grouped under each project header, plus a section for ungrouped tasks.
- Move an existing task into a project, or create a new project from the same dialog.
- Deleting a project keeps its tasks — they simply become ungrouped.

### 🧠 Hermes AI coach
- A morning plan, help resolving excuses, and a daily review.
- Works with **Gemini** when you add a key; without one it offers a genuinely useful **Offline** mode.

### 🔄 Two-way sync with Joplin, Google Tasks and Notion
- **One action, every service**: adding, editing, completing, reopening or deleting a task updates every connected service in the background — from the GUI, the floating widget, the CLI or the local API.
- **The reverse works too**: complete a task in Google Tasks, Joplin or Notion and Rakez marks it done locally, then tells the remaining services (checked every 2 minutes, plus at startup and on **Sync now**).
- **Joplin**: your tasks show up instantly in `Projects/Lifebot/Tasks` with tags and a due date, and you can pull Joplin to-dos into the app (Pull button + automatically on startup). The `dedupe` command cleans up duplicates.
- **Google Tasks**: every task is pushed automatically (no duplicate copies), and completions/reopens/deletions follow through in both directions.
- **Notion**: a database of your choice receives the tasks with `Done`, `Category`, `Priority`, `Project` and `Completed at` properties; Rakez creates the properties it needs on the first sync. Ticking `Done` in Notion completes the task in Rakez.
- **Google Calendar**: finished focus sessions are logged as events automatically.
- **Sync now** pulls remote completions and backfills everything in one click, and **Test connection** really checks your permissions with friendly, actionable errors.
- Prefer manual control? Turn off **Two-way sync** in **Settings → Integrations**.

### ☁️ Optional cloud sync (Rakez Cloud)
- **Local by default and fully offline**: Rakez never needs an account — it keeps using its own local database, and signing in is a choice you can turn on or off at any time.
- Sign in with **Google or GitHub** from **Settings → ☁️ Cloud** to keep tasks, projects and focus history in sync across your devices.
- **Self-hosted server included**: `server/` uses only the Python standard library and ships with a `Dockerfile`, `docker-compose.yml` and a full VPS guide in [`docs/CLOUD.md`](docs/CLOUD.md).
- Conflict handling is last-write-wins with tombstones, so a delete on one device is never undone by another; no duplicates in the focus history.

### 📊 Analytics and progress
- Focus minutes over the last 7 days, minutes per category, streak, and completed tasks.

### 🎨 Light and dark themes
- **Dark (Tokyo Night)** and **Light (Paper)** themes for both the dashboard and the widget.
- Custom accent color, widget size, opacity, and background (including light backgrounds).

### ⬆️ One-click updates
- The app checks GitHub Releases on startup; **Download & Install update** downloads the installer with a progress bar, installs it, and closes the app — no release page needed.

### 💻 CLI + local API
- Everything is available from the terminal (add/complete/stats/projects/sync).
- A local HTTP API for integrations, protectable with a bearer token and startable from **Settings → 🌐 API**.

### 🌐 Arabic and English UI
- Switch language in **Settings → ⚙️ General** — the window, the widget, and every message change instantly with no restart.
- English is the default; Arabic can be picked manually or automatically from the system language on first run.
- The same switch exists in the CLI: `python -m cli.app --lang ar projects`.

### ✈️ Telegram bot
- **Ready-made reports**: what you finished today, the remaining tasks, per-project progress, and focus minutes.
- **Automatic daily report** at the hour you choose (default 8 PM).
- **Instant notification** whenever a task is completed — from the app or the floating widget.
- **Full control from your phone**: `/add title` to add a task, `/done 3` to finish task number 3, `/tasks`, `/projects`, `/report`.
- Any plain message to the bot becomes a new task, and `/add title | project` puts it inside a project.
- Runs as background long polling, so it never freezes or slows the UI.

---

## 📥 Download

> **Windows 10/11** — no Python required.

[**⬇️ Download the latest release (Rakez-Setup.exe)**](https://github.com/mostafa-elwakil/lifebot/releases/latest)

1. Download the installer and run it (optionally create a desktop shortcut).
2. Open Rakez — your data is stored in `%APPDATA%\Rakez\data`.
3. Future updates are one click away: **Settings → Check for updates → Download & Install**.

> Note: the installer is Authenticode-signed by **Mostafa Elwakil** with a self-signed certificate, so Windows
> SmartScreen can still show "Unknown publisher" on a PC that never trusted it. Press **More info → Run anyway**;
> you can verify the signature in the file properties (Digital Signatures tab). See `packaging/SIGNING.md`.

### 🐧 Linux

Every release also ships `Rakez-<version>-linux-x86_64.tar.gz` and `rakez_<version>_amd64.deb` (x86_64).

```bash
# Debian / Ubuntu
sudo apt install ./rakez_<version>_amd64.deb
rakez

# Portable tarball
tar -xzf Rakez-<version>-linux-x86_64.tar.gz
cd Rakez-<version>-linux-x86_64
./install.sh        # or just run ./Rakez
```

Qt 6 needs `libxcb-cursor0` (plus the usual X11/Wayland libraries). Data lives in
`~/.local/share/Rakez/data`. To build it yourself: `bash packaging/build_linux.sh && bash packaging/package_linux.sh`.

---

## 🌐 Website

Marketing site (GitHub Pages): **https://mostafa-elwakil.github.io/lifebot/** — Arabic version: **/ar/**

Source in [`website/`](website) — an English page at the root and an Arabic RTL page under `ar/`, with a language switch, a calm cream-and-sage design (serif display type, arch hero, glass cards), and automatic download of the latest release.

---

## 🚀 Run from source | Quickstart

```bash
git clone https://github.com/mostafa-elwakil/lifebot.git
cd lifebot
pip install -r requirements.txt
cp .env.example .env        # optional — fill in what you need
python run_lifebot.py       # GUI
python run_rakez_notch.py   # Rakez Notch (standalone NotchPixel-style shell)
```

Try the CLI:

```bash
python -m cli.app list
python -m cli.app add "Design the landing page" --project Website --priority high
python -m cli.app projects
python -m cli.app stats --days 7
python -m cli.app google-test          # check the Google connection
python -m pytest tests -q              # 176 tests
```

---

## ⚙️ Configuration

### `.env` variables (all optional)

```env
GEMINI_API_KEY=            # Hermes coach online (offline mode without it)
JOPLIN_TOKEN=              # Joplin Desktop → Settings → Web Clipper
JOPLIN_BASE_URL=http://127.0.0.1:41184
GOOGLE_CLIENT_ID=          # from Google Cloud Console (Desktop app)
GOOGLE_CLIENT_SECRET=
API_TOKEN=                 # protects the local HTTP API (Bearer)
TELEGRAM_BOT_TOKEN=        # bot token from @BotFather (optional)
TELEGRAM_CHAT_ID=          # your Telegram chat ID (optional)
NOTION_TOKEN=              # Internal Integration Secret (optional)
NOTION_DATABASE_ID=        # target Notion database (optional)
```

### `config/config.yaml`

```yaml
joplin:
  base_url: "http://127.0.0.1:41184"
  token: "YOUR_JOPLIN_TOKEN"
  folder_name: "Projects/Lifebot/Tasks"   # nested paths supported, missing ones created
  tags: "task,lifebot"                    # tags for Kanban boards
```

> Joplin requires **Joplin Desktop to be open** (Web Clipper on port `41184`). The Synchronise button is not needed to create notes.

### Connecting Google (Calendar + Tasks)

1. [Google Cloud Console](https://console.cloud.google.com) → new project.
2. Enable **Google Calendar API** and **Google Tasks API**.
3. **OAuth consent screen** → External → add your email under **Test users**.
4. **Credentials → Create OAuth client ID → Desktop app** → copy the Client ID + Secret.
5. Inside Rakez → **Settings → 🌐 API**: paste both values → **💾 Save settings**, then open **Integrations → 🔓 Authorize** → **🔌 Test connection**.

> ⚠️ If you see **"Access blocked: Rakez has not completed verification"**, your account is not a Test user. Add it under OAuth consent screen → Test users. The app shows these steps automatically.
>
> In Testing mode the token expires every 7 days. For a permanent fix: **Publish app** → In production (the “unverified” screen is normal for a personal app).

### Connecting Telegram (reports + remote tasks)

1. Open [@BotFather](https://t.me/BotFather) in Telegram → `/newbot` → copy the **Token**.
2. In Rakez → **Settings → 🌐 API**: paste the token → **💾 Save settings**.
3. In Telegram, send `/start` to your bot, then in **Settings → 🔗 Integrations** press **🔎 Detect chat ID** (or send `/id` and copy the number).
4. Press **🔌 Test** — a test message arrives — then **📊 Send report now**.
5. Optionally enable **Notify me when a task is completed** and **Daily report at 20:00**.

Bot commands: `/report` · `/tasks` · `/done N` · `/done id` · `/add title | project` · `/projects` · `/id` · `/help`.

### Connecting Notion (task database)

1. Open [notion.so/my-integrations](https://www.notion.so/my-integrations) → **New integration** → copy the **Internal Integration Secret**.
2. In Rakez → **Settings → 🌐 API**: paste the token → **💾 Save settings**.
3. In Notion, open the database you want to use → **⋯ → Connections → add your integration** (without this the API returns 404).
4. Copy the 32-character ID from the database URL and paste it in **Settings → 🔗 Integrations → 🗂️ Notion**.
5. Press **🔌 Test** — Rakez checks the database and adds the properties it needs (`Rakez ID`, `Done`, `Category`, `Priority`, `Project`, `Completed at`).
6. Press **🔄 Sync now** to push the existing tasks; new tasks are pushed automatically from then on.

> The page title uses the database's existing title property, so any table works. Completing a task in Rakez ticks `Done` in Notion too.

### Connecting a Rakez Cloud server (optional)

1. On the server, set `RAKEZ_CLOUD_PUBLIC_URL`, then a **Google** OAuth app and/or a **GitHub** OAuth app (redirect URIs are in [`server/README.md`](server/README.md)).
2. In Rakez → **Settings → ☁️ Cloud**: paste the server URL → **🔍 Check server** (it lists the available sign-in options).
3. Press **🔐 Sign in with Google** or **🐙 Sign in with GitHub** — the browser opens, and the app stores the token in `cloud.json` when you finish.
4. Tick **Sync with Rakez Cloud automatically** (every 2 minutes) or press **🔄 Sync now** whenever you want.
5. **Sign out** at any time: the local data stays untouched and the app goes back to local-only mode.

> The token file is per-machine: sign in on each device once. To revoke a device server-side, sign out from that device — the server deletes the hashed session.


---

## 🖥️ Usage

### GUI

| Tab | What it does |
|---|---|
| ⏱️ Pomodoro | Pick a task and duration → send it to the floating widget and start |
| 📋 Tasks | Add/complete/delete, projects and progress, automatic sync with Joplin, Google Tasks and Notion |
| 🧠 Hermes | Morning plan / resolve a snag / daily review |
| 📊 Analytics | Focus stats, categories, and streak |
| ⚙️ Settings | Sidebar sections: General, Appearance, Floating widget, Integrations, **API** (all keys + the local HTTP server), Updates |

Shortcuts: `Enter` to add a task, `double-click` to complete it. Global shortcuts: `Ctrl+Alt+N` quick add, `Ctrl+Alt+V` clipboard history (configurable in **Settings → General**).

The clipboard keeps the newest 200 unpinned lines by default and the phone companion listens on port `8770`; both limits can be changed in `settings.json` (`clipboard_limit`, `share_port`).

### Command line

```bash
python -m cli.app list                          # open tasks
python -m cli.app add "Task" -p Website        # add inside a project (creates it if new)
python -m cli.app projects                      # projects and their progress
python -m cli.app assign "Task" "Project"      # move a task into a project
python -m cli.app done <id|title>
python -m cli.app rm <id|title>
python -m cli.app stats --days 7
python -m cli.app plan | python -m cli.app review
python -m cli.app dedupe [--apply]
python -m cli.app google-test [--authorize]
python -m cli.app notion-test                  # check the Notion token + database
python -m cli.app sync                         # pull remote completions, then push everywhere
python -m cli.app telegram-test                # token check + test message
python -m cli.app telegram-chat-id             # detect the chat ID
python -m cli.app telegram-report [--no-send]  # report (and send it)
python -m cli.app telegram-poll                # run the bot in the terminal
python -m cli.app ticker "Build passed" --seconds 10  # show a live status line
python -m cli.app ticker --clear               # remove the status line
python -m cli.app serve --port 8765
python -m cli.app --lang ar list               # Arabic output
```

---

## 🔌 Local HTTP API

Start it from **Settings → 🌐 API** (**Port**, optional **API token**, **▶ Start**, **🧪 Test**, **📋 Copy URL**) or from the terminal:

```bash
python -m cli.app serve --port 8765
# API_TOKEN=secret python -m cli.app serve    # requires Authorization: Bearer <token>
```

| Request | Description |
|---|---|
| `GET /health` | Health check |
| `GET /tasks` · `POST /tasks` | List/create `{title, category?, priority?, estimate?, project_id?}` |
| `PUT /tasks/<id-or-title>` | Update `{completed?, title?, category?, priority?, project_id?}` |
| `DELETE /tasks/<id-or-title>` | Delete a task |
| `GET /projects` | Projects with `total/done/pct` |
| `POST /projects` | Create a project `{name}` |
| `DELETE /projects/<id-or-name>` | Delete a project (its tasks stay ungrouped) |
| `GET /projects/<id>/tasks` | Tasks of a project (`_NO_PROJECT_` for ungrouped) |
| `GET /sessions` · `POST /sessions` | Focus sessions |
| `GET /stats?days=7` | Statistics |
| `POST /ticker` | Show a status line on the widget/notch `{text, seconds?, source?}` |
| `GET /ticker` | The active ticker message, or `null` |

---

## ☁️ Optional cloud sync (Rakez Cloud)

Rakez is local-first: the desktop app keeps working with no account, no
network and no server. Cloud sync is an **optional** extra that shares tasks,
projects and focus history between your devices.

**Desktop app:** **Settings → ☁️ Cloud** → enter the server URL → **Check server**
→ **Sign in with Google** or **Sign in with GitHub** (your browser opens and the
app finishes on its own) → tick *Sync with Rakez Cloud automatically*
(every 2 minutes, at startup, and whenever you press **Sync now**).

**CLI:**

```bash
python -m cli.app cloud-login --url https://cloud.example.com --provider google
python -m cli.app cloud-status
python -m cli.app cloud-sync
python -m cli.app cloud-logout
```

**Run your own server** (no dependencies, Docker included):

```bash
cp server/.env.example server/.env     # public HTTPS URL + OAuth app credentials
docker compose up -d
curl https://cloud.example.com/health
```

Full walkthrough - OAuth apps, HTTPS reverse proxy, backups, troubleshooting:
[`docs/CLOUD.md`](docs/CLOUD.md) and [`server/README.md`](server/README.md).

---

## 🧪 Development and build

```bash
python -m pytest tests -q          # 176 tests

python packaging/build_windows.py  # dist/Rakez.exe
python packaging/build_notch.py    # dist/RakezNotch/RakezNotch.exe (add --onefile for a portable single exe)
iscc packaging/Rakez.iss           # dist/Rakez-Setup-<version>.exe

# Optional: sign both binaries with the Mostafa Elwakil certificate
powershell -ExecutionPolicy Bypass -File packaging\sign_windows.ps1 -Path dist\Rakez.exe,dist\Rakez-Setup-*.exe
```

- The current version lives in: `core/updater.py` (`APP_VERSION`), `packaging/Rakez.iss`, `packaging/version_info.txt`; Rakez Notch lives in `notch/__init__.py` and `packaging/version_info_notch.txt`.
- **GitHub Actions** builds and tests the installer on every new **tag** (`v*`), signs it when the
  `SIGNING_PFX_BASE64` / `SIGNING_PFX_PASSWORD` secrets exist, and publishes it to Releases.
- The marketing site is published automatically from `website/` via GitHub Pages.
- Code signing details: `packaging/SIGNING.md`.

### Project layout

```
run_lifebot.py        GUI (PyQt6) + floating widget
run_rakez_notch.py    Rakez Notch launcher (standalone NotchPixel-style shell)
notch/                Rakez Notch: services, GUI tabs, servers, CLI
core/
  models.py           task models
  storage.py          SQLite + projects + JSON migration
  coach.py            Hermes (Gemini + offline)
  joplin.py           Joplin Web Clipper client
  google_sync.py      Calendar + Tasks (OAuth2)
  notion.py           Notion push-sync client
  sync.py             fan-out sync hub (Joplin / Google / Notion)
  telegram.py         Telegram bot (reports + commands)
  updater.py          update check/download/install
  api.py              local HTTP API
  cloud.py            optional Rakez Cloud client (sign-in + sync)
  clipboard.py        encrypted clipboard history + Qt watcher
  hotkeys.py          global shortcut parser + Windows hotkey manager
  share_server.py     token-protected phone companion server + QR
  ticker.py           file-backed live status ticker
  i18n.py             English/Arabic strings + Qt translator
  settings.py         settings and themes
gui/tools.py          quick capture, clipboard history, phone share dialogs
cli/app.py            Typer commands
server/               optional self-hosted sync server (stdlib + Docker)
docs/                 CLOUD.md deployment guide
config/               config.yaml + prompt.py
website/              marketing site (GitHub Pages)
packaging/            PyInstaller + Inno Setup + Linux
tests/                176 tests
```

---

## 🩺 Troubleshooting

| Symptom | Fix |
|---|---|
| `Joplin busy — wait and retry` | Joplin is syncing — wait a few seconds and retry |
| `Joplin not configured` | Add `JOPLIN_TOKEN` or paste it in Settings |
| Pull finds nothing | The to-do must be a **New to-do** inside the same notebook |
| `access_denied` from Google | Add your email under Test users (the in-app message explains the steps) |
| `invalid_client` | Re-copy the Client ID/Secret and make sure the type is **Desktop app** |
| No update appears | Check your connection, or download the installer manually from Releases |
| Data missing after an update | Your data is in `%APPDATA%\Rakez\data` and is never touched by updates |

---

<div align="center">

Made with ❤️ by **Mostafa Elwakil**

⭐ If you like the project, give it a star on GitHub

</div>
