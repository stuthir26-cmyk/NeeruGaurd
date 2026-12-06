# Recommendation threshold calibration (PRD §11 Q3)

Owner: Member 4 · Status: **applied in `backend/recommendation.py` on 6 Dec 2026, still provisional (synthetic data)** · Needs: re-run on survey data

## Proposal in one line

Keep **T1 = 0.25** and **T2 = 5,000 L**, raise **T3 from 0.30 to 0.50**, change rule (a) to read the
overflow ratio of the **existing (baseline) tank**, not of the candidate tank, and fire rule (b) only when the
gain is below T2. The last change matters far more
than any threshold value.

## How this was run

`python docs/qa/calibration/calibrate_thresholds.py --compare` runs five building archetypes through
`backend/simulation.py` for three rainfall years and every candidate tank, then scores the rules.

- **Buildings.** Five synthetic archetypes (seed Hostel A, small PG, apartment block, primary school, large
  hostel). They are plausible shapes, not surveyed buildings. Once `docs/pilot/survey.csv` has consented rows,
  run with `--buildings docs/pilot/survey.csv` instead.
- **Rainfall.** `docs/sample_rainfall_2024.csv` (synthetic, 940 mm, 56 rain days) as the normal year, scaled
  ×1.3 and ×0.7 for a wetter and a drier year. Real ERA5 years for Kengeri could not be fetched from this
  environment; replace these with two real years from the app before sign-off.
- **Yardstick.** A larger tank "helps" when it adds at least 5,000 L of modelled use per year for every
  1,000 L of extra capacity. Rule (a) ("compare more storage") should fire when storage helps, and not otherwise.

## What the sweep shows

| Finding | Evidence (from the sweep output) |
|---|---|
| Undersized tanks overflow 29–64% of captured water; adequately sized ones 0–13%. | Hostel A 1,000 L: 0.29 normal, 0.44 wetter. Small PG 500 L: 0.53. Apartment 5,000 L: 0.13. |
| The candidate tank almost always overflows less than T1, by design. | Hostel A → 2,000 L: candidate overflow 0.00, yet gain is **22,040 L/yr**. |
| So with today's code, rule (a) rarely fires and rule (b) ("more tank alone may add little") fires instead, which is the opposite advice. | Current rules match the yardstick in **14 of 45** rows. |
| Reading the baseline overflow instead fixes this. | Same thresholds, baseline overflow: **36 of 45** rows. T1 between 0.20 and 0.25 scores best; 0.30 drops to 31. |
| T2 barely matters between 2,000 and 10,000 L. | 36/45 at 2,000, 5,000 and 10,000 L; 33/45 at 20,000 L. Keep 5,000 L. |
| Rule (b) also needs a gain check: without it, it fires for upgrades that add 5,036 L (Hostel A, drier) and 38,050 L (apartment, normal). | With `incremental_used_l < T2` added, rule (b) never fires where storage helps (3 rows, all with gain below 5,000 L). |
| Shortfall is high everywhere in Bengaluru's dry months (36–93% of demand), so T3 = 0.30 fires for every building. | At T3 = 0.50, rule (b) fires only where extra storage adds nothing (apartment block in the drier year: gain 0 L). |

## Proposed rule text for Member 2

```
base_overflow_ratio = baseline.overflow_l / baseline.captured_l
(a) base_overflow_ratio ≥ T1 and incremental_used_l ≥ T2          → "Compare more storage against demand and quote."
(b) candidate.shortfall_l ≥ T3 × demand_total and base_overflow_ratio < T1
    and incremental_used_l < T2                                     → "More tank capacity alone may add little."
(c) unchanged
T1 = 0.25, T2 = 5,000 L, T3 = 0.50
```

Applied on 6 Dec 2026: `evaluate_recommendation` takes `baseline_totals`, and the plan route, the seed and
`compare_options` pass the existing tank's totals. The seeded 2,000 L plan now gets rule (a). Tests:
`backend/tests/test_recommendation_baseline.py`.

## Limitations

- Synthetic buildings and synthetic rainfall. The numbers show the *shape* of the problem, not pilot results.
- The yardstick (5,000 L per 1,000 L added) is itself a judgement; a cost-based one (₹ per incremental litre
  against the municipal tanker price) would be better once quotes are surveyed.
- Flat daily demand. Schools empty out in holidays (PRD §11 Q5), which raises overflow and would change T1.
