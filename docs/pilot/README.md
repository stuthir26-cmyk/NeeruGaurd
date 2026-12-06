# Pilot evidence (Member 4)

| File | What it is |
|---|---|
| `consent_form.md` | One-page consent form. Print it, and use a native-checked Kannada version where preferred. |
| `survey_sheet.md` | One-page survey sheet, filled in only after consent. |
| `survey.csv` | Anonymised survey rows. **Header only until fieldwork is done.** One row per consented building. |
| `case_study.md` | Case study template with the synthetic demo building filled in. |

## Rules for `survey.csv`

- Add a row only when `consent_recorded` is `yes`. Rows without consent are ignored by the calibration script.
- `survey_id` is `KG-01` … `KG-05`. No building names, street addresses, people's names or phone numbers.
- `locality` is an area name only (for example "Kengeri Satellite Town").
- `roof_share_to_tank_pct` is the share of the roof that drains to the tank (0–100; blank means 100).
- Units: m², L, L/day, ₹; dates `YYYY-MM-DD`.
- Raw sheets and photos stay in the survey lead's private folder, never in git.

After rows are added, re-run the threshold calibration on them:

```sh
python docs/qa/calibration/calibrate_thresholds.py --buildings docs/pilot/survey.csv --compare
```
