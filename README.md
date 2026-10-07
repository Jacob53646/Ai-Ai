# Novaton Backend

Simple Python backend for the Novaton Services website.  
**No extra packages required** — uses only the Python standard library.

## What it does

- Serves the website (`index.html`)
- Accepts quote form submissions at `POST /api/quote`
- Saves every lead into `leads.json`
- Rate-limits submissions (10 per IP every 15 minutes)
- Provides a simple admin endpoint to view leads

## Quick start

```bash
cd backend
python3 server.py
```

Then open **http://localhost:3000**

### Useful URLs

| URL | Purpose |
|-----|---------|
| http://localhost:3000 | Website |
| http://localhost:3000/api/health | Health check |
| http://localhost:3000/api/leads?key=novaton2026 | View all leads |

## Viewing leads

```bash
curl "http://localhost:3000/api/leads?key=novaton2026"
```

Or open `backend/leads.json` directly in any text editor.

## Changing the admin key

```bash
ADMIN_KEY=your-secret-key python3 server.py
```

Then use `?key=your-secret-key` when viewing leads.

## Project structure

```
novaton-website/
├── index.html          ← the website
└── backend/
    ├── server.py       ← this backend
    ├── leads.json      ← created automatically when first quote arrives
    └── README.md
```

## Deploying later

Good free/cheap options:

1. **Railway / Render / Fly.io** — push the folder, set start command to `python3 server.py`
2. A cheap VPS (DigitalOcean droplet, etc.)
3. Run it on a home computer / Raspberry Pi while testing

Change the admin key and never commit real customer data to a public repo.

## Optional next steps

- Email notification when a new lead arrives
- Password-protect the leads page more securely
- Connect to a real database (SQLite is easy)
- Add SMS alerts via Twilio
