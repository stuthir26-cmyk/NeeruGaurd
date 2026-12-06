"""Threshold calibration sweep for the F4 recommendation rules (Member 4, PRD §11 Q3).

Runs pilot buildings through backend/simulation.py for a normal, a wetter and a
drier rainfall year and prints overflow ratio, shortfall ratio and the
incremental modelled use of each larger candidate tank, so T1/T2/T3 can be set
from the spread of real cases instead of picked arbitrarily.

Usage (from the repo root):
    python docs/qa/calibration/calibrate_thresholds.py [--buildings docs/pilot/survey.csv]

With no survey file, it uses the synthetic archetypes below. Rainfall comes from
docs/sample_rainfall_2024.csv (synthetic); the wetter and drier years are that
series scaled by 1.3 and 0.7. Replace them with real ERA5 years from the app
(GET /api/rainfall?year=...) before final sign-off.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "backend"))

from simulation import RainDay, calculate  # noqa: E402

# Synthetic archetypes (NOT survey data): plausible Kengeri building shapes.
ARCHETYPES = [
    # name, roof_m2, factor, demand_l_day, existing_tank_l, candidate tanks
    ("Hostel A (seed)", 100, 0.8, 500, 1000, [2000, 3000, 5000]),
    ("Small PG", 80, 0.8, 300, 500, [1000, 2000, 3000]),
    ("Apartment block", 400, 0.75, 2500, 5000, [10000, 15000, 20000]),
    ("Primary school", 600, 0.8, 1500, 5000, [10000, 20000, 30000]),
    ("Large hostel", 250, 0.85, 4000, 2000, [5000, 10000, 15000]),
]


def load_rain(scale: float = 1.0) -> list[RainDay]:
    rows = []
    with open(REPO / "docs" / "sample_rainfall_2024.csv", encoding="utf-8") as fh:
        for line in csv.reader(fh):
            if line and line[0][:1].isdigit():
                rows.append(RainDay(date=line[0], rainfall_mm=float(line[1]) * scale))
    return rows


def load_survey(path: Path) -> list[tuple]:
    out = []
    with open(path, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if not row.get("survey_id") or row.get("consent_recorded", "").lower() != "yes":
                continue
            share = float(row.get("roof_share_to_tank_pct") or 100)
            if share <= 0:
                print(f"skipping {row['survey_id']}: no roof area drains to the tank", file=sys.stderr)
                continue
            tanks = sorted(
                {float(row[f"quote{i}_capacity_l"]) for i in (1, 2, 3) if row.get(f"quote{i}_capacity_l")}
            )
            out.append(
                (
                    row["survey_id"],
                    # Only the connected share of the roof drains to the tank.
                    float(row["roof_m2"]) * share / 100,
                    0.8,
                    float(row["daily_non_drinking_l"]),
                    float(row.get("existing_tank_l") or 0),
                    tanks,
                )
            )
    return out


def sweep(buildings: list[tuple]) -> list[dict]:
    years = {"normal": load_rain(1.0), "wetter": load_rain(1.3), "drier": load_rain(0.7)}
    results = []
    for name, roof, factor, demand, tank, candidates in buildings:
        for year_name, rain in years.items():
            base = calculate(roof_m2=roof, factor=factor, demand_l_day=demand, capacity_l=tank, rainfall=rain)
            bt = base.totals
            for cap in candidates:
                if cap <= tank:
                    continue  # only larger tanks are candidates
                t = calculate(roof_m2=roof, factor=factor, demand_l_day=demand, capacity_l=cap, rainfall=rain).totals
                results.append(
                    {
                        "building": name,
                        "year": year_name,
                        "baseline_l": tank,
                        "candidate_l": cap,
                        "base_overflow_ratio": bt.overflow_l / bt.captured_l if bt.captured_l else 0.0,
                        "base_shortfall_ratio": bt.shortfall_l / bt.demand_total_l if bt.demand_total_l else 0.0,
                        "cand_overflow_ratio": t.overflow_l / t.captured_l if t.captured_l else 0.0,
                        "cand_shortfall_ratio": t.shortfall_l / t.demand_total_l if t.demand_total_l else 0.0,
                        "incremental_l": t.used_l - bt.used_l,
                        "incremental_per_1000l_added": (t.used_l - bt.used_l) / ((cap - tank) / 1000),
                        "captured_l": t.captured_l,
                        "demand_total_l": t.demand_total_l,
                    }
                )
    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--buildings", type=Path, default=None)
    ap.add_argument("--compare", action="store_true", help="also score current vs proposed thresholds")
    args = ap.parse_args()
    buildings = ARCHETYPES
    if args.buildings and args.buildings.exists():
        surveyed = load_survey(args.buildings)
        if surveyed:
            buildings = surveyed
    rows = sweep(buildings)
    if args.compare:
        compare_settings(buildings)
        print()
    hdr = f"{'building':18} {'year':7} {'base':>6} {'cand':>6} {'b_ovf':>6} {'b_short':>7} {'c_ovf':>6} {'c_short':>7} {'incr_L':>8} {'L/1000L':>8}"
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        print(
            f"{r['building'][:18]:18} {r['year']:7} {r['baseline_l']:6.0f} {r['candidate_l']:6.0f} "
            f"{r['base_overflow_ratio']:6.2f} {r['base_shortfall_ratio']:7.2f} {r['cand_overflow_ratio']:6.2f} "
            f"{r['cand_shortfall_ratio']:7.2f} {r['incremental_l']:8.0f} {r['incremental_per_1000l_added']:8.0f}"
        )


def rule_for(r: dict, t1: float, t2: float, t3: float, use_baseline_overflow: bool) -> str:
    """Mirror recommendation.evaluate_recommendation rules (a) and (b) for one row.

    The proposed rule (b) also requires the gain to be below T2, so it never contradicts rule (a)'s yardstick.
    """
    ovf = r["base_overflow_ratio"] if use_baseline_overflow else r["cand_overflow_ratio"]
    if ovf >= t1 and r["incremental_l"] >= t2:
        return "a"
    if r["cand_shortfall_ratio"] >= t3 and ovf < t1 and r["incremental_l"] < t2:
        return "b"
    return "-"


def compare_settings(buildings: list[tuple]) -> None:
    rows = sweep(buildings)
    settings = {
        "current (T1=.25,T2=5000,T3=.30, candidate overflow)": (0.25, 5000, 0.30, False),
        "proposed (T1=.25,T2=5000,T3=.50, baseline overflow)": (0.25, 5000, 0.50, True),
    }
    print()
    print("Rule outcome per row; 'storage helps' = candidate adds >= 5,000 L/yr per 1,000 L of extra tank")
    for label, (t1, t2, t3, base) in settings.items():
        agree = 0
        for r in rows:
            helps = r["incremental_per_1000l_added"] >= 5000
            rule = rule_for(r, t1, t2, t3, base)
            if (rule == "a") == helps:
                agree += 1
        print(f"  {label}: rule (a) matches 'storage helps' in {agree}/{len(rows)} rows")


if __name__ == "__main__":
    main()
