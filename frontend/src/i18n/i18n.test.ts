import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import en from "./en";
import kn from "./kn";

describe("translations", () => {
  it("English and Kannada have the same keys", () => {
    expect(Object.keys(kn).sort()).toEqual(Object.keys(en).sort());
  });

  it("every copy key used in the pages exists", () => {
    const dirs = ["../pages", "../components", "../components/BranchedMenu", "../components/RoofMap", ".."];
    const used = new Set<string>();
    for (const dir of dirs) {
      const url = new URL(`${dir}/`, import.meta.url);
      for (const file of readdirSync(url)) {
        if (!file.endsWith(".tsx")) continue;
        const src = readFileSync(new URL(file, url), "utf8");
        for (const m of src.matchAll(/copy\.([a-zA-Z_]+)/g)) used.add(m[1]);
      }
    }
    const missing = [...used].filter((key) => !(key in en));
    expect(missing).toEqual([]);
  });

  it("has a label for every API enum value", () => {
    const keys = [
      "issue_no_water", "issue_blocked_gutter", "issue_filter_cleaning", "issue_leak", "issue_other",
      "status_open", "status_in_progress", "status_done",
      "channel_sms", "channel_call", "channel_both", "alertHint_sms", "alertHint_call", "alertHint_both",
      "alertsOff_sms", "alertsOff_call",
      "alert_sending", "alert_accepted", "alert_failed", "alert_not_configured", "alert_limit_reached",
      "rule_a", "rule_b", "rule_c", "rule_balanced",
      "type_hostel", "type_apartment", "type_school",
      "roofFromSatellite", "roofFromMappers", "roofFromDrawing",
    ];
    for (const key of keys) {
      expect(en[key], key).toBeTruthy();
      expect(kn[key], key).toBeTruthy();
    }
  });
});
