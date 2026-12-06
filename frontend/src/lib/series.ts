/** Helpers that turn a rainfall replay into what the pages display. */
import type { DailySimulationRow, SimulationTotals } from "./replay";

export interface Bar {
  key: string;
  label: string;
  capturedL: number;
  usedL: number;
}

export interface MonthRow {
  month: string; // YYYY-MM
  rainMm: number;
  capturedL: number;
  usedL: number;
  overflowL: number;
  shortfallL: number;
  days: number;
}

export function monthlyRows(daily: DailySimulationRow[]): MonthRow[] {
  const byMonth = new Map<string, MonthRow>();
  for (const row of daily) {
    const month = row.date.slice(0, 7);
    const current = byMonth.get(month) ?? {
      month, rainMm: 0, capturedL: 0, usedL: 0, overflowL: 0, shortfallL: 0, days: 0,
    };
    current.rainMm += row.rainfall_mm;
    current.capturedL += row.capture_l;
    current.usedL += row.used_l;
    current.overflowL += row.overflow_l;
    current.shortfallL += row.shortfall_l;
    current.days += 1;
    byMonth.set(month, current);
  }
  return [...byMonth.values()].sort((a, b) => a.month.localeCompare(b.month));
}

/** Monsoon months for Bengaluru (south-west monsoon, June to September). */
export const MONSOON_MONTHS = ["06", "07", "08", "09"];

export function isMonsoon(date: string): boolean {
  return MONSOON_MONTHS.includes(date.slice(5, 7));
}

export function sumRows(daily: DailySimulationRow[]): Pick<SimulationTotals, "captured_l" | "used_l" | "overflow_l" | "shortfall_l"> & { days: number } {
  return daily.reduce(
    (acc, row) => ({
      captured_l: acc.captured_l + row.capture_l,
      used_l: acc.used_l + row.used_l,
      overflow_l: acc.overflow_l + row.overflow_l,
      shortfall_l: acc.shortfall_l + row.shortfall_l,
      days: acc.days + 1,
    }),
    { captured_l: 0, used_l: 0, overflow_l: 0, shortfall_l: 0, days: 0 },
  );
}

/** Pick the quote whose capacity matches the chosen tank size, if any. */
export function quoteForCapacity<T extends { capacity_l: number }>(quotes: T[], capacityL: number): T | null {
  return quotes.find((q) => Math.abs(q.capacity_l - capacityL) < 0.5) ?? null;
}

/** Slider upper bound: room to explore at least 4x the current tank and twice the largest quote. */
export function sliderMax(existingL: number, quoteCapacities: number[]): number {
  const raw = Math.max(10000, existingL * 4, ...quoteCapacities.map((c) => c * 2));
  return Math.ceil(raw / 1000) * 1000;
}

export function newIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export function addDays(isoDate: string, days: number): string {
  const d = new Date(`${isoDate}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

export function todayIso(): string {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60000);
  return local.toISOString().slice(0, 10);
}
