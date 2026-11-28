import { describe, expect, it } from "vitest";
import vectors from "../../../shared/test_vectors/simulation_parity.json";
import { localReplay } from "./replay";

describe("localReplay parity against shared vectors", () => {
  for (const tc of vectors.cases) {
    it(tc.name, () => {
      const result = localReplay(tc.input);
      expect(result.totals.captured_l).toBeCloseTo(tc.expected_totals.captured_l, 6);
      expect(result.totals.used_l).toBeCloseTo(tc.expected_totals.used_l, 6);
      expect(result.totals.overflow_l).toBeCloseTo(tc.expected_totals.overflow_l, 6);
      expect(result.totals.shortfall_l).toBeCloseTo(tc.expected_totals.shortfall_l, 6);
      expect(result.totals.fully_covered_days).toBe(tc.expected_totals.fully_covered_days);
      expect(result.totals.empty_days).toBe(tc.expected_totals.empty_days);
      expect(result.totals.end_storage_l).toBeCloseTo(tc.expected_totals.end_storage_l, 6);
      expect(result.totals.demand_total_l).toBeCloseTo(tc.expected_totals.demand_total_l, 6);

      const opening = tc.input.opening_l ?? 0;
      const lhs = opening + result.totals.captured_l;
      const rhs = result.totals.used_l + result.totals.overflow_l + result.totals.end_storage_l;
      expect(lhs).toBeCloseTo(rhs, 6);
    });
  }

  it("rejects opening_l greater than capacity_l", () => {
    expect(() =>
      localReplay({
        roof_m2: 100,
        factor: 0.8,
        demand_l_day: 500,
        capacity_l: 1000,
        opening_l: 1001,
        rainfall: [{ date: "2024-01-01", rainfall_mm: 0 }],
      }),
    ).toThrow(/opening_l/);
  });
});
