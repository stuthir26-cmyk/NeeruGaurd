"""Paired dedicated-meter volume calculation (PRD F6)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

from app.models import Record
from app.schemas import MeterReadingInterval, MeterSummary, MeterVolumeResponse

UTILITY_METER_NOTE = (
    "Whole-building utility_meter rows are excluded. "
    "A utility meter cannot by itself measure rainwater substitution."
)


def compute_meter_volumes(building_id: str, records: Sequence[Record]) -> MeterVolumeResponse:
    """Compute paired consecutive volumes per dedicated_meter meter_id.

    Never computes rainwater use from utility_meter or reported_use rows.
    Flags any negative consecutive difference as 'meter reset or error'.
    """
    grouped: dict[str, list[Record]] = defaultdict(list)
    for rec in records:
        if rec.evidence_class != "dedicated_meter":
            continue
        if not rec.meter_id or not rec.meter_id.strip():
            continue
        grouped[rec.meter_id.strip()].append(rec)

    meters: list[MeterSummary] = []
    grand_total = 0.0
    any_paired = False

    for meter_id in sorted(grouped):
        ordered = sorted(grouped[meter_id], key=lambda r: (r.recorded_date, r.created_at))
        intervals: list[MeterReadingInterval] = []
        meter_total = 0.0
        valid_pairs = 0
        reset_count = 0

        for prev, curr in zip(ordered, ordered[1:]):
            diff = round(curr.value_l - prev.value_l, 4)
            if diff < 0:
                reset_count += 1
                intervals.append(
                    MeterReadingInterval(
                        meter_id=meter_id,
                        from_date=prev.recorded_date,
                        to_date=curr.recorded_date,
                        from_value_l=prev.value_l,
                        to_value_l=curr.value_l,
                        difference_l=diff,
                        usable_volume_l=None,
                        status="meter_reset_or_error",
                        flag="meter reset or error",
                    )
                )
            else:
                valid_pairs += 1
                meter_total += diff
                intervals.append(
                    MeterReadingInterval(
                        meter_id=meter_id,
                        from_date=prev.recorded_date,
                        to_date=curr.recorded_date,
                        from_value_l=prev.value_l,
                        to_value_l=curr.value_l,
                        difference_l=diff,
                        usable_volume_l=diff,
                        status="ok",
                        flag=None,
                    )
                )

        if len(ordered) >= 2:
            any_paired = True
        meter_total = round(meter_total, 4)
        grand_total += meter_total
        meters.append(
            MeterSummary(
                meter_id=meter_id,
                reading_count=len(ordered),
                valid_pair_count=valid_pairs,
                reset_or_error_count=reset_count,
                total_measured_l=meter_total,
                intervals=intervals,
            )
        )

    return MeterVolumeResponse(
        building_id=building_id,
        status="paired_readings_available" if any_paired else "no_paired_readings",
        total_measured_l=round(grand_total, 4) if any_paired else None,
        meters=meters,
        utility_meter_excluded_note=UTILITY_METER_NOTE,
    )
