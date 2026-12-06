"""QA bug #9: recommendation rule (a) must read the existing tank's overflow, not the candidate's.

Threshold proposal: docs/qa/calibration/threshold_calibration.md (T1 0.25, T2 5,000 L, T3 0.50,
baseline overflow for (a), and rule (b) only when a bigger tank adds under T2).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import Base, dispose_engines, get_engine
from app.main import create_app
from rainfall import parse_rainfall_csv
from recommendation import CandidateOption, T3_SHORTFALL_RATIO, compare_options, evaluate_recommendation
from seed import SEED_BUILDING_ID, SEED_BUILDING_TOKEN, seed_kengeri_hostel_a
from simulation import SimulationTotals

SAMPLE_CSV = Path(__file__).resolve().parents[2] / "docs" / "sample_rainfall_2024.csv"


def _totals(**kw: float) -> SimulationTotals:
    base = dict(
        captured_l=40000.0, used_l=20000.0, overflow_l=0.0, shortfall_l=0.0,
        fully_covered_days=100, empty_days=50, end_storage_l=0.0, demand_total_l=40000.0,
    )
    base.update(kw)
    return SimulationTotals(**base)  # type: ignore[arg-type]


def test_threshold_t3_is_raised_to_half() -> None:
    assert T3_SHORTFALL_RATIO == 0.50


def test_bigger_tank_that_stops_overflow_gets_rule_a() -> None:
    baseline = _totals(overflow_l=12000.0, shortfall_l=25000.0)  # 30% overflow
    candidate = _totals(overflow_l=0.0, shortfall_l=22000.0)  # stops overflow, 55% shortfall
    rec = evaluate_recommendation(
        totals=candidate, baseline_totals=baseline, incremental_used_l=22040.0, factor=0.8
    )
    assert rec.rule == "a"
    assert rec.inputs["overflow_basis"] == "baseline"
    assert rec.inputs["overflow_ratio"] == pytest.approx(0.3)


def test_rule_b_needs_small_gain() -> None:
    baseline = _totals(overflow_l=2000.0, shortfall_l=30000.0)  # 5% overflow
    candidate = _totals(overflow_l=0.0, shortfall_l=28000.0)  # 70% shortfall
    big_gain = evaluate_recommendation(
        totals=candidate, baseline_totals=baseline, incremental_used_l=6000.0,
        factor=0.8, factor_confirmed=True,
    )
    assert big_gain.rule != "b"
    small_gain = evaluate_recommendation(
        totals=candidate, baseline_totals=baseline, incremental_used_l=800.0,
        factor=0.8, factor_confirmed=True,
    )
    assert small_gain.rule == "b"


def test_compare_options_on_hostel_a_recommends_more_storage() -> None:
    series = parse_rainfall_csv(SAMPLE_CSV.read_bytes())
    result = compare_options(
        roof_m2=100.0, factor=0.8, demand_l_day=500.0, baseline_capacity_l=1000.0,
        rainfall=series.days, options=[CandidateOption(capacity_l=2000.0)],
    )
    opt = result.options[0]
    assert opt.totals.overflow_l / opt.totals.captured_l < 0.25  # candidate barely overflows
    assert opt.incremental_used_l > 5000
    assert opt.recommendation.rule == "a"


def test_seeded_plan_shows_compare_more_storage(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_url = f"sqlite:///{(tmp_path / 'rec.sqlite3').as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("PRIVATE_PHOTOS_DIR", str(tmp_path / "photos"))
    dispose_engines()
    Base.metadata.create_all(bind=get_engine(db_url))
    seed_kengeri_hostel_a(db_url)
    try:
        with TestClient(create_app()) as client:
            res = client.get(
                f"/api/buildings/{SEED_BUILDING_ID}/plans",
                headers={"X-Building-Token": SEED_BUILDING_TOKEN},
            )
            assert res.status_code == 200, res.text
            body = res.json()
            plans = body if isinstance(body, list) else body.get("items", body)
            active = [p for p in plans if p.get("is_active", True)][0]
            assert active["incremental_used_l"] > 20000
            assert active["recommendation"]["rule"] == "a"
            assert active["recommendation"]["text"].startswith("Compare more storage")
    finally:
        dispose_engines()
