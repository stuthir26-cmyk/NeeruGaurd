# NeeruGuard

Kengeri pilot for rainwater planning, maintenance accountability, and evidence-labelled water-use records.
React + TypeScript + Vite frontend (`frontend/`), FastAPI + SQLite backend (`backend/`).

## Run it on your computer

You need **Python 3.11+** and **Node.js 20+**. Use two terminals: one for the backend, one for the frontend.

### Terminal 1: backend (API on port 8000)

Windows (PowerShell):

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python seed.py
uvicorn app.main:app --reload --port 8000
```

macOS / Linux: the same, but activate with `source .venv/bin/activate`.

`python seed.py` creates `backend/neeruguard.sqlite3` with the synthetic **Kengeri Hostel A** test building
(3 quotes, 2 tasks, 4 records, 1 saved 2,000 L plan). It is safe to run again; it skips if the building exists.
To start from a clean database, stop the server, delete `backend/neeruguard.sqlite3`, and run `python seed.py` again.

Check it works: open <http://localhost:8000/api/health> (should say `"status":"ok"`) or the API docs at
<http://localhost:8000/docs>.

If PowerShell refuses to run `Activate.ps1`, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once,
or skip activation and use `.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000`.

### Terminal 2: frontend (app on port 5173)

```sh
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The dev server forwards every `/api/...` request to the backend on port 8000,
so no other setup is needed. If the backend is not running, the app shows a "server is not running" page
with the commands above and a Retry button.

To use a backend somewhere else: `NEERUGUARD_API=http://host:port npm run dev`
(PowerShell: `$env:NEERUGUARD_API="http://host:port"; npm run dev`).

### Roof area, rainfall and tank size

These load by themselves for the building picked on the **Building** page (needs internet, no API key).
How it works, its limits and the optional satellite photo background: `docs/site-detection.md`.

After pulling a new version, run `pip install -r requirements.txt`, `python seed.py` (adds new tables, keeps your data)
and `npm install` again.

### Access codes

Writes (saving a building, plan, quote, task or record) and reading records need the building's access code
(`X-Building-Token`). The seeded test building's code `neeruguard-demo-kengeri-hostel-a` is built in, so the demo
works as is. A building added on the **Building** page shows its code once, and this
browser remembers it. On another device, or for a building made through the API, paste the code on the **Building** page.

## Alerts by SMS or call

On the **Maintenance** page, add a plumber or other worker under **People to alert** with their mobile number and the
faults they handle. When someone reports a matching fault, the server texts or calls that number straight away. The
worker needs no app. Without a service set up, the fault is still saved and the page offers **Text from my phone** and
**Call from my phone** instead.

To send automatically, copy `backend/.env.example` to `backend/.env`, fill in one service, and start the backend with:

```sh
uvicorn app.main:app --reload --port 8000 --env-file .env
```

| Service | Sends | What you need |
| --- | --- | --- |
| [Fast2SMS](https://www.fast2sms.com/quick-sms-without-dlt) Quick SMS | SMS | An account, one recharge of ₹100 or more, and the Dev API key. About ₹7 per SMS. No DLT registration, but Fast2SMS may review a message before releasing it, and it comes from a random number. |
| [Twilio](https://www.twilio.com/docs/usage/trials) | Calls, and SMS if Fast2SMS is not set | Account SID, auth token and a Twilio number. Trial accounts reach only numbers you verify and cannot send custom SMS text. |

Prices and rules were checked on 22 December 2026. Sending from your own sender name at the cheaper domestic rate needs
DLT registration of the college or organisation.

"Handed to the network" on a task means the service accepted the alert. It does not prove the phone received it.
Each building can send 20 alerts in 24 hours (`MAX_ALERTS_PER_DAY`). Keys stay in `backend/.env`, which git ignores.

## Tests

```sh
cd backend && pytest           # simulation, recommendation rules, API, records, demo journey
cd frontend && npm test        # replay parity, hand-audited days, helpers, translations
cd frontend && npm run build   # type check + production build
```

The demo journey can also be driven through the real UI: see `docs/qa/runs/ui_journey.cjs`.

## Where things are

- `PRD.md` — product requirements.
- `docs/qa/` — QA script, run reports, threshold calibration (Member 4).
- `docs/pilot/` — survey sheet, consent form, case study template.
- `docs/pitch/` — pitch deck and script.
- `docs/integration-contracts-m2.md`, `-m3.md` — API contracts the frontend uses.
