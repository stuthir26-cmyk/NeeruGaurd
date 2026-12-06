import type { Copy, DailyWaterRecord, ImpactFilter, Locale } from "../types";
import PageHeading from "../components/PageHeading";
import JellyRadio from "../components/JellyRadio/JellyRadio";
import WaterChart from "../components/WaterChart";
import { formatLitres } from "../lib/format";

interface ImpactProps {
  copy: Copy;
  locale: Locale;
  rainfall: DailyWaterRecord[];
  filter: ImpactFilter;
  onFilterChange: (filter: ImpactFilter) => void;
}

export default function ImpactPage({
  copy,
  locale,
  rainfall,
  filter,
  onFilterChange,
}: ImpactProps) {
  const selectedRainfall = filter === "fourDays" ? rainfall.slice(-4) : rainfall;
  const totals = selectedRainfall.reduce(
    (current, record) => ({
      captured: current.captured + record.capturedL,
      used: current.used + record.usedL,
      overflow: current.overflow + record.overflowL,
      shortfall: current.shortfall + record.shortfallL,
    }),
    { captured: 0, used: 0, overflow: 0, shortfall: 0 },
  );
  const metrics = [
    { label: copy.impactCaptured, value: totals.captured, tone: "teal" },
    { label: copy.impactUsed, value: totals.used, tone: "blue" },
    { label: copy.impactOverflow, value: totals.overflow, tone: "amber" },
    { label: copy.impactShortfall, value: totals.shortfall, tone: "coral" },
  ];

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
            onChange={onFilterChange}
            options={[
              { value: "sevenDays", label: copy.lastSevenDays },
              { value: "fourDays", label: copy.lastFourDays },
            ]}
            value={filter}
          />
        }
      />
      <section aria-label={copy.impactTitle} className="metric-grid metric-grid--impact">
        {metrics.map((metric, index) => (
          <article className="metric-card metric-card--compact" key={metric.label}>
            <span className={`metric-icon metric-icon--${metric.tone}`} aria-hidden="true">{["↗", "⌁", "⌄", "−"][index]}</span>
            <p className="metric-label">{metric.label}</p>
            <p className="metric-value">{formatLitres(metric.value, locale)}</p>
            <span className="metric-period">{filter === "fourDays" ? copy.lastFourDays : copy.lastSevenDays} <span className="chip chip--modelled">{copy.modelled}</span></span>
          </article>
        ))}
      </section>
      <p className="measure-note"><span aria-hidden="true">i</span>{copy.separateMeasures}</p>
      <div className="content-grid content-grid--impact">
        <section className="panel water-story">
          <div className="panel-heading">
            <div><p className="eyebrow">{copy.lastSevenDays}</p><h2>{copy.impactChart}</h2></div>
          </div>
          <WaterChart
            capturedLabel={copy.capture}
            data={selectedRainfall}
            label={`${copy.impactChart} — ${copy.capture} and ${copy.used}`}
            locale={locale}
            usedLabel={copy.used}
          />
        </section>
        <section className="panel meter-panel">
          <span className="meter-illustration" aria-hidden="true">◉</span>
          <p className="eyebrow">{copy.evidenceTitle}</p>
          <h2>{copy.noMeterReadings}</h2>
          <p>{copy.noMeterReadingsText}</p>
          <div className="meter-panel__quote"><span aria-hidden="true">“</span>{copy.quoteUnavailable}</div>
        </section>
      </div>
    </>
  );
}
