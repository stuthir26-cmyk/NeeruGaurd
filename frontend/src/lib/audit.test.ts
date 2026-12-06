import { describe, expect, it } from "vitest";
import audit from "../../../docs/qa/audit_days.json";
import { localReplay, type DailySimulationRow, type SimulationTotals } from "./replay";

// Member 4 hand-audited days: the client replay must agree with the hand calculation.
describe("localReplay against hand-audited days", () => {
  for (const tc of audit.cases) {
    it(tc.name, () => {
      const result = localReplay(tc.input);
      expect(result.daily).toHaveLength(1);
      const row = result.daily[0];
      for (const [key, expected] of Object.entries(tc.expected_day)) {
        const actual = row[key as keyof DailySimulationRow];
        if (typeof expected === "boolean") expect(actual).toBe(expected);
        else expect(actual as number).toBeCloseTo(expected, 9);
      }
    });
  }

  it(audit.chained_run.name, () => {
    const result = localReplay(audit.chained_run.input);
    for (const [key, expected] of Object.entries(audit.chained_run.expected_totals)) {
      expect(result.totals[key as keyof SimulationTotals]).toBeCloseTo(expected, 9);
    }
  });
});
