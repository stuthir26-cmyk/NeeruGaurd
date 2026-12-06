# Demo journey QA script

Owner: Member 4 · Run at the end of build weeks 2 and 3, and before any release tag.
Results of each run go in `docs/qa/runs/<date>.md`; each failure becomes a GitHub issue labelled `ui`, `sim`
or `records` with a priority (P0 blocks the demo, P1 must fix before release, P2 can wait).

## Setup

```sh
cd backend && pip install -r requirements.txt && python seed.py && uvicorn app.main:app --port 8000
cd frontend && npm ci && npm run dev    # Vite forwards /api to the backend on :8000
```

Seeded building: **Kengeri Hostel A** (synthetic) · 100 m² roof · factor 0.8 · 500 L/day · existing 1,000 L tank ·
access token `neeruguard-demo-kengeri-hostel-a`.

Run the whole script four times: **1440 px English, 1440 px Kannada, 390 px English, 390 px Kannada**.
At every step also check: no horizontal scroll, every number shows unit + period + evidence label, no combined
"water saved" figure, and the step can be done with the keyboard alone (Tab, Enter, arrow keys on chips).

The backend half of steps 1–9 is automated in `backend/tests/test_demo_journey_api.py`; run `pytest` first.
If it fails, stop and file a `sim` or `records` bug before testing the UI.

## Steps

| # | Do | Expected result |
|---|---|---|
| 1 | Open the app. In the building switcher pick **Kengeri Hostel A**. | Building page shows 100 m², 0.8 (marked "default, not confirmed"), 1,000 L, 500 L/day, locality Kengeri. Data comes from `GET /api/buildings/kengeri-hostel-a`. |
| 2 | On Plan, choose **Historical year** and load the latest allowed year (or, offline, **Measured CSV** with `docs/sample_rainfall_2024.csv`). | Provenance line shows source, model, coordinates, date range and fetched time. Sample CSV shows 366 of 366 days and "complete year". An incomplete file shows the incomplete-data state and no full-year estimate. |
| 3 | Move the capacity slider from **1,000 L to 2,000 L** (also type 2000 in the box beside it). | All four outcomes change on the same rainfall: usable litres ↑, overflow ↓, fully covered days ↑, shortfall ↓. Captured litres stay the same. For the sample CSV: captured 75,240 L at both sizes; used 53,200 → 75,240 L. |
| 4 | Compare the three seeded quotes (1,000 / 2,000 / 5,000 L). | Each option shows modelled use, incremental gain vs the 1,000 L tank, installed ₹ and ₹ per incremental modelled litre (blank where there is no gain). "Why this suggestion?" shows the rule and its inputs. |
| 5 | Pick the 2,000 L quote and **Save plan**. | Plan is saved by the server (`POST /plans`); reloading the page shows the same totals and the selected quote. |
| 6 | On Maintenance, assign **Filter cleaning** to "Caretaker", due in 7 days. | Task appears as **Open** with issue type, assignee and due date. A second click on Assign (or a dropped connection retry) does not create a duplicate. |
| 7 | Mark the task **Done** with the note "Mesh cleaned". | Status is Done, a completion timestamp shows, evidence reads "user-reported completion", and the task history lists both events. |
| 8 | On Impact, add one **reported use** entry (400 L) and two **dedicated meter** readings for meter `RM-01` a week apart (20,000 L, then 20,750 L). | Reported use and meter volume (750 L for the period) appear on **separate** cards with their evidence labels. Modelled use stays on its own card. No combined total anywhere. |
| 9 | **Export** CSV and PDF. | Files download. Profile, rainfall provenance, plan totals and monthly chart, selected quote, task trail and records by evidence class are present. Assignee names are redacted. Plan totals match the screen from step 5. |

## Pass rule

A run passes when every step meets its expected result in all four configurations and no P0 issue is open.
