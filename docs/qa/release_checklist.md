# Release go/no-go checklist (v0.2.0)

Owner: Member 4. Tick every line, or record why not, before tagging a release.

## Automated

- [ ] `cd backend && pytest -q` passes, including `test_audit_days.py` and `test_demo_journey_api.py`.
- [ ] `cd backend && alembic upgrade head` works on an empty database.
- [ ] `cd frontend && npm ci && npm run build && npx vitest run` passes, including `audit.test.ts`.

## Demo journey

- [ ] Latest run in `docs/qa/runs/` passes all 9 steps at 1440 px and 390 px, in English and Kannada.
- [ ] No open P0 issues; every P1 is fixed or has an owner and date.
- [ ] Export (CSV and PDF) from seeded Kengeri Hostel A matches the on-screen plan totals.

## Evidence and data rules

- [ ] No screen or export shows a combined "water saved" total; every number shows unit, period and evidence label.
- [ ] Recommendation thresholds agreed with Member 2 and recorded in `calibration/threshold_calibration.md`.
- [ ] No real names, street addresses, photos or secrets in git; `docs/pilot/survey.csv` holds only consented, anonymised rows.
- [ ] Consent recorded for every surveyed building.

## Pitch

- [ ] Kannada strings reviewed by a native reader.
- [ ] Pitch rehearsed within 4 minutes at least twice (log in `docs/pitch/pitch_script.md`).
- [ ] Deployment only after the persistence decision (PRD §9.2); otherwise demo runs locally.
