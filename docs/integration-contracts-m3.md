# Member 3 Integration Contracts

## 1. M3 -> M1 (Frontend Persistence, Tasks, Records, Export, and Auth)
- **Error format:** `422` validation errors and API errors return `{ detail: [{ field, message }] }`.
- **Auth header:** Per-building `X-Building-Token` returned once on `POST /api/buildings` (`access_token`). Required for:
  - Building mutations: `PATCH /api/buildings/{id}`, `DELETE /api/buildings/{id}`
  - Quote/plan/task writes: `POST /api/buildings/{id}/quotes`, `POST /api/buildings/{id}/plans`, `POST /api/buildings/{id}/tasks`, `PATCH /api/buildings/{id}/tasks/{tid}`, `POST /api/buildings/{id}/tasks/{tid}/photo`
  - Record reads/writes & export: `POST /api/buildings/{id}/records`, `GET /api/buildings/{id}/records`, `GET /api/buildings/{id}/meter-volume`, `GET /api/buildings/{id}/export`
  - Synthetic demo seed token for `kengeri-hostel-a`: `neeruguard-demo-kengeri-hostel-a`
- **Buildings:**
  - `GET /api/buildings` returns summaries for the header building switcher.
  - `GET /api/buildings/{id}` returns the full profile; `footprint_m2` is `null` when omitted (never `0`).
  - `PATCH /api/buildings/{id}` updates supplied fields and records a `building_versions` diff row (`GET /api/buildings/{id}/versions`).
- **Quotes:** `POST` / `GET /api/buildings/{id}/quotes` with `capacity_l`, `installed_inr`, `footprint_m2` (`null` when omitted), `supplier_note`, `observed_at`.
- **Tasks:**
  - `POST /api/buildings/{id}/tasks` accepts optional `Idempotency-Key` header.
  - Fields: `issue_type` (`no_water | blocked_gutter | filter_cleaning | leak | other`), `issue`, `assignee`, `due_date`, `status` (`open | in_progress | done`), `note`, `evidence`, `completed_at`, `photo_ref`.
  - `PATCH /api/buildings/{id}/tasks/{tid}` accepts a JSON body (not query params), stamps `evidence: "user-reported completion"` when `done`, and writes an append-only `task_events` row (`GET /api/buildings/{id}/tasks/{tid}/events`).
  - `POST /api/buildings/{id}/tasks/{tid}/photo` accepts `multipart/form-data` (`consent=true`, `file` JPEG/PNG/WebP <= 5 MB), strips EXIF metadata, and stores privately.
  - Optional `contact_id` on create alerts that contact once the task is saved. A provider failure does not fail the request; read the outcome from `GET /api/buildings/{id}/alerts`.
- **Contacts and alerts** (all need `X-Building-Token` except `alert-setup`, because contacts hold phone numbers):
  - `GET` / `POST /api/buildings/{id}/contacts` with `name`, `role`, `phone` (Indian mobile, stored as `+91XXXXXXXXXX`), `channel` (`sms | call | both`), `issue_types`, `consent: true`; `DELETE /api/buildings/{id}/contacts/{cid}`.
  - `POST /api/buildings/{id}/tasks/{tid}/alerts` with `contact_id` alerts again.
  - Alert `status`: `sending | accepted | failed | not_configured | limit_reached`. `accepted` means the provider took it, not that it was delivered.
  - `GET /api/alert-setup` returns the provider name for `sms` and `call`, or `null`.
- **Records & Meter Volume:**
  - `POST` / `GET /api/buildings/{id}/records` with `evidence_class` (`reported_use | dedicated_meter | utility_meter`), `value_l`, `units: "L"`, `meter_id`, `recorded_date`, `period_start`, `period_end`, `note`.
  - `GET /api/buildings/{id}/meter-volume` computes paired differences per `dedicated_meter` `meter_id`, flags negative diffs as `"meter reset or error"`, and never computes rainwater use from `utility_meter` rows.

## 2. M3 -> M2 (Saved Plans & Authoritative Calculation)
- `POST /api/buildings/{id}/plans` persists the `rainfall_runs` snapshot (`source`, `model`, `latitude`, `longitude`, `start_date`, `end_date`, `fetched_at`, `sha256`, `day_count`, `complete_year`, `missing_date_count`, `days`) and calls `simulation.calculate(...)` + `recommendation.evaluate_recommendation(...)` directly.

## 3. M3 -> M4 (Export & Seeded QA Data)
- `GET /api/buildings/{id}/export?format=csv|pdf&from=&to=&include_names=false&evidence_class=` exports building assumptions, rainfall provenance, active plan totals + monthly chart, selected quote, task audit trail (assignee/actor redacted unless `include_names=true`), and records strictly separated by evidence class (no combined "saved" total).
- `python seed.py` populates synthetic `Kengeri Hostel A` (`id=kengeri-hostel-a`) with 3 quotes, 2 tasks, 4 records, and 1 active 2,000 L plan.
