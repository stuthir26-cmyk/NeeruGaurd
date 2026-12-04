import type { DailyWaterRecord, Locale } from "../types";
import { formatNumber } from "../lib/format";

interface WaterChartProps {
  data: DailyWaterRecord[];
  locale: Locale;
  capturedLabel: string;
  usedLabel: string;
  label: string;
}

export default function WaterChart({
  data,
  locale,
  capturedLabel,
  usedLabel,
  label,
}: WaterChartProps) {
  const max = Math.max(1, ...data.flatMap((day) => [day.capturedL, day.usedL]));
  const chartWidth = Math.max(360, data.length * 72);
  const x = (index: number) => 32 + index * ((chartWidth - 64) / data.length);

  return (
    <div className="water-chart">
      <div className="chart-legend">
        <span><i className="legend-dot legend-dot--capture" />{capturedLabel}</span>
        <span><i className="legend-dot legend-dot--used" />{usedLabel}</span>
      </div>
      <div className="chart-scroll">
        <svg
          aria-label={label}
          className="chart-svg"
          role="img"
          viewBox={`0 0 ${chartWidth} 210`}
        >
          <line className="chart-grid" x1="20" x2={chartWidth - 16} y1="168" y2="168" />
          <line className="chart-grid" x1="20" x2={chartWidth - 16} y1="108" y2="108" />
          <line className="chart-grid" x1="20" x2={chartWidth - 16} y1="48" y2="48" />
          {data.map((day, index) => {
            const center = x(index);
            const capturedHeight = (day.capturedL / max) * 112;
            const usedHeight = (day.usedL / max) * 112;
            const date = new Date(`${day.day}T00:00:00`);
            return (
              <g key={day.day}>
                <rect
                  className="chart-bar chart-bar--capture"
                  height={capturedHeight}
                  rx="6"
                  width="19"
                  x={center - 21}
                  y={168 - capturedHeight}
                >
                  <title>{`${capturedLabel}: ${formatNumber(day.capturedL, locale)} L`}</title>
                </rect>
                <rect
                  className="chart-bar chart-bar--used"
                  height={usedHeight}
                  rx="6"
                  width="19"
                  x={center + 2}
                  y={168 - usedHeight}
                >
                  <title>{`${usedLabel}: ${formatNumber(day.usedL, locale)} L`}</title>
                </rect>
                <text className="chart-date" textAnchor="middle" x={center} y="194">
                  {new Intl.DateTimeFormat(locale === "kn" ? "kn-IN" : "en-IN", {
                    day: "numeric",
                    month: "short",
                  }).format(date)}
                </text>
              </g>
            );
          })}
        </svg>
      </div>
    </div>
  );
}
