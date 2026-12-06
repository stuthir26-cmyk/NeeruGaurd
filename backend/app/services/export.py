"""CSV and PDF report export with provenance, audit trail, evidence separation, and redaction."""

from __future__ import annotations

import csv
import io
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from fpdf import FPDF

from app.models import Building, Plan, Quote, RainfallRun, Record, Task, TaskEvent
from app.schemas import MeterVolumeResponse


@dataclass(frozen=True)
class ExportPayload:
    """Bundled data rendered to CSV or PDF without ever combining evidence classes."""

    building: Building
    plan: Plan | None
    rainfall_run: RainfallRun | None
    selected_quote: Quote | None
    quotes: list[Quote]
    tasks: list[Task]
    task_events: list[TaskEvent]
    records_by_class: dict[str, list[Record]]
    meter_volume: MeterVolumeResponse
    date_from: str | None
    date_to: str | None
    include_names: bool


def _redact(name: str | None, include_names: bool) -> str:
    if not name:
        return "-"
    return name if include_names else "[REDACTED]"


def _fmt_num(val: float | int | None, suffix: str = "") -> str:
    if val is None:
        return "Not supplied"
    if isinstance(val, int):
        return f"{val:,}{suffix}"
    return f"{val:,.2f}{suffix}"


def _safe_pdf_text(text: str) -> str:
    """Keep text Latin-1 safe for built-in Helvetica PDF fonts."""
    replacements = {
        "\u20b9": "INR ",
        "\u2192": "->",
        "\u2014": "-",
        "\u2013": "-",
        "\u00b2": "2",
        "\u2265": ">=",
        "\u2264": "<=",
    }
    out = text
    for src, dst in replacements.items():
        out = out.replace(src, dst)
    return out.encode("latin-1", errors="replace").decode("latin-1")


def build_csv_export(payload: ExportPayload) -> str:
    """Generate a structured CSV report keeping modelled, reported, and measured strictly separate."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    b = payload.building

    writer.writerow(["section", "key", "value", "units", "evidence_label", "period_or_timestamp", "notes"])
    writer.writerow([
        "notice",
        "evidence_separation",
        "Modelled potential, user-reported use, and dedicated-meter readings are kept strictly separate. No combined water saved total is calculated.",
        "",
        "",
        "",
        f"Names redacted={not payload.include_names}",
    ])

    # 1. Profile & assumptions
    writer.writerow(["profile", "name", b.name, "", "building_profile", "", b.locality])
    writer.writerow(["profile", "building_type", b.building_type, "", "building_profile", "", ""])
    writer.writerow(["profile", "roof_m2", b.roof_m2, "m2", "building_profile", "", ""])
    writer.writerow([
        "profile",
        "collection_factor",
        b.factor,
        "ratio",
        "building_profile",
        "",
        "confirmed" if b.factor_confirmed else "default_unconfirmed",
    ])
    writer.writerow(["profile", "existing_tank_l", b.existing_tank_l, "L", "building_profile", "", ""])
    writer.writerow([
        "profile",
        "footprint_m2",
        b.footprint_m2 if b.footprint_m2 is not None else "",
        "m2",
        "building_profile",
        "",
        "not_supplied" if b.footprint_m2 is None else "",
    ])
    writer.writerow(["profile", "occupants", b.occupants, "people", "building_profile", "", ""])
    writer.writerow(["profile", "demand_l_day", b.demand_l_day, "L/day", "building_profile", "", ""])
    writer.writerow(["profile", "coordinates", f"{b.latitude},{b.longitude}", "deg", "building_profile", "", ""])

    # 2. Rainfall provenance & active plan totals + monthly chart table
    if payload.rainfall_run is not None:
        rr = payload.rainfall_run
        writer.writerow(["rainfall_provenance", "source", rr.source, "", "provenance", f"{rr.start_date}..{rr.end_date}", rr.model])
        writer.writerow(["rainfall_provenance", "coordinates", f"{rr.latitude},{rr.longitude}", "deg", "provenance", rr.fetched_at, f"sha256={rr.sha256}"])
        writer.writerow(["rainfall_provenance", "day_count", rr.day_count, "days", "provenance", "", f"complete_year={rr.complete_year}"])

    if payload.plan is not None:
        p = payload.plan
        totals = p.totals_json
        period = f"{payload.rainfall_run.start_date}..{payload.rainfall_run.end_date}" if payload.rainfall_run else ""
        writer.writerow(["plan", "assumption", p.assumption, "", "modelled", period, ""])
        writer.writerow(["plan", "selected_capacity_l", p.capacity_l, "L", "modelled", period, f"baseline={p.baseline_capacity_l} L"])
        writer.writerow(["plan", "captured_l", round(totals["captured_l"], 2), "L", "modelled", period, ""])
        writer.writerow(["plan", "potential_used_l", round(totals["used_l"], 2), "L", "modelled", period, ""])
        writer.writerow(["plan", "overflow_l", round(totals["overflow_l"], 2), "L", "modelled", period, ""])
        writer.writerow(["plan", "shortfall_l", round(totals["shortfall_l"], 2), "L", "modelled", period, ""])
        writer.writerow(["plan", "fully_covered_days", totals["fully_covered_days"], "days", "modelled", period, ""])
        writer.writerow(["plan", "empty_days", totals["empty_days"], "days", "modelled", period, ""])
        writer.writerow([
            "plan",
            "recommendation",
            p.recommendation_json.get("text", ""),
            "",
            "modelled",
            period,
            f"rule={p.recommendation_json.get('rule', '')}",
        ])
        for m in p.monthly_json:
            writer.writerow([
                "plan_monthly_chart",
                m["month"],
                round(m["used_l"], 2),
                "L",
                "modelled",
                m["month"],
                f"overflow_l={round(m['overflow_l'], 2)}; captured_l={round(m['captured_l'], 2)}",
            ])

    # 3. Selected quote & quotes
    if payload.selected_quote is not None:
        q = payload.selected_quote
        writer.writerow([
            "selected_quote",
            f"{q.capacity_l} L",
            q.installed_inr,
            "INR",
            "quote",
            q.observed_at or "",
            f"footprint_m2={q.footprint_m2}; note={q.supplier_note or ''}",
        ])
    for q in payload.quotes:
        writer.writerow([
            "quote",
            f"{q.capacity_l} L",
            q.installed_inr,
            "INR",
            "quote",
            q.observed_at or "",
            f"footprint_m2={q.footprint_m2}; note={q.supplier_note or ''}",
        ])

    # 4. Task audit trail (assignee/actor redacted by default)
    for t in payload.tasks:
        writer.writerow([
            "task",
            t.issue_type,
            t.issue,
            "",
            t.evidence or t.status,
            t.due_date,
            f"assignee={_redact(t.assignee, payload.include_names)}; status={t.status}; note={t.note or ''}",
        ])
    for ev in payload.task_events:
        writer.writerow([
            "task_event",
            ev.event_type,
            f"{ev.from_status or '-'} -> {ev.to_status}",
            "",
            ev.evidence or "task_audit",
            ev.created_at.isoformat(),
            f"task_id={ev.task_id}; actor={_redact(ev.actor, payload.include_names)}; note={ev.note or ''}",
        ])

    # 5. Records grouped by evidence class (strictly separate)
    for evidence_class in ("reported_use", "dedicated_meter", "utility_meter"):
        rows = payload.records_by_class.get(evidence_class, [])
        if evidence_class == "reported_use":
            reported_sum = round(sum(r.value_l for r in rows), 2)
            writer.writerow([
                "evidence_summary",
                "reported_use_total",
                reported_sum,
                "L",
                "reported_use",
                f"{payload.date_from or 'start'}..{payload.date_to or 'end'}",
                f"{len(rows)} entries",
            ])
        elif evidence_class == "dedicated_meter":
            writer.writerow([
                "evidence_summary",
                "dedicated_meter_paired_volume",
                payload.meter_volume.total_measured_l if payload.meter_volume.total_measured_l is not None else "",
                "L",
                "dedicated_meter",
                f"{payload.date_from or 'start'}..{payload.date_to or 'end'}",
                payload.meter_volume.status,
            ])
        elif evidence_class == "utility_meter":
            writer.writerow([
                "evidence_summary",
                "utility_meter_notice",
                "",
                "",
                "utility_meter",
                "",
                payload.meter_volume.utility_meter_excluded_note,
            ])

        for r in rows:
            writer.writerow([
                f"record_{evidence_class}",
                r.meter_id or evidence_class,
                r.value_l,
                r.units,
                r.evidence_class,
                r.recorded_date,
                f"period={r.period_start or ''}..{r.period_end or ''}; note={r.note or ''}",
            ])

    return buf.getvalue()


def _draw_monthly_bar_chart(pdf: FPDF, monthly: list[dict[str, Any]]) -> None:
    """Draw a vector monthly bar chart (Used vs Overflow) on the PDF."""
    if not monthly:
        return
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(0, 7, _safe_pdf_text("Monthly Water Balance Chart (Used L vs Overflow L)"), new_x="LMARGIN", new_y="NEXT")

    chart_x = pdf.l_margin + 6
    chart_y = pdf.get_y() + 2
    chart_w = 178.0
    chart_h = 36.0
    max_val = max([max(float(m["used_l"]), float(m["overflow_l"])) for m in monthly] + [1.0])

    # Frame & baseline
    pdf.set_draw_color(200, 215, 220)
    pdf.rect(chart_x, chart_y, chart_w, chart_h)

    n = len(monthly)
    slot_w = chart_w / max(n, 1)
    bar_w = max(2.0, min(5.5, (slot_w - 3.0) / 2.0))

    for idx, m in enumerate(monthly):
        x0 = chart_x + idx * slot_w + 1.5
        used_h = (float(m["used_l"]) / max_val) * (chart_h - 8.0)
        ov_h = (float(m["overflow_l"]) / max_val) * (chart_h - 8.0)

        # Used bar (teal #087E86)
        pdf.set_fill_color(8, 126, 134)
        if used_h > 0:
            pdf.rect(x0, chart_y + chart_h - 6.0 - used_h, bar_w, used_h, style="F")

        # Overflow bar (orange #F3AD68)
        pdf.set_fill_color(243, 173, 104)
        if ov_h > 0:
            pdf.rect(x0 + bar_w + 0.8, chart_y + chart_h - 6.0 - ov_h, bar_w, ov_h, style="F")

        pdf.set_xy(chart_x + idx * slot_w, chart_y + chart_h - 5.2)
        pdf.set_font("Helvetica", "", 6)
        pdf.set_text_color(20, 48, 71)
        label = str(m["month"])[-2:]
        pdf.cell(slot_w, 4, label, align="C")

    pdf.set_y(chart_y + chart_h + 3)
    pdf.set_font("Helvetica", "", 8)
    pdf.set_fill_color(8, 126, 134)
    pdf.rect(chart_x, pdf.get_y() + 1, 3, 3, style="F")
    pdf.set_xy(chart_x + 4, pdf.get_y())
    pdf.cell(28, 5, "Modelled Used (L)")
    pdf.set_fill_color(243, 173, 104)
    pdf.rect(chart_x + 36, pdf.get_y() + 1, 3, 3, style="F")
    pdf.set_xy(chart_x + 40, pdf.get_y())
    pdf.cell(40, 5, "Modelled Overflow (L)", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)


def build_pdf_export(payload: ExportPayload) -> bytes:
    """Generate a multi-section PDF report with separate evidence classes and redaction."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    b = payload.building
    pdf.set_text_color(20, 48, 71)
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 9, _safe_pdf_text(f"NeeruGuard Report - {b.name}"), new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(70, 90, 105)
    filter_note = f"Period filter: {payload.date_from or 'all'} to {payload.date_to or 'all'} | Names: {'included' if payload.include_names else 'redacted'}"
    pdf.cell(0, 5, _safe_pdf_text(filter_note), new_x="LMARGIN", new_y="NEXT")
    pdf.cell(
        0,
        5,
        _safe_pdf_text("Notice: Modelled, user-reported, and dedicated-meter figures are never summed into a combined 'saved' total."),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(3)

    def section_title(title: str) -> None:
        pdf.set_text_color(16, 51, 74)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 7, _safe_pdf_text(title), new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(20, 48, 71)
        pdf.set_font("Helvetica", "", 9)

    # 1. Profile & Assumptions
    section_title("1. Building Profile & Assumptions")
    profile_lines = [
        f"Type: {b.building_type} | Locality: {b.locality} | Coordinates: {b.latitude:.4f}, {b.longitude:.4f}",
        f"Roof area: {b.roof_m2:.1f} m2 | Collection factor: {b.factor:.2f} ({'confirmed' if b.factor_confirmed else 'default, confirm on site'})",
        f"Existing tank: {_fmt_num(b.existing_tank_l, ' L')} | Available footprint: {_fmt_num(b.footprint_m2, ' m2')}",
        f"Occupants: {b.occupants} | Non-drinking demand: {_fmt_num(b.demand_l_day, ' L/day')} | Budget: {_fmt_num(b.budget_inr, ' INR')}",
    ]
    for line in profile_lines:
        pdf.cell(0, 5, _safe_pdf_text(line), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # 2. Rainfall Provenance & Saved Plan
    section_title("2. Rainfall Provenance & Active Plan (Evidence: Modelled)")
    if payload.rainfall_run is not None:
        rr = payload.rainfall_run
        pdf.cell(
            0,
            5,
            _safe_pdf_text(
                f"Rainfall: {rr.source} ({rr.model}) | {rr.start_date} to {rr.end_date} ({rr.day_count} days, complete_year={rr.complete_year})"
            ),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.cell(0, 5, _safe_pdf_text(f"Fetched: {rr.fetched_at} | SHA-256: {rr.sha256[:24]}..."), new_x="LMARGIN", new_y="NEXT")
    else:
        pdf.cell(0, 5, "No saved rainfall run yet.", new_x="LMARGIN", new_y="NEXT")

    if payload.plan is not None:
        p = payload.plan
        t = p.totals_json
        pdf.cell(0, 5, _safe_pdf_text(f"Assumption: {p.assumption}"), new_x="LMARGIN", new_y="NEXT")
        pdf.cell(
            0,
            5,
            _safe_pdf_text(
                f"Plan Capacity: {_fmt_num(p.capacity_l, ' L')} (baseline {_fmt_num(p.baseline_capacity_l, ' L')}) | "
                f"Potential Used: {_fmt_num(t['used_l'], ' L')} | Overflow: {_fmt_num(t['overflow_l'], ' L')}"
            ),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.cell(
            0,
            5,
            _safe_pdf_text(
                f"Captured: {_fmt_num(t['captured_l'], ' L')} | Shortfall: {_fmt_num(t['shortfall_l'], ' L')} | "
                f"Fully covered days: {t['fully_covered_days']} | Empty days: {t['empty_days']}"
            ),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.multi_cell(
            0,
            5,
            _safe_pdf_text(
                f"Recommendation (rule {p.recommendation_json.get('rule', '-') }): {p.recommendation_json.get('text', '')}"
            ),
        )
        pdf.ln(2)
        _draw_monthly_bar_chart(pdf, p.monthly_json)
    else:
        pdf.cell(0, 5, "No saved plan yet.", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    # 3. Selected Quote & Quotations
    section_title("3. Tank Quotations")
    if payload.selected_quote is not None:
        q = payload.selected_quote
        pdf.cell(
            0,
            5,
            _safe_pdf_text(
                f"Selected quote: {_fmt_num(q.capacity_l, ' L')} - INR {_fmt_num(q.installed_inr)} "
                f"(footprint: {_fmt_num(q.footprint_m2, ' m2')}, observed: {q.observed_at or 'n/a'})"
            ),
            new_x="LMARGIN",
            new_y="NEXT",
        )
    if payload.quotes:
        for q in payload.quotes:
            pdf.cell(
                0,
                5,
                _safe_pdf_text(
                    f"- {_fmt_num(q.capacity_l, ' L')}: INR {_fmt_num(q.installed_inr)} | "
                    f"footprint {_fmt_num(q.footprint_m2, ' m2')} | {q.supplier_note or ''}"
                ),
                new_x="LMARGIN",
                new_y="NEXT",
            )
    else:
        pdf.cell(0, 5, "No quotes recorded.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # 4. Task Audit Trail
    section_title("4. Maintenance Task Audit Trail")
    if payload.tasks:
        events_by_task: dict[str, list[TaskEvent]] = defaultdict(list)
        for ev in payload.task_events:
            events_by_task[ev.task_id].append(ev)
        for task in payload.tasks:
            assignee = _redact(task.assignee, payload.include_names)
            pdf.multi_cell(
                0,
                5,
                _safe_pdf_text(
                    f"- [{task.status}] ({task.issue_type}) {task.issue} | Assignee: {assignee} | "
                    f"Due: {task.due_date} | Evidence: {task.evidence or 'pending'}"
                ),
            )
            for ev in events_by_task.get(task.id, []):
                actor = _redact(ev.actor, payload.include_names)
                pdf.cell(
                    0,
                    4.5,
                    _safe_pdf_text(
                        f"    * {ev.created_at.strftime('%Y-%m-%d %H:%M')} | {ev.event_type}: "
                        f"{ev.from_status or '-'} -> {ev.to_status} | actor: {actor} | {ev.note or ''}"
                    ),
                    new_x="LMARGIN",
                    new_y="NEXT",
                )
    else:
        pdf.cell(0, 5, "No maintenance tasks in range.", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # 5. Water-Use & Meter Records by Evidence Class
    section_title("5. Water-Use Records (Separated by Evidence Class)")
    reported = payload.records_by_class.get("reported_use", [])
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(
        0,
        5,
        _safe_pdf_text(f"[Evidence: reported_use] Total: {_fmt_num(sum(r.value_l for r in reported), ' L')} ({len(reported)} entries)"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_font("Helvetica", "", 9)
    for r in reported:
        pdf.cell(0, 4.5, _safe_pdf_text(f"  - {r.recorded_date}: {_fmt_num(r.value_l, ' ' + r.units)} | {r.note or ''}"), new_x="LMARGIN", new_y="NEXT")

    dedicated = payload.records_by_class.get("dedicated_meter", [])
    pdf.set_font("Helvetica", "B", 9.5)
    mv_label = (
        _fmt_num(payload.meter_volume.total_measured_l, " L")
        if payload.meter_volume.total_measured_l is not None
        else "No paired readings"
    )
    pdf.cell(
        0,
        5,
        _safe_pdf_text(f"[Evidence: dedicated_meter] Paired Measured Volume: {mv_label} ({len(dedicated)} readings)"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_font("Helvetica", "", 9)
    for r in dedicated:
        pdf.cell(
            0,
            4.5,
            _safe_pdf_text(f"  - {r.recorded_date} (meter {r.meter_id or '-'}): {_fmt_num(r.value_l, ' ' + r.units)} | {r.note or ''}"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
    for m in payload.meter_volume.meters:
        for iv in m.intervals:
            pdf.cell(
                0,
                4.5,
                _safe_pdf_text(
                    f"    * Interval {iv.meter_id} {iv.from_date}..{iv.to_date}: {iv.difference_l:+.1f} L "
                    f"[{iv.flag or 'ok'}]"
                ),
                new_x="LMARGIN",
                new_y="NEXT",
            )

    utility = payload.records_by_class.get("utility_meter", [])
    pdf.set_font("Helvetica", "B", 9.5)
    pdf.cell(
        0,
        5,
        _safe_pdf_text(f"[Evidence: utility_meter] {len(utility)} readings (excluded from rainwater substitution)"),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_font("Helvetica", "", 9)
    for r in utility:
        pdf.cell(
            0,
            4.5,
            _safe_pdf_text(f"  - {r.recorded_date} (meter {r.meter_id or '-'}): {_fmt_num(r.value_l, ' ' + r.units)} | {r.note or ''}"),
            new_x="LMARGIN",
            new_y="NEXT",
        )

    return bytes(pdf.output())
