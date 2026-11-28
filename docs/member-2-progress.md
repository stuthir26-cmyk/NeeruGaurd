# Member 2 Progress Log

**Owner:** Member 2 (Rainfall provenance, simulation engine, comparison/recommendations, and tests)  
**Branch:** `feat/member-2-simulation-engine`

## Phase 1 — Project Foundation
- **Status:** Complete
- **Implemented:** `.gitignore`, `backend/requirements.txt`, `backend/pyproject.toml`, `backend/app/config.py`, `backend/.venv`, `frontend/package.json`, `frontend/tsconfig.json`, `docs/` structure.

## Phase 2 — Rainfall Module
- **Status:** Complete
- **Implemented:** `backend/rainfall.py` (`fetch_open_meteo_year` pinned to ERA5/`Asia/Kolkata`, `allowed_year_range` `1940..current_year-1`, `compute_series_sha256`, `parse_rainfall_csv` collecting all per-row `{row, field, message}` errors in 422 without gap-filling, `complete_year` and `missing_date_count`), plus `docs/sample_rainfall_2024.csv` (synthetic 366-day Kengeri sample).

## Phase 3 — Simulation Engine
- **Status:** Complete
- **Implemented:** `backend/simulation.py` (`RainDay`, `DailySimulationRow`, `SimulationTotals`, `Replay`, `calculate()`, `is_complete_calendar_year()`) and `frontend/src/lib/replay.ts` (`localReplay()`), strictly following PRD §8 equations and `opening_l <= capacity_l` validation.

## Phase 4 — API Development
- **Status:** Complete
- **Implemented:** `backend/app/schemas.py`, `backend/app/routes/rainfall.py` (`GET /api/rainfall/years`, `GET /api/rainfall`, `POST /api/rainfall/upload`), `backend/app/routes/simulate.py` (`POST /api/simulate`, `POST /api/compare`), and `backend/app/main.py` (minimal FastAPI assembly for Member 2 routes and `/api/health`).

## Phase 5 — Recommendations & Integration
- **Status:** Complete
- **Implemented:** `backend/recommendation.py` (`evaluate_recommendation` with rules `a`, `b`, `c`, `balanced` and placeholder thresholds `T1=0.25`, `T2=5000.0`, `T3=0.30`; `compare_options` with `incremental_used_l` and `inr_per_incremental_l`). Integration contracts documented in `docs/integration-contracts-m2.md`.

## Phase 6 — Testing & Verification
- **Status:** Complete
- **Test results:**
  - Backend (`pytest -v`): **23 passed** (simulation worked example, mass balance for 0 and non-zero opening, no rainfall, zero demand, opening tank full, 366-day leap year, randomized property test for non-negative storage & mass balance, `opening_l > capacity_l` rejection, shared-vector parity, CSV row errors, Open-Meteo mocked provenance & gap rejection, API & recommendation rules).
  - Frontend (`npx tsc --noEmit && npm test`): **6 passed** (`frontend/src/lib/replay.test.ts` against `shared/test_vectors/simulation_parity.json`).

## External Dependencies Remaining
- **Member 1:** Wire `frontend/src/lib/replay.ts` into the Plan & compare UI and regenerate `frontend/src/types.api.ts` from `/openapi.json`.
- **Member 3:** Mount `buildings`, `quotes`, `plans`, `tasks`, `records`, and `export` routers in `backend/app/main.py` and persist `rainfall_runs` + `plans` using `simulation.calculate` and `recommendation.evaluate_recommendation`.
- **Member 4:** Provide `docs/qa/audit_days.json` (five hand-audited days) and calibrated `T1`, `T2`, `T3` values in Week 2.
