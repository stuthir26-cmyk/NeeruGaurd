import type { RainfallSeries } from "../api/neeruguard";
import type { Copy, Locale } from "../types";
import { formatDate, formatDateTime, formatNumber } from "../lib/format";

/** One-line provenance for the loaded rainfall: source, model, place, dates, fetched time. */
export function sourceLabel(series: RainfallSeries, copy: Copy): string {
  if (series.source === "synthetic_sample") return copy.sourceSample;
  if (series.source === "uploaded_csv") return copy.sourceCsv;
  if (series.source.includes("open") || series.model.toLowerCase().includes("era5")) return copy.sourceHistorical;
  return series.source;
}

export default function RainProvenance({ series, copy, locale }: { series: RainfallSeries; copy: Copy; locale: Locale }) {
  const coords = series.latitude !== null && series.longitude !== null
    ? `${formatNumber(series.latitude, locale, 4)}, ${formatNumber(series.longitude, locale, 4)}`
    : copy.noCoordinates;
  return (
    <p className="provenance">
      <strong>{sourceLabel(series, copy)}</strong>
      <span>{copy.model}: {series.model}</span>
      <span>{coords}</span>
      <span>{formatDate(series.start_date, locale)} – {formatDate(series.end_date, locale)}</span>
      <span>{copy.fetched} {formatDateTime(series.fetched_at, locale)}</span>
    </p>
  );
}
