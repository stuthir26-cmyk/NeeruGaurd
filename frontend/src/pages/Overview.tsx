import type { CSSProperties } from "react";
import type { Building, Copy, DailyWaterRecord, Locale, PageId } from "../types";
import type { SimulationTotals } from "../lib/replay";
import WaterChart from "../components/WaterChart";
import { formatLitres, formatNumber } from "../lib/format";

interface OverviewProps {
  copy: Copy;
  locale: Locale;
  building: Building;
  openTasks: number;
  rainfall: DailyWaterRecord[];
  totals: SimulationTotals;
  onNavigate: (page: PageId) => void;
}

export default function Overview({
  copy,
  locale,
  building,
  openTasks,
  rainfall,
  totals,
  onNavigate,
}: OverviewProps) {
  const fill = Math.min(1, Math.max(0, totals.end_storage_l / Math.max(1, building.capacityL)));
  const weekday = new Intl.DateTimeFormat(locale === "kn" ? "kn-IN" : "en-IN", { weekday: "short" });
  const ledger = [
    { label: copy.totalCaptured, value: formatLitres(totals.captured_l, locale), tone: "capture" },
    { label: copy.waterUsed, value: formatLitres(totals.used_l, locale), tone: "used" },
    { label: copy.overflow, value: formatLitres(totals.overflow_l, locale), tone: "overflow" },
  ];

  return (
    <>
      <section className="hero" aria-labelledby="overview-title">
        <div className="hero__copy">
          <p className="hero__kicker">{copy.overviewEyebrow}</p>
          <h1 id="overview-title">{copy.welcome}</h1>
          <p className="hero__lede">{copy.welcomeText}</p>

          <div className="day-strip">
            <p className="day-strip__title">
              {copy.dayByDay}
              <strong>{formatNumber(totals.fully_covered_days, locale)} {copy.of} {formatNumber(rainfall.length, locale)}</strong>
            </p>
            <ol className="day-strip__days">
              {rainfall.map((day) => {
                const short = day.shortfallL > 0;
                return (
                  <li className={short ? "is-short" : "is-covered"} key={day.day}>
                    <svg aria-hidden="true" viewBox="0 0 20 24"><path d="M10 2c3 4 6.5 7.6 6.5 12a6.5 6.5 0 0 1-13 0C3.5 9.6 7 6 10 2z" /></svg>
                    <span>{weekday.format(new Date(`${day.day}T00:00:00`))}</span>
                    <span className="sr-only">{short ? copy.shortDay : copy.covered}</span>
                  </li>
                );
              })}
            </ol>
          </div>
        </div>

        <figure className="tank" aria-label={`${copy.tankNow}: ${formatLitres(totals.end_storage_l, locale)} / ${formatLitres(building.capacityL, locale)}`}>
          <div className="tank__body" style={{ "--fill": fill } as CSSProperties}>
            <div className="tank__water"><span className="tank__surface" /></div>
            <div className="tank__marks" aria-hidden="true"><i /><i /><i /></div>
          </div>
          <figcaption>
            <span>{copy.tankNow}</span>
            <strong>{formatLitres(totals.end_storage_l, locale)}</strong>
            <span>{copy.of} {formatLitres(building.capacityL, locale)} · {formatNumber(Math.round(fill * 100), locale)}%</span>
            <span className="chip chip--modelled">{copy.modelled}</span>
          </figcaption>
        </figure>
      </section>

      <section aria-label={copy.lastSevenDays} className="ledger">
        {ledger.map((item) => (
          <div className={`ledger__item ledger__item--${item.tone}`} key={item.label}>
            <p className="ledger__label">{item.label}</p>
            <p className="ledger__value">{item.value}</p>
            <p className="ledger__meta">{copy.lastSevenDays} <span className="chip chip--modelled">{copy.modelled}</span></p>
          </div>
        ))}
      </section>

      <div className="content-grid content-grid--overview">
        <section className="panel water-story">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">{copy.lastSevenDays}</p>
              <h2>{copy.waterStory}</h2>
              <p className="muted">{copy.waterStoryText}</p>
            </div>
                      </div>
          <WaterChart
            capturedLabel={copy.capture}
            data={rainfall}
            label={`${copy.waterStory} — ${copy.capture} and ${copy.used}`}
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
            <span className="status-dot status-dot--warning" aria-label={copy.incompleteData} />
          </div>
          <div className="data-status">
            <span className="status-icon status-icon--rain" aria-hidden="true">☂</span>
            <div><strong>{copy.rainfallSource}</strong><span>{copy.rainfallPartial}</span></div>
          </div>
          <div className="data-status">
            <span className="status-icon status-icon--quote" aria-hidden="true">“</span>
            <div><strong>{copy.noQuote}</strong><span>{copy.quoteUnavailable}</span></div>
          </div>
          <div className="data-status">
            <span className="status-icon status-icon--meter" aria-hidden="true">◉</span>
            <div><strong>{copy.noMeter}</strong><span>{copy.noMeterHint}</span></div>
          </div>
        </section>
      </div>

      <section className="panel next-steps">
        <div className="next-steps__intro">
          <div><p className="eyebrow">{copy.thisSeason}</p><h2>{copy.nextSteps}</h2><p className="muted">{copy.nextStepsText}</p></div>
        </div>
        <article className="next-step-card">
          <div><h3>{copy.reviewBuilding}</h3><p>{copy.reviewBuildingText}</p></div>
          <button className="text-button" onClick={() => onNavigate("building")} type="button">{copy.openBuilding}</button>
        </article>
        <article className="next-step-card next-step-card--task">
          <div><h3>{copy.checkTask}</h3><p>{copy.checkTaskText}</p></div>
          <button className="text-button" onClick={() => onNavigate("maintenance")} type="button">{copy.openTasks} ({formatNumber(openTasks, locale)})</button>
        </article>
      </section>
    </>
  );
}
