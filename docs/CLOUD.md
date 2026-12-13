# Deploying Rakez Cloud on a VPS

This guide takes a fresh Linux server to `https://cloud.example.com` in about
15 minutes. Rakez stays local-first; this server is **optional** and only
mirrors tasks, projects and focus history so several devices share one account.

Requirements: a VPS with 1 vCPU / 512 MB RAM / 1 GB disk, Ubuntu 22.04+,
a domain, and Docker.

## 1. DNS

Create an `A` record (and `AAAA` if you have IPv6):

```
cloud.example.com  ->  203.0.113.10
```

Wait for propagation:

```bash
dig +short cloud.example.com
```

## 2. Firewall

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

Port **8080 stays closed** - only the reverse proxy talks to it.

## 3. Install Docker

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"   # log out and back in
```

## 4. Get the code

```bash
git clone https://github.com/mostafa-elwakil/lifebot.git
cd lifebot
cp server/.env.example server/.env
```

## 5. Create the OAuth apps

### Google

1. Open <https://console.cloud.google.com/apis/credentials>.
2. *Create credentials → OAuth client ID → Web application*.
3. Authorized redirect URI:
   `https://cloud.example.com/auth/oauth/google/callback`
4. Copy the client id and secret into `server/.env`.

Google may ask you to configure an *OAuth consent screen* first: choose
*External*, fill in the app name (`Rakez`) and your email, and leave it in
*Testing* or publish it. In testing mode only test users can sign in.

### GitHub

1. Open <https://github.com/settings/developers> → *OAuth Apps* → *New OAuth App*.
2. Homepage URL: `https://cloud.example.com`
3. Authorization callback URL:
   `https://cloud.example.com/auth/oauth/github/callback`
4. Generate a client secret and add both values to `server/.env`.

You can configure only one provider; the app hides the other button.

## 6. Start the server

```bash
nano server/.env      # RAKEZ_CLOUD_PUBLIC_URL + the provider credentials
docker compose up -d
docker compose ps
docker compose logs -f cloud
```

Check it locally:

```bash
curl -s http://127.0.0.1:8080/health
# {"ok":true,"app":"Rakez Cloud","version":"1.0.0","providers":["google","github"]}
```

## 7. HTTPS reverse proxy

### Caddy (automatic certificates)

```bash
sudo apt install -y caddy
sudo tee /etc/caddy/Caddyfile >/dev/null <<'EOF'
cloud.example.com {
    reverse_proxy 127.0.0.1:8080
    encode zstd gzip
}
EOF
sudo systemctl reload caddy
```

### nginx + certbot

```nginx
server {
    listen 80;
    server_name cloud.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name cloud.example.com;

    ssl_certificate     /etc/letsencrypt/live/cloud.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/cloud.example.com/privkey.pem;

    client_max_body_size 20m;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

```bash
sudo certbot --nginx -d cloud.example.com
```

### Docker-only proxy (no host install)

```yaml
# docker-compose.override.yml
services:
  caddy:
    image: caddy:2
    restart: unless-stopped
    ports: ["80:80", "443:443"]
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile:ro
      - caddy-data:/data
volumes:
  caddy-data:
```

## 8. Connect the desktop app

1. Open Rakez → **Settings → ☁️ Cloud**.
2. Server URL: `https://cloud.example.com` → **Check server**.
3. **Sign in with Google** (or GitHub). Your browser opens; approve there.
4. The app returns, stores the token in `cloud.json` (0600) and syncs once.
5. Tick **Sync with Rakez Cloud automatically** to sync every 2 minutes.

Terminal equivalent:

```bash
python -m cli.app cloud-login --url https://cloud.example.com --provider google
python -m cli.app cloud-status
python -m cli.app cloud-sync
```

## 9. Backups

```bash
# stop briefly for a consistent copy
docker compose stop cloud
docker cp "$(docker compose ps -aq cloud)":/data/cloud.db ./cloud-$(date +%F).db
docker compose start cloud
```

Schedule it with cron and keep a few days of files:

```
15 3 * * * cd /home/rakez/lifebot && docker compose stop cloud && \
  docker cp "$(docker compose ps -aq cloud)":/data/cloud.db \
  ./backups/cloud-$(date +\%F).db && docker compose start cloud
```

Restore by copying a backup to `/data/cloud.db` with the container stopped.

## 10. Updating

```bash
git pull
docker compose build --pull
docker compose up -d
```

The database lives in the `rakez-cloud-data` volume, so it survives rebuilds.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `redirect_uri_mismatch` from Google | the redirect URI in the console must exactly equal `RAKEZ_CLOUD_PUBLIC_URL` + `/auth/oauth/google/callback` (https, no trailing slash) |
| "sign-in is not configured on this server" | `GOOGLE_CLIENT_ID`/`SECRET` (or GitHub pair) are empty - edit `server/.env`, then `docker compose up -d` |
| App shows "cannot reach the server" | `curl https://cloud.example.com/health` from your machine; check DNS, the proxy, and the firewall |
| Sign-in page says the link expired | tickets live 15 minutes; press *Sign in* again |
| Auto-sync silently does nothing | it only runs while signed in **and** the toggle is on; `cloud-status` shows both |
| Two devices fight over a task | last edit wins - the newer `updated_at` is kept; deletes always win over older edits |

## How sync works

- Each task/project carries `updated_at` (UTC, microseconds). The server keeps
  the newest version and returns a full snapshot.
- Deleting writes a **tombstone** so the delete is replicated instead of the
  task reappearing from another device.
- Focus sessions are deduplicated with a content hash, so re-syncing never
  duplicates history.
- The server never sees passwords: only the OAuth subject plus email/name.

---

## نشر ركّز السحابي على VPS (بالعربية)

1. **الدومين:** أضف سجل `A` يشير إلى IP السيرفر، مثل `cloud.example.com`.
2. **الجدار الناري:** افتح 22 و80 و443 فقط. لا تفتح 8080 للإنترنت.
3. **Docker:** `curl -fsSL https://get.docker.com | sudo sh` ثم أعد تسجيل الدخول.
4. **الكود:** `git clone https://github.com/mostafa-elwakil/lifebot.git` ثم
   `cd lifebot` و`cp server/.env.example server/.env`.
5. **تطبيقات OAuth:**
   - Google: أنشئ *OAuth client* نوع *Web application* وحدّد رابط العودة
     `https://cloud.example.com/auth/oauth/google/callback`.
   - GitHub: من *Developer settings ← OAuth Apps*، رابط العودة
     `https://cloud.example.com/auth/oauth/github/callback`.
   - ضع المعرّفات في `server/.env` مع `RAKEZ_CLOUD_PUBLIC_URL`.
6. **التشغيل:** `docker compose up -d` ثم تحقق: `curl https://cloud.example.com/health`.
7. **HTTPS:** ثبّت Caddy (`/etc/caddy/Caddyfile` فيه سطران) أو nginx + certbot.
8. **الربط:** من التطبيق: الإعدادات ← ☁️ السحابة ← عنوان السيرفر ← فحص السيرفر ←
   تسجيل الدخول. أو من الطرفية:
   `python -m cli.app cloud-login --url https://cloud.example.com --provider google`.
9. **النسخ الاحتياطي:** أوقف الحاوية، انسخ `/data/cloud.db`، ثم شغّلها. كرّرها
   يوميًا عبر cron.
10. **التحديث:** `git pull && docker compose build --pull && docker compose up -d`.

**ملاحظات:** التوكنات محفوظة مشفّرة (SHA-256) في السيرفر، وروابط الدخول تُستخدم
مرة واحدة وتنتهي بعد 15 دقيقة، والمزامنة تحل التعارضات بآخر تعديل مع نقل الحذف
عبر سجلات الحذف (tombstones).
