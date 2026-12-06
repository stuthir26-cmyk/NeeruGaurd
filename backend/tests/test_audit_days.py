"""Member 4 hand-audited simulation days (docs/qa/audit_days.json) against simulation.calculate."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from simulation import RainDay, calculate

AUDIT_PATH = Path(__file__).resolve().parents[2] / "docs" / "qa" / "audit_days.json"
AUDIT = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))


def _run(inp: dict):
    return calculate(
        roof_m2=inp["roof_m2"],
        factor=inp["factor"],
        demand_l_day=inp["demand_l_day"],
        capacity_l=inp["capacity_l"],
        opening_l=inp.get("opening_l", 0.0),
        rainfall=[RainDay(date=d["date"], rainfall_mm=d["rainfall_mm"]) for d in inp["rainfall"]],
    )


def test_five_audit_kinds_present() -> None:
    kinds = {case["kind"] for case in AUDIT["cases"]}
    assert kinds == {"wet", "dry", "partial", "opening_full", "leap_day"}


@pytest.mark.parametrize("case", AUDIT["cases"], ids=[c["name"] for c in AUDIT["cases"]])
def test_audited_day_matches_engine(case: dict) -> None:
    replay = _run(case["input"])
    assert len(replay.daily) == 1
    row = replay.daily[0]
    for key, expected in case["expected_day"].items():
        actual = getattr(row, key)
        if isinstance(expected, bool):
            assert actual is expected, f"{case['name']}.{key}"
        else:
            assert actual == pytest.approx(expected, abs=1e-9), f"{case['name']}.{key}"
    assert row.opening_l + row.capture_l == pytest.approx(row.used_l + row.overflow_l + row.end_storage_l)


def test_chained_audit_run_totals() -> None:
    chain = AUDIT["chained_run"]
    replay = _run(chain["input"])
    for key, expected in chain["expected_totals"].items():
        assert getattr(replay.totals, key) == pytest.approx(expected, abs=1e-9), key
