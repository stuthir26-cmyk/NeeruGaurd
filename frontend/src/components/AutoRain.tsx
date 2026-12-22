import RainProvenance from "./RainProvenance";
import { formatDate, formatNumber } from "../lib/format";
import type { PageProps } from "../state";

/** Rainfall for the building's place, loaded without anyone entering it. */
export default function AutoRain({ data, actions }: PageProps) {
  const { copy, locale, building, series, siteRain, rainBusy, rainError } = data;
  const mm = (value: number) => `${formatNumber(value, locale, 0)} mm`;
  const now = siteRain?.current;
  const wettest = siteRain ? Math.max(...siteRain.years.map((y) => y.rainfall_mm)) : 0;

  return (
    <section aria-labelledby="rain-data-title" className="panel source-panel">
      <div className="source-panel__pick">
        <h2 id="rain-data-title">{copy.rainfallData}</h2>
        <p className="muted">{copy.rainAuto.replace("{place}", building.locality)}</p>
        {siteRain && (
          <>
            <dl className="rain-facts">
              <div><dt>{copy.rainAverage.replace("{n}", formatNumber(siteRain.years.length, locale))}</dt><dd>{mm(siteRain.average_year_mm)}</dd></div>
              {now && <div><dt>{copy.rainThisYear.replace("{date}", formatDate(now.as_of, locale))}</dt><dd>{mm(now.year_to_date_mm)}</dd><span>{copy.rainUsual.replace("{mm}", mm(now.usual_to_date_mm))}</span></div>}
              {now && <div><dt>{copy.rainLastMonth}</dt><dd>{mm(now.last_30_days_mm)}</dd></div>}
            </dl>
            <ul aria-label={copy.rainByYear} className="rain-years">
              {siteRain.years.map((y) => (
                <li key={y.year} title={`${y.year}: ${mm(y.rainfall_mm)}`}>
                  <span className="sr-only">{y.year}: {mm(y.rainfall_mm)}</span>
                  <i aria-hidden="true" style={{ height: `${wettest ? (y.rainfall_mm / wettest) * 56 : 0}px` }} />
                  <small aria-hidden="true">{String(y.year).slice(2)}</small>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>
      <div aria-live="polite" className={`source-panel__coverage${siteRain ? " source-panel__coverage--ok" : ""}`} role="status">
        {rainBusy ? <p>{copy.loadingRain}</p> : series ? (
          <>
            {!siteRain && <p className="source-panel__warning"><strong>{copy.rainFallbackTitle}</strong> {copy.rainFallback}</p>}
            <p className="source-panel__days"><strong>{series.start_date.slice(0, 4)}</strong> {copy.rainReplayed}</p>
            <RainProvenance copy={copy} locale={locale} series={series} />
          </>
        ) : <p>{copy.noRainYet}</p>}
        {rainError && <p className="field-error">{rainError}</p>}
        {!rainBusy && !siteRain && (
          <button className="button button--quiet button--small" onClick={() => actions.reloadRain()} type="button">{copy.retry}</button>
        )}
      </div>
    </section>
  );
}
