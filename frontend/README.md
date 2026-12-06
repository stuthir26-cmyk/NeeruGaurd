# NeeruGuard frontend

Responsive, bilingual (English / Kannada) React app for rainwater planning, maintenance and evidence records.
It reads and writes everything through the FastAPI backend; there is no demo-only mode any more.

## Run locally

Start the backend first (see the root `README.md`), then:

```sh
npm install
npm run dev
```

Open <http://localhost:5173>. Vite proxies `/api` to `http://127.0.0.1:8000` (override with `NEERUGUARD_API`).
For a production build served from another origin, set `VITE_API_BASE_URL` at build time and add that origin
to the backend's `CORS_ORIGINS`.

## How the pages use the API

| Page | Calls |
|---|---|
| App shell | `GET /api/buildings`, `GET /api/buildings/{id}`; loads the bundled sample year through `POST /api/rainfall/upload` on start |
| Building | `PATCH /api/buildings/{id}` (needs the access code) |
| Water plan | `GET /api/rainfall/years`, `GET /api/rainfall?year=&lat=&lon=`, `POST /api/rainfall/upload`, `POST /api/compare`, `GET/POST /quotes`, `GET/POST /plans` |
| Maintenance | `GET/POST /tasks` (with `Idempotency-Key`), `PATCH /tasks/{tid}`, `GET /tasks/{tid}/events`, `POST /tasks/{tid}/photo` |
| Impact | `GET/POST /records`, `GET /meter-volume`, `GET /export?format=csv|pdf` |

The tank slider uses the client replay (`src/lib/replay.ts`, parity-tested against `backend/simulation.py`) so it
responds instantly; quote comparison, the recommendation and saved plans always come from the server.

## Checks

```sh
npm test
npm run build
```
