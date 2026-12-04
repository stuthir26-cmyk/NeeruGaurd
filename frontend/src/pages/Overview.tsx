import type { Copy, DailyWaterRecord, Locale, PageId } from "../types";
import type { SimulationTotals } from "../lib/replay";
import PageHeading from "../components/PageHeading";
import WaterChart from "../components/WaterChart";
import { formatLitres, formatNumber } from "../lib/format";

interface OverviewProps {
  copy: Copy;
  locale: Locale;
  buildingName: string;
  rainfall: DailyWaterRecord[];
  totals: SimulationTotals;
  onNavigate: (page: PageId) => void;
}

export default function Overview({
  copy,
  locale,
  buildingName,
  rainfall,
  totals,
  onNavigate,
}: OverviewProps) {
  const metrics = [
    { label: copy.totalCaptured, value: formatLitres(totals.captured_l, locale), tone: "teal", mark: "↗" },
    { label: copy.waterUsed, value: formatLitres(totals.used_l, locale), tone: "blue", mark: "⌁" },
    { label: copy.overflow, value: formatLitres(totals.overflow_l, locale), tone: "amber", mark: "⌄" },
  ];

  return (
    <>
      <PageHeading
        description={copy.welcomeText}
        eyebrow={copy.overviewEyebrow}
        title={copy.welcome}
        action={<span className="building-pill"><span className="building-pill__dot" />{buildingName}</span>}
      />
      <section aria-label={copy.lastSevenDays} className="metric-grid">
        {metrics.map((metric) => (
          <article className="metric-card" key={metric.label}>
            <span className={`metric-icon metric-icon--${metric.tone}`} aria-hidden="true">
              {metric.mark}
            </span>
            <p className="metric-label">{metric.label}</p>
            <p className="metric-value">{metric.value}</p>
            <span className="metric-period">{copy.lastSevenDays} · {copy.demo}</span>
          </article>
        ))}
        <article className="metric-card metric-card--covered">
          <span className="metric-icon metric-icon--mint" aria-hidden="true">✓</span>
          <p className="metric-label">{copy.daysCovered}</p>
          <p className="metric-value">{formatNumber(totals.fully_covered_days, locale)} <span className="metric-unit">{copy.of} {formatNumber(rainfall.length, locale)}</span></p>
          <span className="metric-period">{copy.days} · {copy.demo}</span>
        </article>
      </section>

      <div className="content-grid content-grid--overview">
        <section className="panel water-story">
          <div className="panel-heading">
            <div>
              <p className="eyebrow">{copy.lastSevenDays}</p>
              <h2>{copy.waterStory}</h2>
              <p className="muted">{copy.waterStoryText}</p>
            </div>
            <span className="panel-icon" aria-hidden="true">⌁</span>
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
          <span className="next-steps__illustration" aria-hidden="true">✳</span>
          <div><p className="eyebrow">{copy.thisSeason}</p><h2>{copy.nextSteps}</h2><p className="muted">{copy.nextStepsText}</p></div>
        </div>
        <article className="next-step-card">
          <span className="step-number">01</span>
          <div><h3>{copy.reviewBuilding}</h3><p>{copy.reviewBuildingText}</p></div>
          <button className="text-button" onClick={() => onNavigate("building")} type="button">{copy.openBuilding}<span aria-hidden="true"> →</span></button>
        </article>
        <article className="next-step-card">
          <span className="step-number">02</span>
          <div><h3>{copy.checkTask}</h3><p>{copy.checkTaskText}</p></div>
          <button className="text-button" onClick={() => onNavigate("maintenance")} type="button">{copy.openTasks}<span aria-hidden="true"> →</span></button>
        </article>
      </section>
    </>
  );
}
