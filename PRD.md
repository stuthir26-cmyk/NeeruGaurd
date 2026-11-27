# NeeruGuard — Product Requirements Document

| | |
|---|---|
| **Product** | NeeruGuard: roof rainwater planning, maintenance accountability and evidence-labelled use records |
| **Stage** | Local prototype (v0.1.0), Kengeri pilot |
| **Document version** | 1.1, 27 November 2026 |
| **Supersedes** | `NeeruGuard_PRD.pdf` v1.0 (design-stage PRD). This version reconciles that design with what the prototype source actually does. |
| **Status** | Draft for team review |

**How to read this document.** Statements about the prototype come from reading the source in `frontend/` and `backend/`. Targets come from the v1.0 design PRD, UI blueprint and team build prompts. Anything that comes from neither, and is our own interpretation, is marked **_(inferred)_**. In the requirement tables, the *Prototype* column says how far the current code gets:

- ✅ **Built**: works in the prototype as specified.
- 🟡 **Partial**: some of it exists; the gap is described.
- ❌ **Not built**: specified but absent from the code.

---

## 1. Summary

NeeruGuard is a browser-based tool for managers of hostels, apartment blocks and schools in and around Kengeri, Bengaluru. A manager describes a building's roof, tank and daily non-drinking demand, replays a real historical rainfall year day by day, and compares tank sizes against their own supplier quotations. They then assign maintenance work (filter and gutter inspections) to a named person and record what water was actually used, with every figure labelled by how much evidence stands behind it.

The core story is **Plan → Act → Track**: one building, followed from a tank decision to a completed maintenance task to a dated use record.

## 2. Problem

A roof-yield calculator gives an annual number. It cannot tell a manager whether a tank will overflow in a wet week, run dry in a dry week, or whether anyone will actually clean the filter and use the water. Three gaps follow:

1. **Sizing without time.** Annual yield hides the day-to-day interaction between rainfall, storage and demand, which is what decides whether a bigger tank is worth its price.
2. **No accountability.** Rainwater systems degrade when gutters and filters are not maintained, and there is rarely a record of who was meant to do what and when.
3. **Inflated impact claims.** "Water saved" totals usually mix modelled potential with guesses. Managers, funders and auditors cannot tell what was measured.

Context from the v1.0 research: the 2025 national groundwater assessment lists Bengaluru Urban and Bengaluru Rural among Karnataka's over-exploited districts. District classifications say nothing about any single building, and NeeruGuard does not claim they do. KSCST's RWH Advisor (2016) already estimates roof harvest; NeeruGuard's contribution is the **daily storage replay plus the recorded action-and-evidence loop**, not roof-harvest estimation itself.

## 3. Goals and success criteria

| Goal | Success criterion | Prototype |
|---|---|---|
| **G1. Useful tank choice** | Compare at least three capacities plus a free slider over the *same* daily rainfall and demand series; show usable litres, overflow litres, fully covered days and incremental gain. | 🟡 All four outcomes and three default quotes are shown; incremental gain is shown in the recommendation text; ₹ per incremental litre is missing. |
| **G2. Traceable work** | A user can report a fault, assign an owner and due date, and close it with a timestamp and optional photo. | 🟡 Create, assign and close with timestamp work; due date is always "today", and there is no photo. |
| **G3. Honest impact** | Separate cards for modelled usable water, user-reported use and dedicated-meter use; never a combined "water saved" total. | ✅ Separate cards and evidence labels throughout. Measured volume from paired readings is not yet computed. |
| **G4. Demo reliability** | The sample building works offline; API failure shows a clear retry or upload path; the full journey runs without sensor hardware. | ✅ Planning and comparison run fully client-side on synthetic data; rainfall fetch failure suggests CSV upload. A bundled sample CSV does not exist yet. |

**Pilot success** (from v1.0): a working journey for one pilot building, three capacity options, passing mass-balance checks, one completed task, and clearly separated simulated, reported and measured cards. Results are reported for the sample only.

## 4. Non-goals

The pilot will not do the following:

- Certify potable-water safety. NeeruGuard covers **non-drinking use only**.
- Provide roof structural design or legal/compliance advice.
- Detect blockages automatically, or integrate live IoT sensors.
- Claim utility-bill savings without matching baselines.
- Run a contractor or supplier marketplace.
- Claim citywide or watershed-level impact.
- Store real building or personal data on a public deployment until auth and durable storage exist (see §9).

## 5. Users

| Role | Main job | Access in pilot |
|---|---|---|
| **Building manager** | Set up the building, compare tanks, decide on investment, review outcomes | Create and edit the profile and quotes; view all records |
| **Maintenance lead / caretaker** | Inspect filter and gutter, record the fault and its completion; enter use readings on a phone | Update assigned tasks, add records |
| **Team researcher** | Collect consented pilot data, validate the model, export an anonymised case study | Demo admin; names redacted in export |

The prototype has **no accounts or roles**: anyone who opens the app can do everything. Role separation is a requirement for any real-data deployment.

**Primary journey:** create building → load an Open-Meteo historical year or upload measured rainfall → replay the existing tank → compare options and quotes → choose a plan → assign an inspection → mark it complete → add dated use or meter records → export a report labelled by evidence level.

The prototype supports every step except "save chosen plan" and "export".

## 6. Product as built (prototype v0.1.0)

The UI is a single-page React app with five sections. Desktop has a left sidebar; below 700 px it switches to a bottom navigation bar. A header toggle switches between English and Kannada.

### 6.1 Overview
- Hero panel ("Make every litre count") with a call to action into Plan & compare.
- Three evidence cards: **modelled** potential use with the existing tank, **open maintenance tasks**, and **user-reported use** (sum of staff-entered `reported_use` records).
- A "Next steps" prompt that changes once the building is saved.

### 6.2 Building
- Profile form: name, type (hostel / apartment / school), locality, effective roof area (m²), collection factor (0–1, default 0.8), existing tank (L), occupants, non-drinking demand (L/day), budget (₹), latitude, longitude. It is pre-filled with the synthetic "Kengeri Hostel A" (100 m², 0.8, 1,000 L, 20 occupants, 500 L/day, ₹50,000).
- **Save profile** posts to the API, which gives the building an id. Tasks, records and quotes only persist after this.
- Rainfall source panel:
  - **Historical year** (1940 to last full year): fetches daily `precipitation_sum` from the Open-Meteo archive (ERA5, Asia/Kolkata) for the building's coordinates.
  - **Measured CSV** (`date,rainfall_mm`, at most 1 MB): validated for duplicates, negatives and missing dates, and flagged if it is not a complete calendar year.
  - The active source label and day count are always shown, e.g. "Open-Meteo reanalysis estimate · ERA5 · 2024 · 366 days".
- Until real rainfall is loaded, the app uses a **synthetic illustrative 2025 series** and says so.

### 6.3 Plan & compare (hero screen)
- **Tank capacity slider**, 500–10,000 L in 500 L steps, with the current tank marked.
- **Quote chips** to jump to a quoted capacity. Three demo quotes are pre-loaded (1,000 L ₹18,000; 2,000 L ₹26,000; 5,000 L ₹47,000).
- **Four live outcomes** for the selected capacity: water available for use, water overflowing, days with demand met in full, and the installed quotation (or "Quote needed").
- **"Why this suggestion?"**: if overflow exceeds 40% of used water, the app suggests checking additional storage; otherwise it suggests checking demand before adding volume. It quotes overflow, unmet demand and the extra usable litres over the current tank, and states that this is modelled and not a measured saving.
- **Monthly water balance** bar chart (used vs overflow, Jan–Dec), built with plain CSS.
- **Compare quotations**: a card per quote with usable litres, overflow and price, plus an "Add quote" form (capacity, installed ₹, footprint m²).
- The slider and comparison recompute **in the browser** for instant feedback.

### 6.4 Maintenance
- "Report or assign an inspection": issue (free text, default "Filter inspection") and responsible person (default "Caretaker").
- Maintenance log listing issue, assignee, due date and status; **Mark complete** stamps a completion time, labels it "Completed, user-reported", and appends a `task_event` audit row on the server.
- On-screen copy: "A completed task does not prove water was saved."

### 6.5 Impact
- Three cards: **modelled** use (selected capacity), **user-reported** use (sum), and **dedicated-meter** status ("Readings available" once there are two or more readings, otherwise "No paired readings"), with the warning "Do not infer savings from a utility meter".
- Record entry form: evidence category (user-reported harvested-water use / dedicated rainwater meter reading / whole-building utility meter reading) and a value in litres.
- Evidence trail listing each dated record and its category.

### 6.6 Cross-cutting
- **Bilingual labels**: the navigation, section titles, Save button and the four evidence labels have Kannada strings. Body copy, form labels and messages are English only.
- **Offline-tolerant demo**: before a building is saved, tasks and records are kept in memory and the app says "Demo task only. Save building for persistence."
- **Footer disclaimer** on every screen: "Values are estimates unless evidence labels say otherwise · Non-drinking use only."
- **Accessibility basics**: labelled inputs, an aria-labelled slider and chart, visible focus rings, a status-role notice bar.

## 7. Functional requirements

Priorities: **P0** is required for the pilot demo, **P1** is required before real pilot data, **P2** comes later. IDs F1–F8 match the v1.0 PRD; F9 onward are added here.

### F1 · Building profile (P0)
| Requirement | Prototype |
|---|---|
| Fields: name/code, type, locality, coordinates (or a selectable Kengeri default), effective roof m², collection factor 0–1, installed storage L, occupants, non-drinking demand L/day, optional budget ₹ | ✅ |
| Optional available tank footprint m² on the profile | ❌ Footprint exists only on quotes |
| Server-side validation: positive roof, occupants > 0, factor 0–1, lat/lon ranges | ✅ Pydantic |
| Client-side validation that shows the offending field and blocks invalid saves | ❌ Inputs accept any number; errors surface only as raw API text |
| Edit an existing profile (PATCH) and keep an edit history | ❌ Saving again creates a **new** building record |
| Building switcher / list of saved buildings | ❌ `GET /api/buildings` exists but the UI doesn't use it |
| Profile survives a page reload | ❌ The UI always starts from the sample building **_(inferred: needs a "last building" or switcher)_** |

### F2 · Rainfall data (P0)
| Requirement | Prototype |
|---|---|
| Fetch a complete historical year of daily `precipitation_sum` from the Open-Meteo archive, Asia/Kolkata, for the building's coordinates | ✅ ERA5 pinned |
| Record source, model, coordinates and fetch time with the series | 🟡 Returned by the API and shown as a label; not persisted with any saved plan |
| Reject years with missing days; never silently fill gaps | ✅ |
| CSV upload `date,rainfall_mm`: reject negative, duplicate and missing dates; flag an incomplete year | ✅ |
| Report exact row errors for a bad CSV | 🟡 A single error message, not per-row |
| Show year completeness, missing-date count and a small rainfall preview | 🟡 The day count and an "incomplete period" flag are shown; no preview |
| Ship a sample CSV that works offline | ❌ No `docs/` sample |
| Loading state ("Fetching estimated rainfall…") that keeps the previous chart with a stale badge | 🟡 Text notice only |

### F3 · Daily water-balance simulation (P0)
| Requirement | Prototype |
|---|---|
| Daily mass balance per the calculation contract (§8) | ✅ Implemented identically in Python (`calculate`) and TypeScript (`localReplay`) |
| Configurable opening storage (default 0 L), rejected if above capacity | 🟡 API supports `opening_l`; the UI always uses 0 |
| Same rainfall and demand series for every option compared | ✅ |
| Daily series plus totals (captured, used, overflow, shortfall, fully covered days, empty days, end storage) | ✅ |
| Mark a run incomplete if it has fewer than 365/366 valid days | 🟡 Only CSV upload flags it; `/api/simulate` does not |
| State the "collected before same-day demand" assumption next to results | ✅ |
| The API is the calculation authority for **saved** plans; the client replay is a preview only | ❌ The UI never calls `/api/simulate`, and plans cannot be saved |

### F4 · Tank comparison and recommendation (P0)
| Requirement | Prototype |
|---|---|
| A slider over a set range, plus a typed capacity input | 🟡 Slider only (500–10,000 L, 500 L steps); no typed input |
| At least three user-entered quotes (capacity, installed ₹, footprint, supplier note) | 🟡 Three demo quotes plus "Add quote"; no supplier-note field in the UI; footprint saves as 0 when left blank |
| Persist quotes per building and reload them | 🟡 Saved to the API once a building is saved, but never re-read, so a reload loses them |
| Show baseline vs choice and the marginal usable litres | ✅ In the recommendation text |
| Show ₹ per incremental modelled litre for the selected year | ❌ |
| Recommendation rules: (a) frequent overflow and material gain → "compare more storage against demand and quote"; (b) high shortfall, rare overflow → "more capacity alone may add little"; (c) uncertain collection factor → suggest a roof/gutter inspection | 🟡 Only a two-way rule on overflow > 40% of use |
| A quote-free option shows "Cost not supplied"; no invented payback | ✅ "Quote needed" |
| Save the selected option as the building's plan | ❌ |

### F5 · Maintenance tasks (P0)
| Requirement | Prototype |
|---|---|
| Create a task with issue, owner and due date | 🟡 The due date is hard-coded to today |
| Issue type picklist: blocked gutter, filter cleaning, leak, other | ❌ Free text |
| Status open / in progress / done | 🟡 Open and done only |
| Close with a note and completion timestamp, labelled "user-reported completion" | 🟡 Timestamp and label yes; the note is fixed to "Inspection complete" |
| Append-only task event history | ✅ A `task_event` row on completion (not on create) |
| Optional consented photo, with size and type checks and private storage | ❌ |
| Filters (by status, assignee, due) | ❌ |
| No duplicate task when a connection drops | ❌ No idempotency key **_(inferred)_** |

### F6 · Water-use records and evidence (P0)
| Requirement | Prototype |
|---|---|
| Dated record with category `reported_use` / `dedicated_meter` / `utility_meter` and a value in litres | 🟡 The date is always today |
| Meter identity, period and unit on meter readings | 🟡 The API accepts `meter_id`; the UI has no field; no unit or period fields |
| Show "measured use" **only** from paired dedicated-meter readings, computed as a difference between readings | 🟡 Detects two or more readings but computes no volume |
| Utility-meter consumption is never presented as rainwater savings | ✅ |
| Never show a "verified saved litres" badge for an unmeasured building | ✅ |

### F7 · Report export (P1)
| Requirement | Prototype |
|---|---|
| PDF and CSV export: profile assumptions, rainfall provenance, simulation chart and totals, selected quote, task audit trail and evidence classification | ❌ |
| Export mirrors the current filters; contact details redacted by default | ❌ |

### F8 · Language and mobile (P1)
| Requirement | Prototype |
|---|---|
| Kannada and English for the core form, navigation, recommendation and units; original user text kept as entered | 🟡 Navigation and a few labels only |
| Responsive layout with no horizontal scroll at 390 px | ✅ Breakpoints at 1,100, 700 and 410 px **_(not verified on a device)_** |
| A caretaker completes a task or enters a reading in under one minute on a phone, with large tap targets and native camera input | 🟡 Layout works; no camera input |

### F9 · Data protection and access (P1, new)
| Requirement | Prototype |
|---|---|
| Authentication; real building records visible only to authorised users | ❌ All endpoints are public |
| Role-based permissions per §5 | ❌ |
| No collection of student or occupant identities | ✅ Only an occupant count |
| Export and delete route for pilot records | ❌ |
| Consent recorded before any real building data or photo is stored | ❌ Procedural, owned by Member 4 |

### F10 · Assumption visibility (P2, new)
| Requirement | Prototype |
|---|---|
| An "assumptions" drawer reachable from every metric (roof area, factor, demand, rainfall source, model order) | ❌ Assumptions appear as scattered captions **_(the drawer comes from the UI blueprint)_** |

## 8. Calculation contract

For each day *d*, with prior stored volume *S* (opening storage on day 1):

```
capture    = rainfall_mm × roof_m2 × factor          # litres (1 mm on 1 m² = 1 L)
overflow   = max(0, S + capture − capacity)
available  = min(capacity, S + capture)
used       = min(available, demand_l_day)
S_next     = available − used                        # end-of-day storage
shortfall  = demand_l_day − used
fully covered day ⇔ shortfall < 1e-6
empty day         ⇔ S_next < 1e-6
```

**Assumption:** rainfall is collected before that day's demand. This is shown in the UI and fixed across every comparison.

**Worked example:** 100 m² × 20 mm × 0.8 = **1,600 L** captured. An initially empty 1,000 L tank overflows 600 L; an initially empty 2,000 L tank retains 1,600 L. One day says nothing about annual savings.

**Terminology rules:** collected-but-unused water is *stored*, not *saved*. Overflow is not automatically lost to the watershed. Simulated use is *potential* use.

**Invariant:** over a full replay, `opening + captured = used + overflow + end_storage`.

**Required unit tests:**

| Case | Prototype |
|---|---|
| 1,600 L one-day example; capacity limits overflow | ✅ `test_capture_and_capacity` |
| Mass balance over the replay | ✅ `test_mass_balance` (opening = 0 only) |
| No rainfall | ❌ |
| Zero demand | 🟡 Covered implicitly by the first test |
| Opening tank full | ❌ |
| Leap year (366 days) | ❌ |
| No negative storage | ❌ |
| Client `localReplay` matches server `calculate` on the same input | ❌ **_(inferred: needed because the logic is duplicated)_** |

Both existing tests pass (2/2, checked 27 Nov 2026).

## 9. Architecture and tech overview

### 9.1 As built

```
┌──────────────────────────── Browser ────────────────────────────┐
│ React 19 + TypeScript + Vite 6 (single file: src/main.tsx)       │
│  • UI state in useState; no router, no state library             │
│  • localReplay(): client copy of the simulation for the slider   │
│  • CSS bar chart (no chart library)                              │
│  • API base URL from VITE_API_URL (default http://localhost:8000)│
└───────────────┬─────────────────────────────────────────────────┘
                │ JSON / multipart over HTTP (CORS: CORS_ORIGINS)
┌───────────────▼─────────────────────────────────────────────────┐
│ FastAPI + Pydantic v2 (backend/main.py)                          │
│  • calculate(): pure daily water-balance function                │
│  • Open-Meteo archive client (urllib, 20 s timeout)              │
│  • SQLite via stdlib sqlite3; DB path from NEERUGUARD_DB         │
│    Single table items(id, kind, building_id, payload JSON,       │
│    created_at), with kind ∈ building | quote | task |            │
│    task_event | record                                           │
└───────────────┬─────────────────────────────────────────────────┘
                │ HTTPS
        archive-api.open-meteo.com (ERA5 reanalysis)
```

**API surface (implemented):**

| Method & path | Purpose |
|---|---|
| `GET /api/health` | Liveness; reports the storage mode |
| `POST /api/buildings` / `GET /api/buildings` | Create or list buildings |
| `POST /api/simulate` | Run the replay (roof, factor, demand, capacity, opening, rainfall[]) → totals + daily |
| `GET /api/rainfall?year=&lat=&lon=` | Open-Meteo historical year → series with source metadata |
| `POST /api/rainfall/upload` | Validate a CSV → series, `complete_year` flag |
| `POST`/`GET /api/buildings/{id}/quotes` | Tank quotations |
| `POST`/`GET /api/buildings/{id}/tasks` | Maintenance tasks |
| `PATCH /api/buildings/{id}/tasks/{task_id}?note=` | Mark done; writes a `task_event` |
| `POST`/`GET /api/buildings/{id}/records` | Water-use and meter records |

**Not yet implemented, but in the v1.0 contract:** `PATCH /api/buildings/{id}`; `observed_at` on quotes; `photo_ref` on tasks; `units` on records; any export endpoint.

**Differences from the v1.0 tech plan:** the plan named Recharts and SQLAlchemy with migrations; the prototype uses a hand-rolled CSS chart and raw `sqlite3` with a generic JSON-payload table. That is fine for a prototype, but a typed schema and migrations are needed before PostgreSQL (§9.2).

### 9.2 Target for a real-data pilot
- **Frontend:** Vercel (static Vite build), `VITE_API_URL` set per environment.
- **API:** FastAPI on Vercel Functions or a persistent host.
- **Database:** managed PostgreSQL with typed tables (`buildings`, `building_versions`, `quotes`, `plans`, `tasks`, `task_events`, `records`, `rainfall_runs`) through SQLAlchemy and Alembic, with a configurable DB URL. **_(Table list inferred from the requirements.)_**
- **Photos:** private object storage with size and type checks and signed URLs.
- **Auth:** required before any real record is stored.
- **Do not** deploy the SQLite API to Vercel for real records: function filesystems are temporary, so data would be lost. Until the items above are done this is a local-only prototype, and no real building or person data should go on a public instance.

### 9.3 Code-quality notes for the next iteration **_(inferred, from code review)_**
- `main.tsx` is one ~70-line file of very long lines. Split it into components (pages, forms, chart), an API client and a shared `types.ts`.
- The quote form reads values with `document.querySelector`; move it to controlled inputs.
- API errors reach the user as raw response text; map them to friendly messages per field.
- The simulation logic exists twice (Python and TypeScript). Either test the two against each other or generate one from the other.
- There is no frontend lint or test script, and no CI.

## 10. Non-functional requirements

| Area | Requirement |
|---|---|
| **Honesty** | Every number shows its unit, period and evidence label (modelled / user-reported / dedicated-meter). No combined "saved" total anywhere, including exports. |
| **Provenance** | Each rainfall run carries its source (Open-Meteo ERA5 estimate vs uploaded measured), model, coordinates, date range and fetch time. |
| **Performance** | The slider recomputes a 366-day replay instantly on the client **_(inferred target: under 50 ms on a mid-range phone)_**. |
| **Reliability** | Rainfall fetch failure shows a retry and CSV alternative and never fabricates data. Task create is idempotent. |
| **Accessibility** | Associated labels, keyboard-operable slider, visible focus, a chart legend that does not depend on colour alone, readable contrast. |
| **Localisation** | English and Kannada for core flows; units stay as English abbreviations alongside Kannada helper text. |
| **Responsiveness** | No horizontal scroll at 390 px; single-column charts on small screens. |
| **Privacy** | Synthetic demo data by default; no occupant identities; consent before real data or photos; contact details redacted in exports. |
| **Units and formats** | mm, m², L, L/day, ₹; ISO `YYYY-MM-DD` dates; rainfall days in Asia/Kolkata; en-IN number formatting. |

## 11. Open questions

1. **Same-day overflow order.** The model computes overflow *before* that day's demand is drawn, so a full tank can overflow water that would have been used the same day. This is conservative and matches the v1.0 contract. Should it stay that way, or should the model draw demand first on rainy days? It changes results for small tanks.
2. **What counts as a "plan"?** A saved plan needs defining: a capacity, a quote and a rainfall run snapshot? Is one active plan per building enough?
3. **Recommendation thresholds.** What counts as "frequent overflow", "material gain" and "high shortfall"? The prototype's 40% cut-off is arbitrary. Should Member 4's pilot audit calibrate these?
4. **Collection factor guidance.** Should the app suggest factors by roof material, or keep a single editable 0.8 default?
5. **Demand model.** Demand is a flat L/day. Do hostels and schools need weekday, term or vacation profiles? **_(inferred need: schools empty out in holidays, which changes overflow)_**
6. **Dedicated-meter volume.** Use consecutive-reading differences only, or require explicit start and end readings per period? How should meter resets be handled?
7. **Hosting choice.** Vercel Functions with PostgreSQL, or a single persistent host with SQLite and backups for a 3–5 building pilot?
8. **Auth model.** Is a simple shared building code or magic link enough for caretakers, or do they need individual accounts?
9. **Year range.** The UI caps the year at 2025 while the API allows up to last year. Should both derive it from the current date?
10. **Rainfall comparison.** Should the Plan screen compare a wet year with a dry year side by side (mentioned in Member 4's brief)?

## 12. Roadmap

### Phase 0: Prototype (done, v0.1.0)
Daily replay engine and API, Open-Meteo and CSV rainfall, slider and quote comparison, task create and complete with an audit event, evidence-labelled records, partial EN/KN, responsive layout, two passing unit tests.

### Phase 1: Demo-complete (target: end of build week 2, matching the v1.0 week-2 gate)
- F1: building PATCH and reload, building switcher, client-side field validation.
- F3/F4: load quotes from the API; typed capacity input; supplier note; ₹ per incremental litre; the three-rule recommendation; save the selected plan through `/api/simulate`.
- F5: due-date picker, issue-type picklist, in-progress status, completion note input.
- F6: date, meter_id and unit fields; dedicated-meter volume from paired readings.
- F2: bundled sample CSV in `docs/`; per-row CSV errors.
- Tests: the remaining §8 cases plus client/server parity.

### Phase 2: Pilot-ready (build week 3)
- F7: CSV and PDF export with provenance, assumptions, audit trail and redaction.
- F8: full Kannada pass; 390 px device review; native camera input for tasks.
- Consented survey of 3–5 Kengeri buildings; manual audit of five wet and dry simulation days.
- Deployment rehearsal only after the persistence decision (open question 7).

### Phase 3: Real-data pilot
- F9: auth and roles, PostgreSQL with migrations, private photo storage, an export/delete route.
- Assumptions drawer (F10), demand profiles (open question 5), wet-vs-dry year comparison.
- Case study with sample size and limitations; SDG 6/11/12/13 mapping.

### Later **_(inferred)_**
Multi-building portfolio view; reminders for overdue tasks; optional meter or sensor integrations, kept out of the pilot by the non-goals.

## 13. Team ownership

| Member | Owns |
|---|---|
| 1 | UI, forms, English/Kannada, responsive and accessibility |
| 2 | Rainfall provenance and the simulation engine, with its tests |
| 3 | API records, tasks, persistence, export |
| 4 | Pilot survey and consent, manual model audit, case study, pitch |

Each owner reviews their integration contract with the others at the end of weeks 1 and 2. Work goes on `feat/<area>` branches with PRs into `main`. Secrets and real photos are never committed.

## 14. References

1. Government of India, Rajya Sabha unstarred question 103, answered 1 Dec 2025 (2025 groundwater assessment): https://sansad.in/getFile/annex/269/AU103_EzYQmq.pdf?source=pqars
2. KSCST Rainwater Harvesting Cell, RWH Advisor launch, 22 Mar 2016: https://mail.kscst.org.in/rwh_files/rwh_cell.html
3. Open-Meteo Historical Weather API: https://open-meteo.com/en/docs/historical-weather-api
4. Vercel FastAPI docs: https://vercel.com/docs/frameworks/backend/fastapi
5. Vercel Functions runtimes and filesystem: https://vercel.com/docs/functions/runtimes

Source documents bundled with the prototype: `NeeruGuard_PRD.pdf` (v1.0), `NeeruGuard_UI_Blueprint.pdf`, `NeeruGuard_Team_Build_Prompts.pdf`.
