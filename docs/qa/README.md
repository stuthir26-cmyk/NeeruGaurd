# QA (Member 4)

| File | What it is |
|---|---|
| `audit_days.json` | Five hand-audited simulation days (wet overflow, dry empty, partial, opening full, 29 Feb) plus a chained five-day run. Tested by `backend/tests/test_audit_days.py` and `frontend/src/lib/audit.test.ts`. |
| `demo_journey.md` | The end-to-end QA script (the demo journey), run at 1440 / 390 px in English and Kannada. |
| `runs/` | One report per QA run with step results and a bug list; `ui_smoke.cjs` is the Playwright helper. |
| `calibration/` | Threshold sweep script and the proposed T1/T2/T3 values for the recommendation rules. |
| `release_checklist.md` | Go/no-go list for tagging a release. |

The backend half of the journey is automated in `backend/tests/test_demo_journey_api.py`.
