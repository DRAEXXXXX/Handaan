# Handaan — Production Deployment & Cloudflare Tunnel Guide

**Target Public URL:** `https://handaan.linkpc.net`  
**Current DNS A Record:** `143.44.184.109`

---

## 1. Deployment Architecture

```text
Flutter Clients (Android / Web / Desktop)
   │  HTTPS (https://handaan.linkpc.net)
   ▼
Cloudflare Edge / Tunnel (or HTTPS Reverse Proxy)
   │  Private Tunnel -> http://127.0.0.1:8000
   ▼
FastAPI Backend (Uvicorn ASGI, port 8000)
   ├──► PostgreSQL (private port 5432, never exposed publicly)
   ├──► Ollama + Qwen2.5:3B (private http://127.0.0.1:11434 or http://ollama:11434)
   └──► External APIs: Firebase Auth/Firestore, Xendit, Cloudinary
```

**Security Boundaries:**
- Only FastAPI (`port 8000`) is exposed through the tunnel/reverse proxy.
- Ollama (`11434`) and PostgreSQL (`5432`) bind to private localhost/Docker network only.
- In `APP_ENV=production`, Swagger/OpenAPI docs (`/docs`, `/redoc`, `/openapi.json`) are disabled, `DEBUG=false`, and CORS allows only `CORS_ALLOWED_ORIGINS` (`https://handaan.linkpc.net`) without wildcard `*` or localhost regex.

---

## 2. DNS & Cloudflare Tunnel Limitations for `handaan.linkpc.net`

`handaan.linkpc.net` is currently a free Dynamic DNS (`linkpc.net`) subdomain with an A record (`143.44.184.109`).

1. **Named Cloudflare Tunnel (`cloudflared tunnel route dns`) Requirement:**
   - Named Cloudflare Tunnels require the domain/zone to be managed on **Cloudflare DNS** (nameserver delegation to Cloudflare) or a **CNAME record** pointing to `<TUNNEL_UUID>.cfargotunnel.com` on a Cloudflare-proxied zone.
   - Because `linkpc.net` is a shared DDNS domain you do not own at the registrar level, **you cannot delegate `linkpc.net` nameservers to Cloudflare**.
2. **Supported Alternatives:**
   - **Option A (Zero-cost Cloudflare Quick Tunnel — Immediate HTTPS):**
     Run `cloudflared tunnel --url http://127.0.0.1:8000` to get an instant `https://*.trycloudflare.com` URL (no DNS delegation needed; URL changes on restart).
   - **Option B (Named Cloudflare Tunnel on a Custom Domain you own):**
     Add your own domain (e.g., `handaanapp.com`) to Cloudflare Free DNS, then route `api.handaanapp.com` via `cloudflared` named tunnel.
   - **Option C (Direct HTTPS on `handaan.linkpc.net` / `143.44.184.109`):**
     If `143.44.184.109` is your router/VPS public IP with ports `80`/`443` forwarded, run **Caddy** or **Nginx + Certbot** on that host to terminate TLS for `handaan.linkpc.net` and proxy to `http://127.0.0.1:8000`.

---

## 3. Environment Variables

Copy `backend/.env.production.example` to `backend/.env` on the server (never commit `.env`):
- `APP_ENV=production`, `DEBUG=false`, `SERVER_HOST=0.0.0.0`, `SERVER_PORT=8000`
- `CORS_ALLOWED_ORIGINS=https://handaan.linkpc.net`
- `DATABASE_URL=postgresql+psycopg://<user>:<password>@<host>:5432/<db>`
- `FIREBASE_CREDENTIALS_PATH=/run/secrets/firebase-adminsdk.json` (or local path)
- `SLM_PROVIDER=ollama`, `SLM_BASE_URL=http://127.0.0.1:11434` (or `http://ollama:11434` in Docker), `SLM_MODEL_NAME=qwen2.5:3b`, `SLM_TIMEOUT_SECONDS=30`, `SLM_STRICT_MODE=false`
- `XENDIT_SECRET_KEY`, `XENDIT_WEBHOOK_TOKEN`, `FIREBASE_WEB_API_KEY`

---

## 4. Startup & Service Commands

### Ollama (Private Only)
```powershell
$env:OLLAMA_HOST = "127.0.0.1:11434"
ollama serve
ollama pull qwen2.5:3b
```

### FastAPI Backend (Native Windows)
```powershell
.\deploy\start-handaan-windows.ps1
```
Verify locally: `http://127.0.0.1:8000/health`

### Docker Compose (Linux / Docker Host)
```bash
cp backend/.env.production.example backend/.env
cp deploy/.env.tunnel.example .env
docker compose up -d --build
docker compose exec ollama ollama pull qwen2.5:3b
# With Cloudflare Tunnel container:
docker compose --profile tunnel up -d
```

### Persistent Cloudflare Tunnel Service (Windows)
- **Existing Tunnel Name:** `handaan-production`
- **Existing Tunnel UUID:** `f10a775a-bf32-4bf7-ade8-2a9186c9cb57`
- **Public Hostname:** `handaan.linkpc.net` -> `http://127.0.0.1:8000` (FastAPI only; Ollama `11434` and PostgreSQL `5432` are never exposed).

If the `cloudflared` Windows service is installed with a tunnel token (`--token-file C:\ProgramData\cloudflared\token`), ingress routes are managed remotely in the Cloudflare Zero Trust Dashboard under **Networks → Tunnels → `handaan-production` → Public Hostname**:
- Public Hostname: `handaan.linkpc.net`
- Service: `HTTP` → `127.0.0.1:8000`

If running `cloudflared` with a local `config.yml` and credentials JSON (`%USERPROFILE%\.cloudflared\f10a775a-bf32-4bf7-ade8-2a9186c9cb57.json`), use `deploy/cloudflared/config.yml.example` as the template and validate/run:
```powershell
cloudflared tunnel --config "$env:USERPROFILE\.cloudflared\config.yml" ingress validate
cloudflared tunnel --config "$env:USERPROFILE\.cloudflared\config.yml" run f10a775a-bf32-4bf7-ade8-2a9186c9cb57
```

Verify current DNS records before making any DNS changes:
```powershell
Resolve-DnsName handaan.linkpc.net
```

---

## 5. Flutter Production Build

`ApiConfig` (`frontend/lib/core/config/api_config.dart`) automatically uses `https://handaan.linkpc.net` in release/production builds (`HANDAAN_ENV=production`) while preserving `localhost` / LAN IPs in local debug builds.

```powershell
cd frontend
flutter build apk --release --dart-define-from-file=env.production.json.example
```
*(Or override explicitly: `--dart-define=HANDAAN_API_BASE_URL=https://handaan.linkpc.net`)*

---

## 6. Troubleshooting

- **`/health` returns `database: error`**: Check `DATABASE_URL`, PostgreSQL service status, and run `alembic upgrade head`.
- **AI Discovery returns `503` or falls back to `deterministic`**: Verify Ollama is running on `SLM_BASE_URL` (`curl http://127.0.0.1:11434/api/tags`) and `qwen2.5:3b` is pulled.
- **CORS blocked in browser**: Ensure `CORS_ALLOWED_ORIGINS` matches the exact `https://...` origin (no trailing slash).
- **Cloudflare Tunnel 502 Bad Gateway**: FastAPI is not listening on `127.0.0.1:8000` or firewall/host mismatch.
