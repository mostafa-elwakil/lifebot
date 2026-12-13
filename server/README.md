# Rakez Cloud (optional server)

Rakez is **offline first**: every install keeps its own SQLite database and
works without any account. Signing in to a Rakez Cloud server is optional and
only adds multi-device sync (tasks, projects, focus history).

The server is plain Python 3.11+ with **no dependencies** (standard library
only), so it runs anywhere: a VPS, a Raspberry Pi, or Docker.

## What it does

- Sign in with **Google or GitHub** (OAuth 2.0). The desktop app opens your
  browser; the server exchanges the code and returns a normal bearer token.
- `POST /sync` merges the desktop snapshot using **last-write-wins** on an
  `updated_at` timestamp; deletions travel as tombstones so a delete on one
  device is not undone by another.
- Stores one SQLite file (`cloud.db`) per server with all accounts.

## Run with Docker (recommended)

```bash
cp server/.env.example server/.env   # then edit it
docker compose up -d
docker compose logs -f cloud
```

Edit `server/.env`:

| Variable | Meaning |
| --- | --- |
| `RAKEZ_CLOUD_PUBLIC_URL` | Public HTTPS address, e.g. `https://cloud.example.com` (used for OAuth redirects) |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | Google OAuth app credentials |
| `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET` | GitHub OAuth app credentials |
| `RAKEZ_CLOUD_SESSION_DAYS` | How long a device stays signed in (default 180) |
| `RAKEZ_CLOUD_TICKET_TTL` | Sign-in link lifetime in seconds (default 900) |

At least one provider must be configured; both can be. `GET /health` shows
which providers are active:

```bash
curl https://cloud.example.com/health
# {"ok": true, "app": "Rakez Cloud", "version": "1.0.0", "providers": ["google"]}
```

## Run without Docker

```bash
python -m server                       # reads the same environment variables
python -m server --port 9000 --data ./cloud-data
```

## OAuth app setup

**Google** - <https://console.cloud.google.com/apis/credentials>

1. Create an OAuth client of type *Web application*.
2. Authorized redirect URI:
   `https://cloud.example.com/auth/oauth/google/callback`
3. Put the client id/secret in `server/.env`. No Google API needs to be
   enabled - only OpenID Connect sign-in is used.

**GitHub** - <https://github.com/settings/developers> → *OAuth Apps* → *New*

1. Homepage URL: `https://cloud.example.com`
2. Authorization callback URL:
   `https://cloud.example.com/auth/oauth/github/callback`
3. Put the client id/secret in `server/.env`.

## HTTPS

OAuth requires a real HTTPS domain in production. With Caddy it is two lines:

```caddy
cloud.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

For nginx, proxy to `127.0.0.1:8080` and keep `X-Forwarded-Proto https`.
A `docs/CLOUD.md` guide contains a full walkthrough (VPS, firewall, backups).

## Connecting the desktop app

**Settings → ☁️ Cloud**: enter the server URL, press *Check server*, then
*Sign in with Google* or *Sign in with GitHub*. The browser opens; when you
finish there the app receives a token and does the first sync.

Or from the terminal:

```bash
python -m cli.app cloud-login --url https://cloud.example.com --provider google
python -m cli.app cloud-status
python -m cli.app cloud-sync
python -m cli.app cloud-logout
```

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | status + configured providers |
| `POST` | `/auth/start` | `{"provider": "google"}` → `{ticket, login_url}` |
| `GET` | `/auth/oauth/<provider>/start` | browser redirect to the provider |
| `GET` | `/auth/oauth/<provider>/callback` | provider redirect (server exchanges the code) |
| `POST` | `/auth/poll` | `{"ticket": "..."}` → `pending` / `ready` (token) / `expired` |
| `GET` | `/me` | signed-in profile |
| `POST` | `/auth/logout` | revoke the current token |
| `POST` | `/sync` | merge + return a full snapshot |

Every endpoint except the auth/handshake ones requires
`Authorization: Bearer <token>`.

## Backup and upgrade

```bash
docker compose exec cloud sh -c 'cp /data/cloud.db /data/backup.db'
docker cp $(docker compose ps -q cloud):/data/cloud.db ./cloud-backup.db
docker compose pull && docker compose up -d     # or: docker compose build && up -d
```

The database is a single file; copy it while the container is stopped for a
consistent backup.

## Security notes

- Tokens are stored **hashed** (SHA-256) on the server; a leaked `cloud.db`
  does not expose usable sessions.
- Sign-in tickets are single use, expire after `RAKEZ_CLOUD_TICKET_TTL`, and
  `POST /auth/start` is rate limited per IP.
- Put the server behind HTTPS and never expose port 8080 to the internet
  without a reverse proxy.

---

## العربية

سيرفر **ركّز السحابي** اختياري بالكامل: التطبيق يعمل محليًا وأوفلاين، والمزامنة
بين الأجهزة ميزة إضافية فقط (المهام والمشاريع وسجل التركيز).

**التشغيل بأسرع طريقة:**

```bash
cp server/.env.example server/.env   # عدّل القيم
docker compose up -d
```

**ما تحتاجه في `server/.env`:**

- `RAKEZ_CLOUD_PUBLIC_URL`: عنوان السيرفر العام بـHTTPS، مثل `https://cloud.example.com`.
- `GOOGLE_CLIENT_ID` و`GOOGLE_CLIENT_SECRET` من Google Cloud Console.
- `GITHUB_CLIENT_ID` و`GITHUB_CLIENT_SECRET` من GitHub OAuth Apps.

**روابط العودة (Redirect URIs):**

- Google: `https://cloud.example.com/auth/oauth/google/callback`
- GitHub: `https://cloud.example.com/auth/oauth/github/callback`

**بدون Docker:** `python -m server --port 8080 --data ./cloud-data`

**ربط التطبيق:** الإعدادات ← ☁️ السحابة ← أدخل العنوان ← فحص السيرفر ←
تسجيل الدخول بـGoogle أو GitHub. أو من الطرفية:

```bash
python -m cli.app cloud-login --url https://cloud.example.com --provider google
```

**نصائح أمان:** لا تعرّض المنفذ 8080 مباشرة للإنترنت؛ ضع Caddy أو nginx مع
شهادة HTTPS. راجع `docs/CLOUD.md` للدليل الكامل والنسخ الاحتياطي.
