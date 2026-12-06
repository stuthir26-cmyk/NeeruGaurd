import type { CSSProperties } from "react";
import WaterChart from "../components/WaterChart";
import { sourceLabel } from "../components/RainProvenance";
import { formatDate, formatLitres, formatMonth, formatNumber, formatWeekday } from "../lib/format";
import { monthlyRows } from "../lib/series";
import type { PageProps } from "../state";

export default function Overview({ data, actions }: PageProps) {
  const { copy, locale, building, replay, series, quotes, plans, tasks, meter } = data;
  const totals = replay?.totals;
  const capacity = building.existing_tank_l;
  const fill = totals ? Math.min(1, Math.max(0, totals.end_storage_l / Math.max(1, capacity))) : 0;
  const lastWeek = replay ? replay.daily.slice(-7) : [];
  const months = replay ? monthlyRows(replay.daily) : [];
  const period = series ? `${formatDate(series.start_date, locale)} – ${formatDate(series.end_date, locale)}` : "";
  const activePlan = plans.find((p) => p.is_active) ?? null;
  const openTasks = tasks.filter((t) => t.status !== "done");
  const nextTask = [...openTasks].sort((a, b) => a.due_date.localeCompare(b.due_date))[0];

  const ledger = totals ? [
    { label: copy.totalCaptured, value: formatLitres(totals.captured_l, locale), tone: "capture" },
    { label: copy.waterUsed, value: formatLitres(totals.used_l, locale), tone: "used" },
    { label: copy.overflow, value: formatLitres(totals.overflow_l, locale), tone: "overflow" },
  ] : [];

  return (
    <>
      <section className="hero" aria-labelledby="overview-title">
        <div className="hero__copy">
          <p className="hero__kicker">{building.name} · {building.locality}</p>
          <h1 id="overview-title">{copy.welcome}</h1>
          <p className="hero__lede">
            {copy.heroLede
              .replace("{tank}", formatLitres(capacity, locale))
              .replace("{demand}", formatLitres(building.demand_l_day, locale))}
          </p>

          {lastWeek.length > 0 && (
            <div className="day-strip">
              <p className="day-strip__title">
                {copy.dayByDay}
                <strong>{formatNumber(lastWeek.filter((d) => d.fully_covered).length, locale)} {copy.of} {formatNumber(lastWeek.length, locale)}</strong>
                <span className="day-strip__period">{copy.lastWeekOfRecord}</span>
              </p>
              <ol className="day-strip__days">
                {lastWeek.map((day) => (
                  <li className={day.fully_covered ? "is-covered" : "is-short"} key={day.date}>
                    <svg aria-hidden="true" viewBox="0 0 20 24"><path d="M10 2c3 4 6.5 7.6 6.5 12a6.5 6.5 0 0 1-13 0C3.5 9.6 7 6 10 2z" /></svg>
                    <span>{formatWeekday(day.date, locale)}</span>
                    <span className="sr-only">{formatDate(day.date, locale)}: {day.fully_covered ? copy.covered : copy.shortDay}</span>
                  </li>
                ))}
              </ol>
            </div>
          )}
        </div>

        <figure className="tank" aria-label={`${copy.tankEnd}: ${formatLitres(totals?.end_storage_l ?? 0, locale)} / ${formatLitres(capacity, locale)}`}>
          <div className="tank__body" style={{ "--fill": fill } as CSSProperties}>
            <div className="tank__water"><span className="tank__surface" /></div>
            <div className="tank__marks" aria-hidden="true"><i /><i /><i /></div>
          </div>
          <figcaption>
            <span>{copy.tankEnd}</span>
            <strong>{formatLitres(totals?.end_storage_l ?? 0, locale)}</strong>
            <span>{copy.of} {formatLitres(capacity, locale)} · {formatNumber(Math.round(fill * 100), locale)}%</span>
            <span className="chip chip--modelled">{copy.modelled}</span>
          </figcaption>
        </figure>
      </section>

      {totals ? (
        <section aria-label={copy.yearLedger} className="ledger">
          {ledger.map((item) => (
            <div className={`ledger__item ledger__item--${item.tone}`} key={item.label}>
              <p className="ledger__label">{item.label}</p>
              <p className="ledger__value">{item.value}</p>
              <p className="ledger__meta">{period} <span className="chip chip--modelled">{copy.modelled}</span></p>
            </div>
          ))}
        </section>
      ) : (
        <p className="empty-table" role="status">{data.rainBusy ? copy.loadingRain : data.rainError || copy.noRainYet}</p>
      )}

      <div className="content-grid content-grid--overview">
        <section className="panel water-story">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">{period}</p>
              <h2>{copy.waterStory}</h2>
              <p className="muted">{copy.waterStoryText}</p>
            </div>
          </div>
          <WaterChart
            bars={months.map((m) => ({ key: m.month, label: formatMonth(m.month, locale), capturedL: m.capturedL, usedL: m.usedL }))}
            capturedLabel={copy.capture}
            label={`${copy.waterStory}: ${copy.capture}, ${copy.used}`}
            locale={locale}
            usedLabel={copy.used}
          />
        </section>

        <section className="panel data-panel">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">{copy.sourceLabel}</p>
              <h2>{copy.dataHealth}</h2>
            </div>
            <span className={`status-dot ${series?.complete_year ? "status-dot--ok" : "status-dot--warning"}`} aria-hidden="true" />
          </div>
          <div className="data-status">
            <span className="status-icon status-icon--rain" aria-hidden="true">☂</span>
            <div>
              <strong>{series ? sourceLabel(series, copy) : copy.rainfallSource}</strong>
              <span>
                {series
                  ? `${formatNumber(series.day_count, locale)} ${copy.days} · ${series.complete_year ? copy.completeYear : copy.incompleteData}`
                  : copy.noRainYet}
              </span>
            </div>
          </div>
          <div className="data-status">
            <span className={`status-icon ${quotes.length ? "status-icon--rain" : "status-icon--quote"}`} aria-hidden="true">“</span>
            <div>
              <strong>{quotes.length ? `${formatNumber(quotes.length, locale)} ${copy.quotesOnFile}` : copy.noQuote}</strong>
              <span>{activePlan ? `${copy.savedPlan}: ${formatLitres(activePlan.capacity_l, locale)}` : copy.noPlanYet}</span>
            </div>
          </div>
          <div className="data-status">
            <span className={`status-icon ${meter?.total_measured_l != null ? "status-icon--rain" : "status-icon--meter"}`} aria-hidden="true">◉</span>
            <div>
              <strong>{meter?.total_measured_l != null ? `${copy.meterMeasured}: ${formatLitres(meter.total_measured_l, locale)}` : copy.noMeter}</strong>
              <span>{meter?.total_measured_l != null ? copy.evidenceDedicated : copy.noMeterHint}</span>
            </div>
          </div>
        </section>
      </div>

      <section className="panel next-steps">
        <div className="next-steps__intro">
          <div><p className="eyebrow">{copy.thisSeason}</p><h2>{copy.nextSteps}</h2><p className="muted">{copy.nextStepsText}</p></div>
        </div>
        <article className="next-step-card">
          <div>
            <h3>{activePlan ? copy.reviewPlan : copy.makePlan}</h3>
            <p>{activePlan
              ? copy.reviewPlanText.replace("{capacity}", formatLitres(activePlan.capacity_l, locale))
              : copy.makePlanText}</p>
          </div>
          <button className="text-button" onClick={() => actions.navigate("plan")} type="button">{copy.openPlan}</button>
        </article>
        <article className={`next-step-card${openTasks.length ? " next-step-card--task" : ""}`}>
          <div>
            <h3>{openTasks.length ? `${formatNumber(openTasks.length, locale)} ${copy.openTaskCount}` : copy.noOpenTasks}</h3>
            <p>{nextTask ? `${nextTask.issue} · ${copy.dueDate} ${formatDate(nextTask.due_date, locale)}` : copy.noOpenTasksText}</p>
          </div>
          <button className="text-button" onClick={() => actions.navigate("maintenance")} type="button">{copy.openTasks}</button>
        </article>
      </section>
    </>
  );
}
