import { useMemo, useState, type FormEvent } from "react";
import PageHeading from "../components/PageHeading";
import JellyRadio from "../components/JellyRadio/JellyRadio";
import WaterChart from "../components/WaterChart";
import { api, type EvidenceClass } from "../api/neeruguard";
import { errorText } from "../lib/errors";
import { formatDate, formatLitres, formatMonth, formatNumber } from "../lib/format";
import { isMonsoon, monthlyRows, sumRows, todayIso } from "../lib/series";
import type { PageProps } from "../state";
import type { ImpactFilter } from "../types";

export default function ImpactPage({ data, actions }: PageProps) {
  const { copy, locale, building, replay, series, records, meter, recordsError, token } = data;
  const [filter, setFilter] = useState<ImpactFilter>("record");

  const daily = useMemo(
    () => (replay ? (filter === "monsoon" ? replay.daily.filter((d) => isMonsoon(d.date)) : replay.daily) : []),
    [replay, filter],
  );
  const totals = sumRows(daily);
  const months = monthlyRows(daily);
  const periodLabel = filter === "monsoon" ? copy.monsoon : copy.wholeRecord;
  const yearLabel = series ? series.start_date.slice(0, 4) : "";

  const reported = records.filter((r) => r.evidence_class === "reported_use");
  const reportedTotal = reported.reduce((s, r) => s + r.value_l, 0);
  const utilityCount = records.filter((r) => r.evidence_class === "utility_meter").length;

  const metrics = [
    { label: copy.impactCaptured, value: totals.captured_l },
    { label: copy.impactUsed, value: totals.used_l },
    { label: copy.impactOverflow, value: totals.overflow_l },
    { label: copy.impactShortfall, value: totals.shortfall_l },
  ];

  // ----- records form -----
  const [evidenceClass, setEvidenceClass] = useState<EvidenceClass>("reported_use");
  const [value, setValue] = useState("");
  const [meterId, setMeterId] = useState("RM-01");
  const [recordedDate, setRecordedDate] = useState(todayIso());
  const [recNote, setRecNote] = useState("");
  const [recStatus, setRecStatus] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  async function addRecord(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const v = Number(value);
    if (value.trim() === "" || !(v >= 0)) { setRecStatus({ kind: "error", text: copy.validationNonNegative }); return; }
    if (evidenceClass !== "reported_use" && !meterId.trim()) { setRecStatus({ kind: "error", text: copy.meterIdRequired }); return; }
    if (!recordedDate) { setRecStatus({ kind: "error", text: copy.validationDate }); return; }
    setSaving(true);
    try {
      await api.createRecord(building.id, {
        evidence_class: evidenceClass,
        value_l: v,
        meter_id: evidenceClass === "reported_use" ? null : meterId.trim(),
        recorded_date: recordedDate,
        note: recNote.trim() || null,
      }, token);
      setValue("");
      setRecNote("");
      setRecStatus({ kind: "ok", text: copy.recordAdded });
      await actions.refreshRecords();
    } catch (error) {
      setRecStatus({ kind: "error", text: errorText(error, copy) });
    } finally {
      setSaving(false);
    }
  }

  // ----- export -----
  const [exportStatus, setExportStatus] = useState("");
  async function download(format: "csv" | "pdf") {
    setExportStatus("");
    try {
      const { blob, filename } = await api.exportReport(building.id, format, token);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename ?? `neeruguard-${building.id}.${format}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      setExportStatus(copy.exportDone.replace("{format}", format.toUpperCase()));
    } catch (error) {
      setExportStatus(errorText(error, copy));
    }
  }

  return (
    <>
      <PageHeading
        description={copy.impactIntro}
        title={copy.impactTitle}
        action={
          <JellyRadio
            className="heading-filter"
            hideLabel
            label={copy.impactTitle}
            name="impact-filter"
            onChange={setFilter}
            options={[
              { value: "record", label: copy.wholeRecord },
              { value: "monsoon", label: copy.monsoon },
            ]}
            value={filter}
          />
        }
      />

      <section aria-label={copy.modelledFigures} className="metric-grid metric-grid--impact">
        {metrics.map((metric) => (
          <article className="metric-card metric-card--compact" key={metric.label}>
            <p className="metric-label">{metric.label}</p>
            <p className="metric-value">{formatLitres(metric.value, locale)}</p>
            <span className="metric-period">{periodLabel} {yearLabel} <span className="chip chip--modelled">{copy.modelled}</span></span>
          </article>
        ))}
      </section>
      <p className="measure-note"><span aria-hidden="true">i</span>{copy.separateMeasures}</p>

      <section aria-label={copy.recordedFigures} className="evidence-grid">
        <article className="evidence-card">
          <p className="metric-label">{copy.reportedUse}</p>
          <p className="metric-value">{reported.length ? formatLitres(reportedTotal, locale) : "—"}</p>
          <span className="metric-period">
            {reported.length ? `${formatNumber(reported.length, locale)} ${copy.entries}` : copy.noEntries}
            <span className="chip chip--reported">{copy.evidenceReported}</span>
          </span>
        </article>
        <article className="evidence-card">
          <p className="metric-label">{copy.meterVolume}</p>
          <p className="metric-value">{meter?.total_measured_l != null ? formatLitres(meter.total_measured_l, locale) : "—"}</p>
          <span className="metric-period">
            {meter?.meters.length
              ? meter.meters.map((m) => `${m.meter_id}: ${formatNumber(m.reading_count, locale)} ${copy.readings}`).join(" · ")
              : copy.noMeterReadingsShort}
            <span className="chip chip--measured">{copy.evidenceDedicated}</span>
          </span>
          {meter?.meters.some((m) => m.reset_or_error_count > 0) && <p className="field-error">{copy.meterReset}</p>}
        </article>
        <article className="evidence-card evidence-card--note">
          <p className="metric-label">{copy.utilityMeter}</p>
          <p className="evidence-card__text">
            {utilityCount ? `${formatNumber(utilityCount, locale)} ${copy.entries}. ` : ""}{copy.utilityExcluded}
          </p>
        </article>
      </section>
      {recordsError && <p className="field-error" role="alert">{recordsError}</p>}

      <div className="content-grid content-grid--impact">
        <section className="panel water-story">
          <div className="panel-heading">
            <div><p className="eyebrow">{periodLabel} {yearLabel} · {copy.modelled}</p><h2>{copy.impactChart}</h2></div>
          </div>
          <WaterChart
            bars={months.map((m) => ({ key: m.month, label: formatMonth(m.month, locale), capturedL: m.capturedL, usedL: m.usedL }))}
            capturedLabel={copy.capture}
            label={`${copy.impactChart}: ${copy.capture}, ${copy.used}`}
            locale={locale}
            usedLabel={copy.used}
          />
        </section>

        <section className="panel record-panel" aria-labelledby="record-title">
          <h2 id="record-title">{copy.addRecord}</h2>
          <form className="record-form" noValidate onSubmit={addRecord}>
            <JellyRadio
              label={copy.evidenceCategory}
              name="evidence-class"
              onChange={setEvidenceClass}
              options={[
                { value: "reported_use", label: copy.evidenceReportedShort },
                { value: "dedicated_meter", label: copy.evidenceDedicatedShort },
                { value: "utility_meter", label: copy.utilityMeter },
              ]}
              value={evidenceClass}
            />
            <label className="field">
              <span>{evidenceClass === "reported_use" ? copy.litresUsed : copy.meterValue}</span>
              <span className="input-with-unit"><input inputMode="numeric" min="0" onChange={(e) => setValue(e.target.value)} step="1" type="number" value={value} /><span>L</span></span>
            </label>
            {evidenceClass !== "reported_use" && (
              <label className="field">
                <span>{copy.meterId}</span>
                <input maxLength={80} onChange={(e) => setMeterId(e.target.value)} value={meterId} />
              </label>
            )}
            <label className="field">
              <span>{copy.recordedDate}</span>
              <input onChange={(e) => setRecordedDate(e.target.value)} type="date" value={recordedDate} />
            </label>
            <label className="field">
              <span>{copy.taskNote} <small className="optional">({copy.optional})</small></span>
              <input maxLength={500} onChange={(e) => setRecNote(e.target.value)} value={recNote} />
            </label>
            <button className="button button--primary button--small" disabled={saving} type="submit">{saving ? copy.saving : copy.saveRecord}</button>
            {recStatus && <span aria-live="polite" className={recStatus.kind === "ok" ? "success-message" : "field-error"}>{recStatus.text}</span>}
          </form>

          {records.length > 0 && (
            <ul className="record-list">
              {[...records].sort((a, b) => b.recorded_date.localeCompare(a.recorded_date)).slice(0, 8).map((r) => (
                <li key={r.id}>
                  <span className={`chip ${r.evidence_class === "reported_use" ? "chip--reported" : r.evidence_class === "dedicated_meter" ? "chip--measured" : "chip--utility"}`}>
                    {r.evidence_class === "reported_use" ? copy.evidenceReportedShort : r.evidence_class === "dedicated_meter" ? copy.evidenceDedicatedShort : copy.utilityMeter}
                  </span>
                  <strong>{formatLitres(r.value_l, locale)}</strong>
                  <span>{r.meter_id ? `${r.meter_id} · ` : ""}{formatDate(r.recorded_date, locale)}</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="panel export-panel" aria-labelledby="export-title">
        <div>
          <h2 id="export-title">{copy.exportTitle}</h2>
          <p className="muted">{copy.exportText}</p>
        </div>
        <div className="inline-actions">
          <button className="button button--primary button--small" onClick={() => download("csv")} type="button">{copy.exportCsv}</button>
          <button className="button button--quiet button--small" onClick={() => download("pdf")} type="button">{copy.exportPdf}</button>
          {exportStatus && <span aria-live="polite" className="success-message">{exportStatus}</span>}
        </div>
      </section>
    </>
  );
}
