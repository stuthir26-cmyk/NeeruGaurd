/**
 * Pure client-side daily rainwater-balance replay (PRD §8).
 * Owned by Member 2; must match backend/simulation.py `calculate()` identically.
 */

export const ASSUMPTION_TEXT = "Rainfall is collected before same-day demand.";
export const EPSILON = 1e-6;

export interface RainDay {
  date: string;
  rainfall_mm: number;
}

export interface DailySimulationRow {
  date: string;
  rainfall_mm: number;
  opening_l: number;
  capture_l: number;
  overflow_l: number;
  available_l: number;
  used_l: number;
  end_storage_l: number;
  shortfall_l: number;
  fully_covered: boolean;
  empty: boolean;
}

export interface SimulationTotals {
  captured_l: number;
  used_l: number;
  overflow_l: number;
  shortfall_l: number;
  fully_covered_days: number;
  empty_days: number;
  end_storage_l: number;
  demand_total_l: number;
}

export interface Replay {
  totals: SimulationTotals;
  daily: DailySimulationRow[];
  complete_year: boolean;
  day_count: number;
  assumption: string;
}

export interface ReplayInput {
  roof_m2: number;
  factor: number;
  demand_l_day: number;
  capacity_l: number;
  rainfall: RainDay[];
  opening_l?: number;
}

function isLeapYear(year: number): boolean {
  return year % 4 === 0 && (year % 100 !== 0 || year % 400 === 0);
}

export function isCompleteCalendarYear(dates: string[]): boolean {
  if (dates.length !== 365 && dates.length !== 366) {
    return false;
  }
  const isoPattern = /^(\d{4})-(\d{2})-(\d{2})$/;
  const firstMatch = isoPattern.exec(dates[0]);
  const lastMatch = isoPattern.exec(dates[dates.length - 1]);
  if (!firstMatch || !lastMatch) {
    return false;
  }
  const year = Number(firstMatch[1]);
  if (dates[0] !== `${year}-01-01` || dates[dates.length - 1] !== `${year}-12-31`) {
    return false;
  }
  const expectedDays = isLeapYear(year) ? 366 : 365;
  if (dates.length !== expectedDays) {
    return false;
  }

  let prevMs = Date.UTC(year, 0, 1);
  for (let i = 1; i < dates.length; i += 1) {
    const m = isoPattern.exec(dates[i]);
    if (!m) {
      return false;
    }
    const currMs = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
    if (currMs - prevMs !== 86_400_000) {
      return false;
    }
    prevMs = currMs;
  }
  return true;
}

export function localReplay(input: ReplayInput): Replay {
  const {
    roof_m2,
    factor,
    demand_l_day,
    capacity_l,
    rainfall,
    opening_l = 0.0,
  } = input;

  if (roof_m2 <= 0) {
    throw new Error("roof_m2 must be greater than 0");
  }
  if (factor < 0 || factor > 1) {
    throw new Error("factor must be between 0 and 1");
  }
  if (demand_l_day < 0) {
    throw new Error("demand_l_day must be non-negative");
  }
  if (capacity_l < 0) {
    throw new Error("capacity_l must be non-negative");
  }
  if (opening_l < 0) {
    throw new Error("opening_l must be non-negative");
  }
  if (opening_l > capacity_l) {
    throw new Error("opening_l cannot exceed capacity_l");
  }

  let storage = opening_l;
  let captured_total = 0;
  let used_total = 0;
  let overflow_total = 0;
  let shortfall_total = 0;
  let fully_covered_days = 0;
  let empty_days = 0;
  const daily: DailySimulationRow[] = [];

  for (const day of rainfall) {
    if (day.rainfall_mm < 0) {
      throw new Error(`Negative rainfall on ${day.date}: ${day.rainfall_mm}`);
    }

    const day_opening = storage;
    const capture = day.rainfall_mm * roof_m2 * factor;
    const overflow = Math.max(0, day_opening + capture - capacity_l);
    const available = Math.min(capacity_l, day_opening + capture);
    const used = Math.min(available, demand_l_day);
    const s_next = available - used;
    const shortfall = demand_l_day - used;
    const fully_covered = shortfall < EPSILON;
    const empty = s_next < EPSILON;

    captured_total += capture;
    used_total += used;
    overflow_total += overflow;
    shortfall_total += shortfall;
    if (fully_covered) {
      fully_covered_days += 1;
    }
    if (empty) {
      empty_days += 1;
    }

    daily.push({
      date: day.date,
      rainfall_mm: day.rainfall_mm,
      opening_l: day_opening,
      capture_l: capture,
      overflow_l: overflow,
      available_l: available,
      used_l: used,
      end_storage_l: s_next,
      shortfall_l: shortfall,
      fully_covered,
      empty,
    });
    storage = s_next;
  }

  const day_count = rainfall.length;
  return {
    totals: {
      captured_l: captured_total,
      used_l: used_total,
      overflow_l: overflow_total,
      shortfall_l: shortfall_total,
      fully_covered_days,
      empty_days,
      end_storage_l: storage,
      demand_total_l: demand_l_day * day_count,
    },
    daily,
    complete_year: isCompleteCalendarYear(rainfall.map((d) => d.date)),
    day_count,
    assumption: ASSUMPTION_TEXT,
  };
}
