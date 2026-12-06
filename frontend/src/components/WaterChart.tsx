import type { Locale } from "../types";
import type { Bar } from "../lib/series";
import { formatNumber } from "../lib/format";

interface WaterChartProps {
  bars: Bar[];
  locale: Locale;
  capturedLabel: string;
  usedLabel: string;
  label: string;
}

export default function WaterChart({ bars, locale, capturedLabel, usedLabel, label }: WaterChartProps) {
  const max = Math.max(1, ...bars.flatMap((bar) => [bar.capturedL, bar.usedL]));
  const slot = 56;
  const chartWidth = Math.max(360, bars.length * slot + 48);
  const x = (index: number) => 32 + index * ((chartWidth - 48) / Math.max(1, bars.length)) + slot / 2 - 8;

  return (
    <div className="water-chart">
      <div className="chart-legend">
        <span><i className="legend-dot legend-dot--capture" />{capturedLabel}</span>
        <span><i className="legend-dot legend-dot--used" />{usedLabel}</span>
      </div>
      <div className="chart-scroll">
        <svg aria-label={label} className="chart-svg" role="img" viewBox={`0 0 ${chartWidth} 210`}>
          <line className="chart-grid" x1="20" x2={chartWidth - 16} y1="168" y2="168" />
          <line className="chart-grid" x1="20" x2={chartWidth - 16} y1="108" y2="108" />
          <line className="chart-grid" x1="20" x2={chartWidth - 16} y1="48" y2="48" />
          {bars.map((bar, index) => {
            const center = x(index);
            const capturedHeight = (bar.capturedL / max) * 112;
            const usedHeight = (bar.usedL / max) * 112;
            return (
              <g key={bar.key}>
                <rect className="chart-bar chart-bar--capture" height={capturedHeight} rx="5" width="16" x={center - 17} y={168 - capturedHeight}>
                  <title>{`${bar.label} · ${capturedLabel}: ${formatNumber(Math.round(bar.capturedL), locale)} L`}</title>
                </rect>
                <rect className="chart-bar chart-bar--used" height={usedHeight} rx="5" width="16" x={center + 1} y={168 - usedHeight}>
                  <title>{`${bar.label} · ${usedLabel}: ${formatNumber(Math.round(bar.usedL), locale)} L`}</title>
                </rect>
                <text className="chart-date" textAnchor="middle" x={center} y="194">{bar.label}</text>
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}
