import { useEffect, useMemo, useState } from "react";
import type { CSSProperties } from "react";
import type { Copy, Building, DailyWaterRecord, Locale, RainSource } from "../types";
import PageHeading from "../components/PageHeading";
import JellyRadio from "../components/JellyRadio/JellyRadio";
import { localReplay } from "../lib/replay";
import { formatDate, formatLitres, formatNumber } from "../lib/format";

interface PlanProps {
  building: Building;
  copy: Copy;
  locale: Locale;
  rainfall: DailyWaterRecord[];
  source: RainSource;
  onSourceChange: (source: RainSource) => void;
}

const DAYS_AVAILABLE = 312;
const DAYS_IN_YEAR = 365;
const TANK_MIN = 1000;
const TANK_MAX = 40000;
const TANK_STEP = 500;

export default function PlanPage({
  building,
  copy,
  locale,
  rainfall,
  source,
  onSourceChange,
}: PlanProps) {
  const [tankL, setTankL] = useState(building.capacityL);
  useEffect(() => setTankL(building.capacityL), [building.capacityL]);

  const replay = useMemo(
    () =>
      localReplay({
        roof_m2: building.roofM2,
        factor: building.collectionFactor,
        demand_l_day: building.dailyDemandL,
        capacity_l: tankL,
        rainfall: rainfall.map((day) => ({ date: day.day, rainfall_mm: day.rainMm })),
      }),
    [building, rainfall, tankL],
  );
  const totals = replay.totals;
  const rainTotal = rainfall.reduce((sum, day) => sum + day.rainMm, 0);
  const captureTotal = rainTotal * building.roofM2 * building.collectionFactor;
  const coverage = DAYS_AVAILABLE / DAYS_IN_YEAR;
  const markerAt = (Math.min(Math.max(building.capacityL, TANK_MIN), TANK_MAX) - TANK_MIN) / (TANK_MAX - TANK_MIN);
  const isCurrent = tankL === building.capacityL;

  const outcomes = [
    { label: copy.impactUsed, value: formatLitres(totals.used_l, locale), tone: "used" },
    { label: copy.impactOverflow, value: formatLitres(totals.overflow_l, locale), tone: "overflow" },
    { label: copy.daysCovered, value: `${formatNumber(totals.fully_covered_days, locale)} ${copy.of} ${formatNumber(rainfall.length, locale)}`, tone: "covered" },
    { label: copy.impactShortfall, value: formatLitres(totals.shortfall_l, locale), tone: "short" },
  ];

  return (
    <>
      <PageHeading description={copy.planIntro} title={copy.planTitle} />

      <section className="panel source-panel" aria-labelledby="rain-data-title">
        <div className="source-panel__pick">
          <h2 id="rain-data-title">{copy.rainfallData}</h2>
          <p className="muted">{building.name}, {formatLitres(building.dailyDemandL, locale)} {copy.perDay}</p>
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
        </div>
        {source === "csv" ? (
          <div className="source-panel__coverage" role="status">
            <p className="source-panel__days">
              <strong>{formatNumber(DAYS_AVAILABLE, locale)}</strong> / {formatNumber(DAYS_IN_YEAR, locale)} {copy.days}
            </p>
            <div className="coverage-track" role="img" aria-label={`${copy.rainCoverage}: ${DAYS_AVAILABLE} / ${DAYS_IN_YEAR}`}>
              <span style={{ width: `${coverage * 100}%` }} />
            </div>
            <p className="source-panel__warning"><strong>{copy.incompleteData}.</strong> {copy.incompleteDataText}</p>
            <p className="field-help">{copy.sampleWindow}</p>
          </div>
        ) : (
          <div className="source-panel__coverage source-panel__coverage--empty" role="status">
            <p>{copy.sourceStationHint}</p>
          </div>
        )}
      </section>

      {source === "csv" ? (
        <section className="panel tank-studio" aria-labelledby="tank-try-title">
          <div className="tank-studio__control">
            <h2 id="tank-try-title">{copy.tankTry}</h2>
            <p className="muted">{copy.tankTryText}</p>
            <label className="tank-studio__value" htmlFor="tank-size">
              <span className="sr-only">{copy.tankCapacity}</span>
              <output htmlFor="tank-size">{formatLitres(tankL, locale)}</output>
              <span className={`chip${isCurrent ? " chip--current" : " chip--modelled"}`}>
                {isCurrent ? copy.currentTank : copy.modelled}
              </span>
            </label>
            <div className="tank-slider">
              <input
                id="tank-size"
                max={TANK_MAX}
                min={TANK_MIN}
                onChange={(event) => setTankL(Number(event.target.value))}
                step={TANK_STEP}
                type="range"
                value={tankL}
                style={{ "--pos": `${((tankL - TANK_MIN) / (TANK_MAX - TANK_MIN)) * 100}%` } as CSSProperties}
              />
              <span aria-hidden="true" className="tank-slider__marker" style={{ left: `${markerAt * 100}%` }} title={copy.currentTank} />
              <div aria-hidden="true" className="tank-slider__scale">
                <span>{formatLitres(TANK_MIN, locale)}</span>
                <span>{formatLitres(TANK_MAX, locale)}</span>
              </div>
            </div>
            {!isCurrent && (
              <button className="text-button" onClick={() => setTankL(building.capacityL)} type="button">
                {copy.resetTank} ({formatLitres(building.capacityL, locale)})
              </button>
            )}
          </div>

          <div className="tank-studio__results">
            <div className="tank-studio__capture">
              <span>{copy.expectedCapture}, {copy.lastSevenDays.toLowerCase()}</span>
              <strong>{formatLitres(totals.captured_l, locale)}</strong>
            </div>
            <dl className="outcomes" aria-live="polite">
              {outcomes.map((item) => (
                <div className={`outcome outcome--${item.tone}`} key={item.label}>
                  <dt>{item.label}</dt>
                  <dd>{item.value}</dd>
                </div>
              ))}
            </dl>
            <p className="field-help">{copy.notMeasured}</p>
          </div>
        </section>
      ) : null}

      <section className="panel table-panel">
        <div className="panel-heading"><div><p className="eyebrow">{copy.lastSevenDays}</p><h2>{copy.planTable}</h2></div></div>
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
              <tfoot>
                <tr>
                  <th scope="row">{copy.total}</th>
                  <td>{formatNumber(rainTotal, locale)} mm</td>
                  <td>{formatNumber(captureTotal, locale)} L</td>
                </tr>
              </tfoot>
            </table>
          </div>
        ) : <p className="empty-table">{copy.sourceStationHint}</p>}
      </section>
    </>
  );
}
