# Member 2 Integration Contracts

## 1. M2 → M1 (Frontend Simulation & API Shapes)
- **Client replay:** `frontend/src/lib/replay.ts` exports `localReplay(input: ReplayInput): Replay` with identical math and output shape to `backend/simulation.py:calculate()`.
- **Endpoints:**
  - `GET /api/rainfall/years` → `{ min_year, max_year }`
  - `GET /api/rainfall?year=&lat=&lon=` → `RainfallSeriesResponse`
  - `POST /api/rainfall/upload` → `RainfallSeriesResponse` or `422` `{ detail: [{ row, field, message }] }`
  - `POST /api/simulate` → `SimulateResponse` (`totals`, `daily`, `complete_year`, `day_count`, `assumption`)
  - `POST /api/compare` → `CompareResponse` (`baseline_capacity_l`, `baseline_totals`, `options[]`, `complete_year`, `day_count`, `assumption`, `recommendation`)

## 2. M2 → M3 (Persistence & `rainfall_runs` / `plans`)
- **`rainfall_runs` snapshot fields:** `source`, `model`, `latitude`, `longitude`, `start_date`, `end_date`, `fetched_at`, `sha256`, `day_count`, `complete_year`, `missing_date_count`.
- **Saved-plan calculation:** Member 3's `POST /api/buildings/{id}/plans` can import and call `simulation.calculate(...)` and `recommendation.evaluate_recommendation(...)` directly so saved plans use the authoritative server engine.

## 3. M4 → M2 (QA & Calibration)
- **Parity fixture:** Add Member 4's `docs/qa/audit_days.json` cases to `shared/test_vectors/simulation_parity.json` when available.
- **Threshold calibration:** Update `T1_OVERFLOW_RATIO`, `T2_INCREMENTAL_GAIN_L`, and `T3_SHORTFALL_RATIO` in `backend/recommendation.py` once Member 4 completes the Week 2 survey calibration.
