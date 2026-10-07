# Make Novaton accounts work on every device

Right now accounts live in files on one computer (`users.json`).
Your phone cannot see them unless the backend is on the internet.

## Option A — Railway (recommended, free)

1. Create a free account at https://railway.app
2. Click **New Project** → **Deploy from GitHub**  
   (or **Empty Project** → upload the `backend` folder)
3. If uploading manually:
   - Add a service
   - Set **Start Command** to: `python server.py`
   - Set environment variable: `PORT=3000` (Railway often sets PORT for you — the app already reads it)
4. After deploy, Railway gives you a public URL like:
   `https://novaton-backend-production-xxxx.up.railway.app`
5. Open your website `index.html` and find:
   ```js
   const API = "";
   ```
   Change it to:
   ```js
   const API = "https://YOUR-RAILWAY-URL";
   ```
   (no trailing slash)
6. Save, then open the website from any device (phone, laptop, tablet).
   Create an account once — it will work everywhere.

## Option B — Render

1. https://render.com → New → Web Service
2. Connect the backend folder / repo
3. Runtime: Python
4. Start command: `python server.py`
5. Copy the public URL into `const API = "..."` in `index.html`

## Option C — Keep running at home (advanced)

Run `python server.py` on a computer that stays on, and use a free tunnel:

```bash
# install cloudflared, then:
cloudflared tunnel --url http://localhost:3000
```

Paste the `https://....trycloudflare.com` URL into `const API`.

## After it’s live

| Device | What to do |
|--------|------------|
| Phone | Open the website (hosted or local file with API set) → Account → Create / Log in |
| Computer | Same website URL → same email/password |
| Tablet | Same |

All devices talk to the **same** backend, so the same accounts and bookings show up.

## Admin

- Users: `https://YOUR-URL/api/users?key=novaton2026`
- Bookings: `https://YOUR-URL/api/leads?key=novaton2026`

Change `ADMIN_KEY` on the host for security.

## Important notes

- Free hosts may sleep after inactivity; the first request can take a few seconds.
- Back up `users.json` and `leads.json` occasionally (download from the host or copy from the server).
- For a custom domain later (novaton.com), point DNS to Railway/Render and host the HTML there too.
