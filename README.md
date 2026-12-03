# FibrePulse CX

A support tool for frontline fibre agents. Enter what the ONT lights show, and it:

- Works out the likely fault (no power, physical fibre loss, registration, customer-side cabling, or ISP-side).
- Says whether to log a Frogfoot NOC fault, log an ONT/provisioning request, or send the customer to their ISP.
- Gives a checklist to finish before escalating.
- Drafts phone, live chat/WhatsApp and email replies, adjusted to the customer's mood.
- Builds a plain-text ticket note you can paste into your CRM or fault log.

Nothing is stored on the server. Each request is processed and discarded.

## Before you use it in production

These placeholders in `config/settings.json` need real values:

- `fno.noc_fault_contact`: the Frogfoot NOC fault-logging number or portal.
- `sla.*.target`: the SLA target hours for each priority.

Also check the light mappings in `app/rules.py` against the LED tables for the ONT models you support.
The code uses common GPON conventions, and vendors differ.

Edit `config/settings.json` to change ISPs or SLA labels. Restart the server after editing.

## Run it locally

Requires Python 3.10 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000

## Run the tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## Push to GitHub

```bash
git init
git add .
git commit -m "Initial FibrePulse CX"
git branch -M main
git remote add origin https://github.com/<your-user>/fibrepulse-cx.git
git push -u origin main
```

## Deploy on Render

1. In Render, choose **New > Blueprint** and select the repository. Render reads `render.yaml`.
   Or choose **New > Web Service**, select the repository, and use:
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Health check path: `/health`
2. Deploy. Future pushes to `main` redeploy automatically.

## Project layout

```
app/
  main.py        FastAPI routes and static file serving
  rules.py       ONT light rules: diagnosis, routing, checklists
  messaging.py   Reply templates and ticket note builder
  schemas.py     Request validation
config/
  settings.json  ISPs, Frogfoot contact placeholder, SLA labels
static/
  index.html, app.js, styles.css   Single-page agent interface
tests/
  test_rules.py, test_messaging.py
```
