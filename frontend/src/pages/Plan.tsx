import { useEffect, useMemo, useRef, useState, type CSSProperties, type FormEvent } from "react";
import PageHeading from "../components/PageHeading";
import JellyRadio from "../components/JellyRadio/JellyRadio";
import RainProvenance from "../components/RainProvenance";
import { api, type CompareResponse, type ComparedOption, type Recommendation } from "../api/neeruguard";
import { errorText } from "../lib/errors";
import { formatDateTime, formatLitres, formatMonth, formatNumber, formatPercent, formatRupees } from "../lib/format";
import { localReplay } from "../lib/replay";
import { monthlyRows, quoteForCapacity, sliderMax } from "../lib/series";
import type { PageProps } from "../state";
import type { Copy, Locale } from "../types";

const TANK_MIN = 0;
const TANK_STEP = 250;

function daysInYear(isoDate: string): number {
  const y = Number(isoDate.slice(0, 4));
  return (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0 ? 366 : 365;
}

export default function PlanPage({ data, actions }: PageProps) {
  const { copy, locale, building, series, quotes, plans, token, rainSource, rainBusy, rainError } = data;
  const existing = building.existing_tank_l;
  const activePlan = plans.find((p) => p.is_active) ?? null;
  const [tankL, setTankL] = useState(activePlan?.capacity_l ?? existing);
  const [typed, setTyped] = useState(String(tankL));
  const tankMax = sliderMax(existing, quotes.map((q) => q.capacity_l));

  useEffect(() => setTyped(String(tankL)), [tankL]);
  // Plans arrive after the page opens: start from the saved plan until the user moves the slider.
  const touched = useRef(false);
  useEffect(() => {
    if (activePlan && !touched.current) setTankL(activePlan.capacity_l);
  }, [activePlan?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const chooseTank = (v: number) => { touched.current = true; setTankL(v); };

  // ----- rainfall source -----
  const [years, setYears] = useState<{ min_year: number; max_year: number } | null>(null);
  const [year, setYear] = useState<number | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  useEffect(() => {
    api.rainfallYears().then((r) => { setYears(r); setYear(r.max_year); }).catch(() => undefined);
  }, []);

  // ----- client replay for the slider (same engine as the server, parity-tested) -----
  const rain = series?.days ?? [];
  const run = (capacity: number) => localReplay({
    roof_m2: building.roof_m2, factor: building.factor, demand_l_day: building.demand_l_day,
    capacity_l: capacity, rainfall: rain,
  });
  const candidate = useMemo(() => (rain.length ? run(tankL) : null), [rain, building, tankL]); // eslint-disable-line react-hooks/exhaustive-deps
  const baseline = useMemo(() => (rain.length ? run(existing) : null), [rain, building]); // eslint-disable-line react-hooks/exhaustive-deps
  const months = useMemo(() => (candidate ? monthlyRows(candidate.daily) : []), [candidate]);
  const extraUsed = candidate && baseline ? candidate.totals.used_l - baseline.totals.used_l : 0;

  // ----- server comparison: quotes + the slider size, on the same rainfall -----
  const [comparison, setComparison] = useState<CompareResponse | null>(null);
  const [compareError, setCompareError] = useState("");
  useEffect(() => {
    if (!series || series.days.length === 0) return;
    const options: { capacity_l: number; installed_inr: number | null; supplier_note: string | null }[] = [...quotes]
      .sort((a, b) => a.capacity_l - b.capacity_l)
      .map((q) => ({ capacity_l: q.capacity_l, installed_inr: q.installed_inr, supplier_note: q.supplier_note }));
    if (!quoteForCapacity(options, tankL)) options.push({ capacity_l: tankL, installed_inr: null, supplier_note: null });
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      api.compare({
        roof_m2: building.roof_m2,
        factor: building.factor,
        factor_confirmed: building.factor_confirmed,
        demand_l_day: building.demand_l_day,
        baseline_capacity_l: existing,
        rainfall: series.days,
        options,
      }, controller.signal)
        .then((res) => { setComparison(res); setCompareError(""); })
        .catch((error) => { if (!controller.signal.aborted) setCompareError(errorText(error, copy)); });
    }, 250);
    return () => { controller.abort(); window.clearTimeout(timer); };
  }, [series, quotes, building, existing, tankL, copy]);

  const selectedOption = comparison?.options.find((o) => Math.abs(o.capacity_l - tankL) < 0.5) ?? null;
  const selectedQuote = quoteForCapacity(quotes, tankL);

  // ----- save plan -----
  const [saveStatus, setSaveStatus] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);
  async function savePlan() {
    if (!series) return;
    setSaving(true);
    setSaveStatus(null);
    try {
      await api.savePlan(building.id, { capacity_l: tankL, quote_id: selectedQuote?.id ?? null, rainfall_run: series }, token);
      await actions.refreshPlans();
      setSaveStatus({ kind: "ok", text: copy.planSaved });
    } catch (error) {
      setSaveStatus({ kind: "error", text: errorText(error, copy) });
    } finally {
      setSaving(false);
    }
  }

  // ----- add quote -----
  const [quoteForm, setQuoteForm] = useState({ capacity: "", price: "", note: "" });
  const [quoteStatus, setQuoteStatus] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  async function addQuote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const capacity = Number(quoteForm.capacity);
    const price = Number(quoteForm.price);
    if (!(capacity > 0) || !(price >= 0) || quoteForm.price.trim() === "") {
      setQuoteStatus({ kind: "error", text: copy.validationRequired });
      return;
    }
    try {
      await api.createQuote(building.id, { capacity_l: capacity, installed_inr: price, supplier_note: quoteForm.note.trim() || null }, token);
      await actions.refreshQuotes();
      setQuoteForm({ capacity: "", price: "", note: "" });
      setQuoteStatus({ kind: "ok", text: copy.quoteAdded });
    } catch (error) {
      setQuoteStatus({ kind: "error", text: errorText(error, copy) });
    }
  }

  const periodText = series
    ? series.complete_year ? copy.perYearOf.replace("{year}", series.start_date.slice(0, 4)) : copy.forDaysLoaded.replace("{n}", formatNumber(series.day_count, locale))
    : "";
  const isCurrent = Math.abs(tankL - existing) < 0.5;
  const pos = (v: number) => `${((Math.min(Math.max(v, TANK_MIN), tankMax) - TANK_MIN) / (tankMax - TANK_MIN)) * 100}%`;

  const outcomes = candidate && baseline ? [
    { label: copy.impactUsed, value: candidate.totals.used_l, base: baseline.totals.used_l, tone: "used", unit: "L" },
    { label: copy.impactOverflow, value: candidate.totals.overflow_l, base: baseline.totals.overflow_l, tone: "overflow", unit: "L" },
    { label: copy.daysCovered, value: candidate.totals.fully_covered_days, base: baseline.totals.fully_covered_days, tone: "covered", unit: "d" },
    { label: copy.impactShortfall, value: candidate.totals.shortfall_l, base: baseline.totals.shortfall_l, tone: "short", unit: "L" },
  ] : [];

  return (
    <>
      <PageHeading description={copy.planIntro} title={copy.planTitle} />

      {/* Step 2: rainfall */}
      <section className="panel source-panel" aria-labelledby="rain-data-title">
        <div className="source-panel__pick">
          <h2 id="rain-data-title">{copy.rainfallData}</h2>
          <p className="muted">{building.name} · {formatLitres(building.demand_l_day, locale)} {copy.perDay}</p>
          <JellyRadio
            label={copy.source}
            name="rain-source"
            onChange={actions.setRainSource}
            options={[
              { value: "historical", label: copy.historicalYear },
              { value: "csv", label: copy.measuredCsv },
            ]}
            value={rainSource}
          />
          {rainSource === "historical" ? (
            <div className="source-actions">
              <label className="field field--inline">
                <span>{copy.year}</span>
                <select disabled={!years} onChange={(e) => setYear(Number(e.target.value))} value={year ?? ""}>
                  {years && Array.from({ length: years.max_year - years.min_year + 1 }, (_, i) => years.max_year - i).map((y) => (
                    <option key={y} value={y}>{y}</option>
                  ))}
                </select>
              </label>
              <button className="button button--primary button--small" disabled={!year || rainBusy} onClick={() => year && actions.loadYear(year)} type="button">
                {copy.loadYear}
              </button>
              <p className="field-help">{copy.historicalHint}</p>
            </div>
          ) : (
            <div className="source-actions">
              <button className="button button--primary button--small" disabled={rainBusy} onClick={() => actions.loadSample()} type="button">{copy.useSample}</button>
              <button className="button button--quiet button--small" disabled={rainBusy} onClick={() => fileInput.current?.click()} type="button">{copy.uploadCsv}</button>
              <input
                accept=".csv,text/csv"
                className="sr-only"
                onChange={(e) => { const f = e.target.files?.[0]; if (f) actions.uploadCsv(f); e.target.value = ""; }}
                ref={fileInput}
                tabIndex={-1}
                type="file"
              />
              <p className="field-help">{copy.csvHint}</p>
            </div>
          )}
        </div>
        <div className={`source-panel__coverage${series?.complete_year ? " source-panel__coverage--ok" : ""}`} role="status" aria-live="polite">
          {rainBusy ? (
            <p>{copy.loadingRain}</p>
          ) : series ? (
            <>
              <p className="source-panel__days">
                <strong>{formatNumber(series.day_count, locale)}</strong> / {formatNumber(daysInYear(series.start_date), locale)} {copy.days}
                {" · "}{series.complete_year ? copy.completeYear : copy.incompleteData}
              </p>
              <div className="coverage-track" role="img" aria-label={`${copy.rainCoverage}: ${series.day_count} / ${daysInYear(series.start_date)}`}>
                <span style={{ width: `${Math.min(1, series.day_count / daysInYear(series.start_date)) * 100}%` }} />
              </div>
              {!series.complete_year && (
                <p className="source-panel__warning"><strong>{copy.incompleteData}.</strong> {copy.incompleteDataText.replace("{n}", formatNumber(series.missing_date_count, locale))}</p>
              )}
              <RainProvenance copy={copy} locale={locale} series={series} />
            </>
          ) : (
            <p>{copy.noRainYet}</p>
          )}
          {rainError && <p className="field-error">{rainError}</p>}
        </div>
      </section>

      {/* Step 3: tank slider */}
      {candidate && baseline && (
        <section className="panel tank-studio" aria-labelledby="tank-try-title">
          <div className="tank-studio__control">
            <h2 id="tank-try-title">{copy.tankTry}</h2>
            <p className="muted">{copy.tankTryText}</p>
            <div className="tank-studio__value">
              <output htmlFor="tank-size tank-size-typed">{formatLitres(tankL, locale)}</output>
              <span className={`chip${isCurrent ? " chip--current" : " chip--modelled"}`}>{isCurrent ? copy.currentTank : copy.modelled}</span>
            </div>
            <div className="tank-slider">
              <input
                aria-label={copy.tankCapacity}
                id="tank-size"
                max={tankMax}
                min={TANK_MIN}
                onChange={(event) => chooseTank(Number(event.target.value))}
                step={TANK_STEP}
                type="range"
                value={Math.min(tankL, tankMax)}
                style={{ "--pos": pos(tankL) } as CSSProperties}
              />
              <span aria-hidden="true" className="tank-slider__marker" style={{ left: pos(existing) }} title={copy.currentTank} />
              <div aria-hidden="true" className="tank-slider__scale">
                <span>{formatLitres(TANK_MIN, locale)}</span>
                <span>{formatLitres(tankMax, locale)}</span>
              </div>
            </div>
            <label className="tank-typed">
              <span>{copy.typeCapacity}</span>
              <span className="input-with-unit input-with-unit--dark">
                <input
                  id="tank-size-typed"
                  inputMode="numeric"
                  min="0"
                  onBlur={() => setTyped(String(tankL))}
                  onChange={(event) => {
                    setTyped(event.target.value);
                    const v = Number(event.target.value);
                    if (event.target.value.trim() !== "" && Number.isFinite(v) && v >= 0) chooseTank(v);
                  }}
                  step="100"
                  type="number"
                  value={typed}
                />
                <span>L</span>
              </span>
            </label>
            {!isCurrent && (
              <button className="text-button" onClick={() => chooseTank(existing)} type="button">
                {copy.resetTank} ({formatLitres(existing, locale)})
              </button>
            )}
          </div>

          <div className="tank-studio__results">
            <div className="tank-studio__capture">
              <span>{copy.expectedCapture}, {periodText}</span>
              <strong>{formatLitres(candidate.totals.captured_l, locale)}</strong>
            </div>
            <dl className="outcomes" aria-live="polite">
              {outcomes.map((item) => {
                const diff = item.value - item.base;
                const show = !isCurrent && Math.abs(diff) >= 0.5;
                const fmt = (v: number) => (item.unit === "d" ? `${formatNumber(v, locale)} ${copy.days}` : formatLitres(v, locale));
                return (
                  <div className={`outcome outcome--${item.tone}`} key={item.label}>
                    <dt>{item.label}</dt>
                    <dd>{item.unit === "d" ? `${formatNumber(item.value, locale)} ${copy.of} ${formatNumber(candidate.day_count, locale)}` : formatLitres(item.value, locale)}</dd>
                    {show && <span className="outcome__delta">{diff > 0 ? "+" : "−"}{fmt(Math.abs(diff))} {copy.vsCurrent}</span>}
                  </div>
                );
              })}
            </dl>
            {!isCurrent && (
              <p className="extra-use"><strong>{extraUsed >= 0 ? "+" : "−"}{formatLitres(Math.abs(extraUsed), locale)}</strong> {copy.extraUseLine.replace("{period}", periodText)}</p>
            )}
            <p className="field-help">{copy.notMeasured}</p>
          </div>
        </section>
      )}

      {/* Step 4 and 5: quotes, why, save */}
      {series && (
        <div className="content-grid content-grid--plan">
          <section className="panel quotes-panel" aria-labelledby="quotes-title">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">{copy.sameRain}</p>
                <h2 id="quotes-title">{copy.compareQuotes}</h2>
                <p className="muted">{copy.compareQuotesText.replace("{tank}", formatLitres(existing, locale))}</p>
              </div>
            </div>
            {compareError && <p className="field-error">{compareError}</p>}
            {comparison ? (
              <div className="table-scroll">
                <table className="quote-table">
                  <thead>
                    <tr>
                      <th>{copy.tank}</th>
                      <th>{copy.installedPrice}</th>
                      <th>{copy.modelledUse}</th>
                      <th>{copy.extraVsCurrent}</th>
                      <th>{copy.inrPerExtraL}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparison.options.map((opt) => (
                      <QuoteRow copy={copy} key={opt.capacity_l} locale={locale} onPick={() => chooseTank(opt.capacity_l)} opt={opt} selected={Math.abs(opt.capacity_l - tankL) < 0.5} />
                    ))}
                  </tbody>
                </table>
              </div>
            ) : !compareError && <p className="empty-table">{copy.comparing}</p>}
            <p className="field-help">{copy.perExtraHelp}</p>

            <details className="add-quote">
              <summary>{copy.addQuote}</summary>
              <form className="add-quote__form" noValidate onSubmit={addQuote}>
                <label className="field"><span>{copy.tankCapacity}</span>
                  <span className="input-with-unit"><input inputMode="numeric" min="0" onChange={(e) => setQuoteForm((f) => ({ ...f, capacity: e.target.value }))} type="number" value={quoteForm.capacity} /><span>L</span></span>
                </label>
                <label className="field"><span>{copy.installedPrice}</span>
                  <span className="input-with-unit"><input inputMode="numeric" min="0" onChange={(e) => setQuoteForm((f) => ({ ...f, price: e.target.value }))} type="number" value={quoteForm.price} /><span>₹</span></span>
                </label>
                <label className="field add-quote__note"><span>{copy.supplierNote}</span>
                  <input maxLength={500} onChange={(e) => setQuoteForm((f) => ({ ...f, note: e.target.value }))} value={quoteForm.note} />
                </label>
                <div className="form-actions">
                  <button className="button button--quiet button--small" type="submit">{copy.saveQuote}</button>
                  {quoteStatus && <span aria-live="polite" className={quoteStatus.kind === "ok" ? "success-message" : "field-error"}>{quoteStatus.text}</span>}
                </div>
              </form>
            </details>
          </section>

          <aside className="plan-aside">
            <section className="panel why-panel" aria-labelledby="why-title">
              <p className="eyebrow">{formatLitres(tankL, locale)}{selectedQuote ? ` · ${formatRupees(selectedQuote.installed_inr, locale)}` : ""}</p>
              <h2 id="why-title">{copy.whyTitle}</h2>
              {selectedOption ? <WhyCard copy={copy} locale={locale} rec={selectedOption.recommendation} /> : <p className="muted">{copy.comparing}</p>}
              <div className="save-plan">
                <button className="button button--primary" disabled={saving || !series} onClick={savePlan} type="button">
                  {saving ? copy.saving : copy.savePlan.replace("{capacity}", formatLitres(tankL, locale))}
                </button>
                <p className="field-help">{selectedQuote ? copy.saveWithQuote : copy.saveNoQuote}</p>
                {saveStatus && <p aria-live="polite" className={saveStatus.kind === "ok" ? "success-message" : "field-error"}>{saveStatus.text}</p>}
              </div>
            </section>

            <section className="panel saved-plan" aria-labelledby="saved-title">
              <p className="eyebrow">{copy.savedOnServer}</p>
              <h2 id="saved-title">{copy.savedPlan}</h2>
              {activePlan ? (
                <dl className="plan-facts">
                  <div><dt>{copy.tank}</dt><dd>{formatLitres(activePlan.capacity_l, locale)}</dd></div>
                  <div><dt>{copy.quote}</dt><dd>{(() => { const q = quotes.find((x) => x.id === activePlan.quote_id); return q ? formatRupees(q.installed_inr, locale) : copy.none; })()}</dd></div>
                  <div><dt>{copy.modelledUse}</dt><dd>{formatLitres(activePlan.totals.used_l, locale)}</dd></div>
                  <div><dt>{copy.extraVsCurrent}</dt><dd>{formatLitres(activePlan.incremental_used_l, locale)}</dd></div>
                  <div><dt>{copy.rainfallData}</dt><dd>{activePlan.rainfall_run.start_date.slice(0, 4)} · {formatNumber(activePlan.rainfall_run.day_count, locale)} {copy.days}</dd></div>
                  <div><dt>{copy.advice}</dt><dd>{copy[`rule_${activePlan.recommendation.rule}`] ?? activePlan.recommendation.text}</dd></div>
                  <div><dt>{copy.savedAt}</dt><dd>{formatDateTime(activePlan.created_at, locale)}</dd></div>
                </dl>
              ) : <p className="muted">{copy.noPlanYet}</p>}
            </section>
          </aside>
        </div>
      )}

      {months.length > 0 && (
        <section className="panel table-panel">
          <div className="panel-heading"><div><p className="eyebrow">{formatLitres(tankL, locale)} · {periodText}</p><h2>{copy.planTable}</h2></div></div>
          <div className="table-scroll">
            <table>
              <thead><tr><th>{copy.month}</th><th>{copy.rain} (mm)</th><th>{copy.expectedCapture} (L)</th><th>{copy.used} (L)</th><th>{copy.impactOverflow} (L)</th></tr></thead>
              <tbody>{months.map((m) => (
                <tr key={m.month}>
                  <td>{formatMonth(m.month, locale, true)}</td>
                  <td>{formatNumber(m.rainMm, locale)}</td>
                  <td>{formatNumber(Math.round(m.capturedL), locale)}</td>
                  <td>{formatNumber(Math.round(m.usedL), locale)}</td>
                  <td>{formatNumber(Math.round(m.overflowL), locale)}</td>
                </tr>
              ))}</tbody>
              {candidate && (
                <tfoot>
                  <tr>
                    <th scope="row">{copy.total}</th>
                    <td>{formatNumber(months.reduce((s, m) => s + m.rainMm, 0), locale)}</td>
                    <td>{formatNumber(Math.round(candidate.totals.captured_l), locale)}</td>
                    <td>{formatNumber(Math.round(candidate.totals.used_l), locale)}</td>
                    <td>{formatNumber(Math.round(candidate.totals.overflow_l), locale)}</td>
                  </tr>
                </tfoot>
              )}
            </table>
          </div>
        </section>
      )}
    </>
  );
}

function QuoteRow({ opt, selected, onPick, copy, locale }: { opt: ComparedOption; selected: boolean; onPick: () => void; copy: Copy; locale: Locale }) {
  return (
    <tr className={selected ? "is-selected" : undefined}>
      <td>
        <strong>{formatLitres(opt.capacity_l, locale)}</strong>
        {opt.supplier_note && <small className="quote-note">{opt.supplier_note}</small>}
        <span className="quote-pick">
          {selected
            ? <span className="chip chip--current">{copy.chosen}</span>
            : <button className="text-button" onClick={onPick} type="button">{copy.choose}<span className="sr-only"> {formatLitres(opt.capacity_l, locale)}</span></button>}
        </span>
      </td>
      <td>{opt.installed_inr != null ? formatRupees(opt.installed_inr, locale) : <span className="muted-cell">{copy.noQuoteShort}</span>}</td>
      <td>{formatLitres(opt.totals.used_l, locale)}</td>
      <td>{opt.incremental_used_l > 0.5 ? `+${formatLitres(opt.incremental_used_l, locale)}` : formatLitres(0, locale)}</td>
      <td>{opt.inr_per_incremental_l != null ? formatRupees(opt.inr_per_incremental_l, locale, 2) : <span className="muted-cell">—</span>}</td>
    </tr>
  );
}

function WhyCard({ rec, copy, locale }: { rec: Recommendation; copy: Copy; locale: Locale }) {
  const i = rec.inputs as Record<string, number | boolean | Record<string, number>>;
  const t = (i.thresholds ?? {}) as Record<string, number>;
  const rows = [
    { label: copy.whyOverflow, value: formatPercent(Number(i.overflow_ratio ?? 0), locale), limit: `T1 ${formatPercent(t.T1 ?? 0, locale)}` },
    { label: copy.whyExtra, value: formatLitres(Number(i.incremental_used_l ?? 0), locale), limit: `T2 ${formatLitres(t.T2 ?? 0, locale)}` },
    { label: copy.whyShortfall, value: formatPercent(Number(i.shortfall_ratio ?? 0), locale), limit: `T3 ${formatPercent(t.T3 ?? 0, locale)}` },
    { label: copy.collectionFactor, value: `${formatNumber(Number(i.factor ?? 0), locale, 2)} · ${i.factor_confirmed ? copy.confirmed : copy.notConfirmed}`, limit: "" },
  ];
  return (
    <div className={`why-card why-card--${rec.rule}`}>
      <p className="why-card__advice"><span className="why-card__rule">{copy.rule} {rec.rule}</span>{copy[`rule_${rec.rule}`] ?? rec.text}</p>
      <dl className="why-card__inputs">
        {rows.map((r) => (
          <div key={r.label}><dt>{r.label}</dt><dd>{r.value}{r.limit && <small> / {r.limit}</small>}</dd></div>
        ))}
      </dl>
      <p className="field-help">{copy.whyHelp}</p>
    </div>
  );
}
