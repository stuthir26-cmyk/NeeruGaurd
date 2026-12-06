# Member 4 Progress Log

**Owner:** Member 4 (pilot evidence, QA and pitch) · PRD §3, §8 audits, F9 consent, release QA

| Deliverable | Status | Where |
|---|---|---|
| Consent form and one-page survey sheet | Done (Kannada version still needs a native-checked translation) | `docs/pilot/consent_form.md`, `docs/pilot/survey_sheet.md` |
| Anonymised survey data, 3–5 buildings | **Not started: needs fieldwork.** Header-only CSV ready | `docs/pilot/survey.csv` |
| Five hand-audited simulation days as fixtures | Done; pass in pytest and vitest | `docs/qa/audit_days.json`, `backend/tests/test_audit_days.py`, `frontend/src/lib/audit.test.ts` |
| Threshold calibration (T1–T3) | Provisional on synthetic data; proposal for Member 2 | `docs/qa/calibration/` |
| End-to-end QA script | Done; API half automated | `docs/qa/demo_journey.md`, `backend/tests/test_demo_journey_api.py` |
| QA run 1 with bug list | Done: fail, 9 P0 (8 ui, 1 sim) | `docs/qa/runs/2026-12-06.md` |
| Case study | Template with synthetic demo building | `docs/pilot/case_study.md` |
| SDG 6/11/12/13 mapping with limitations | Done | `docs/pitch/sdg_mapping.md` |
| 4-minute pitch deck and script | Done; rehearsal log empty | `docs/pitch/pitch_deck.html`, `docs/pitch/pitch_script.md` |
| Release go/no-go checklist | Done | `docs/qa/release_checklist.md` |

## Handoffs

- **Member 2:** audited fixtures are live in both test suites. Please review the rule (a) change and T3 = 0.50 in
  `docs/qa/calibration/threshold_calibration.md` (QA bug #9).
- **Member 1:** QA bugs #1–#8 and #10–#13 block the UI journey; the main one is wiring the pages to the API.
- **Member 3:** export matched on-screen plan totals; Pillow deprecation (#14) is low priority.
