import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { localReplay } from "./replay";
import { addDays, isMonsoon, monthlyRows, quoteForCapacity, sliderMax, sumRows } from "./series";

const csv = readFileSync(new URL("../../public/sample_rainfall_2024.csv", import.meta.url), "utf8");
const rainfall = csv
  .split("\n")
  .filter((line) => /^\d{4}-\d{2}-\d{2},/.test(line))
  .map((line) => {
    const [date, mm] = line.split(",");
    return { date, rainfall_mm: Number(mm) };
  });

describe("sample year on Kengeri Hostel A (demo journey step 3)", () => {
  const run = (capacity_l: number) =>
    localReplay({ roof_m2: 100, factor: 0.8, demand_l_day: 500, capacity_l, rainfall });

  it("is a complete 366-day year", () => {
    expect(rainfall).toHaveLength(366);
    expect(run(1000).complete_year).toBe(true);
  });

  it("matches the QA script: captured 75,240 L, used 53,200 to 75,240 L", () => {
    const small = run(1000).totals;
    const big = run(2000).totals;
    expect(Math.round(small.captured_l)).toBe(75240);
    expect(Math.round(big.captured_l)).toBe(75240);
    expect(Math.round(small.used_l)).toBe(53200);
    expect(Math.round(big.used_l)).toBe(75240);
    expect(Math.round(big.used_l - small.used_l)).toBe(22040);
  });

  it("monthly rows add up to the year totals", () => {
    const replay = run(2000);
    const months = monthlyRows(replay.daily);
    expect(months).toHaveLength(12);
    expect(months[0].month).toBe("2024-01");
    const used = months.reduce((s, m) => s + m.usedL, 0);
    expect(used).toBeCloseTo(replay.totals.used_l, 6);
    expect(months.reduce((s, m) => s + m.days, 0)).toBe(366);
  });

  it("monsoon filter keeps June to September only", () => {
    const monsoon = run(1000).daily.filter((d) => isMonsoon(d.date));
    expect(monsoon).toHaveLength(30 + 31 + 31 + 30);
    expect(sumRows(monsoon).days).toBe(122);
  });
});

describe("plan helpers", () => {
  it("finds the quote that matches the chosen size", () => {
    const quotes = [{ id: "a", capacity_l: 1000 }, { id: "b", capacity_l: 2000 }];
    expect(quoteForCapacity(quotes, 2000)?.id).toBe("b");
    expect(quoteForCapacity(quotes, 2500)).toBeNull();
  });

  it("gives the slider room for 4x the tank and 2x the biggest quote", () => {
    expect(sliderMax(1000, [1000, 2000, 5000])).toBe(10000);
    expect(sliderMax(5000, [12000])).toBe(24000);
  });

  it("adds days across month ends", () => {
    expect(addDays("2026-12-28", 7)).toBe("2027-01-04");
  });
});
