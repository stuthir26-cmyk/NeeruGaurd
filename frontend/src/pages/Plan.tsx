import type { Copy, Building, DailyWaterRecord, Locale, RainSource } from "../types";
import PageHeading from "../components/PageHeading";
import JellyRadio from "../components/JellyRadio/JellyRadio";
import { formatDate, formatLitres, formatNumber } from "../lib/format";

interface PlanProps {
  building: Building;
  copy: Copy;
  locale: Locale;
  rainfall: DailyWaterRecord[];
  source: RainSource;
  onSourceChange: (source: RainSource) => void;
}

export default function PlanPage({
  building,
  copy,
  locale,
  rainfall,
  source,
  onSourceChange,
}: PlanProps) {
  const potentialCapture = rainfall.reduce((total, record) => total + record.capturedL, 0);

  return (
    <>
      <PageHeading description={copy.planIntro} title={copy.planTitle} />
      <section className="panel plan-controls">
        <div className="panel-heading">
          <div><p className="eyebrow">{copy.source}</p><h2>{copy.switchBuilding}: {building.name}</h2></div>
          <span className="step-number">01</span>
        </div>
        <JellyRadio
          label={copy.source}
          name="rain-source"
          onChange={onSourceChange}
          options={[
            { value: "station", label: copy.station },
            { value: "csv", label: copy.sampleCsv },
          ]}
          value={source}
        />
        <div className={`source-message${source === "csv" ? " source-message--warning" : ""}`} role="status">
          <span aria-hidden="true">{source === "csv" ? "!" : "i"}</span>
          <p>{source === "csv" ? copy.sourceCsvHint : copy.sourceStationHint}</p>
        </div>
      </section>

      <div className="content-grid content-grid--plan">
        <section className="panel plan-estimate">
          <div className="panel-heading"><div><p className="eyebrow">{copy.demo}</p><h2>{copy.supplyEstimate}</h2></div><span className="panel-icon" aria-hidden="true">⌁</span></div>
          <p className="muted">{copy.supplyEstimateHint}</p>
          {source === "csv" ? (
            <div className="estimate-number">{formatLitres(potentialCapture, locale)}<small>{copy.lastSevenDays}</small></div>
          ) : (
            <div className="empty-estimate"><span aria-hidden="true">◌</span><p>{copy.sourceStationHint}</p></div>
          )}
          <div className="estimate-detail">
            <span>{copy.dailyDemandLabel}</span><strong>{formatLitres(building.dailyDemandL, locale)} / {copy.perDay}</strong>
          </div>
          <div className="estimate-detail">
            <span>{copy.rainCoverage}</span><strong>312 / 365</strong>
          </div>
        </section>
        <section className="panel incomplete-panel">
          <div className="incomplete-icon" aria-hidden="true">!</div>
          <p className="eyebrow">{copy.sourceLabel}</p>
          <h2>{copy.incompleteData}</h2>
          <p>{copy.incompleteDataText}</p>
          <div className="coverage-track" role="img" aria-label={`${copy.rainCoverage}: 312 / 365`}>
            <span style={{ width: `${(312 / 365) * 100}%` }} />
          </div>
          <small>{formatNumber(312 / 365 * 100, locale)}% · {copy.rainfallPartial}</small>
        </section>
      </div>

      <section className="panel table-panel">
        <div className="panel-heading"><div><p className="eyebrow">{copy.lastSevenDays}</p><h2>{copy.planTable}</h2></div><span className="table-caption">{copy.demo}</span></div>
        {source === "csv" ? (
          <div className="table-scroll">
            <table>
              <thead><tr><th>{copy.date}</th><th>{copy.rain} (mm)</th><th>{copy.expectedCapture} (L)</th></tr></thead>
              <tbody>{rainfall.map((record) => (
                <tr key={record.day}>
                  <td>{formatDate(record.day, locale)}</td>
                  <td>{formatNumber(record.rainMm, locale)} mm</td>
                  <td>{formatNumber(record.rainMm * building.roofM2 * building.collectionFactor, locale)} L</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        ) : <p className="empty-table">{copy.sourceStationHint}</p>}
      </section>
    </>
  );
}
