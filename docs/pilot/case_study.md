# Case study: NeeruGuard in Kengeri

Owner: Member 4 · Status: **template, filled with the synthetic demo building only**.
Survey rows (`docs/pilot/survey.csv`) are not collected yet, so there are no pilot results in this file.
Replace section 3 with surveyed buildings once consent and data exist.

## 1. Question

Can a building manager in Kengeri use a daily storage replay, their own tank quotes and a maintenance log to
make a better tank decision, and report its effect honestly?

## 2. Method

- **Sample.** Planned: 3–5 consented buildings (hostels, PGs, apartments, schools). Current: 0 surveyed; one
  synthetic seed building, Kengeri Hostel A.
- **Model.** Daily water balance (PRD §8): rain is collected before same-day demand; overflow is computed
  before demand is drawn. Five days were hand-audited (`docs/qa/audit_days.json`) and match the engine and the
  browser replay exactly.
- **Rainfall.** ERA5 reanalysis via Open-Meteo for a real year, or a measured CSV. The demo uses
  `docs/sample_rainfall_2024.csv`, which is **synthetic** (940 mm, 56 rain days).
- **Evidence classes**, never added together: *modelled* (simulation), *reported use* (what the manager says
  was used), *dedicated meter* (paired readings on the rainwater line). Utility-meter readings are context only.

## 3. Results (synthetic demo building, modelled only)

Kengeri Hostel A: 100 m² roof, factor 0.8 (default, not confirmed), 500 L/day non-drinking demand.

| Tank | Captured | Modelled use | Overflow | Shortfall | Fully covered days | Installed ₹ | ₹ per extra modelled L |
|---|---|---|---|---|---|---|---|
| 1,000 L (existing) | 75,240 L | 53,200 L | 22,040 L | 129,800 L | 96 | — | — |
| 2,000 L | 75,240 L | 75,240 L | 0 L | 107,760 L | 116 | 26,000 | 1.18 |
| 5,000 L | 75,240 L | 75,240 L | 0 L | 107,760 L | 116 | 47,000 | no gain over 2,000 L |

All rows: modelled, synthetic 2024 series, 366 days. ₹ per litre is for the first year of modelled use only;
a tank lasts many years, so the per-litre cost over its life is lower.

**Reading it.** On this series the 1,000 L tank spills 29% of what it collects. Doubling it captures all of
that, adding 22,040 L of *potential* use. Going to 5,000 L adds nothing more, because rain, not storage, is the limit
for the other 59% of demand. That second point is the decision a manager actually needs.

**Reported use:** none yet. **Dedicated meter:** none yet. These will be reported in their own rows, for the
sample only.

## 4. What changed in the product because of this audit

- Recommendation rule (a) compared the candidate tank's overflow, so it advised against the 2,000 L tank in
  the table above. Proposed fix and thresholds: `docs/qa/calibration/threshold_calibration.md`.
- QA run 1 (`docs/qa/runs/2026-12-06.md`) found the API journey complete and the UI not yet wired to it.

## 5. Limitations

- One synthetic building and synthetic rainfall: these are illustrations, not pilot findings.
- Flat daily demand; schools and hostels empty in holidays, which changes overflow.
- Collection factor 0.8 is a default until the roof and gutter are inspected.
- Modelled use is potential use. It is not water saved, and it is not a utility-bill saving.
- Overflow is not automatically lost; it may recharge groundwater on site.
- District groundwater status (Bengaluru Urban is listed as over-exploited in the 2025 assessment) describes
  the district, not any one building.
