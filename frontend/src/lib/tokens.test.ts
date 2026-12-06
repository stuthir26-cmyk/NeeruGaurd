import { describe, expect, it } from "vitest";
import { getToken, setToken } from "./tokens";

function memoryStorage() {
  const data = new Map<string, string>();
  return { getItem: (k: string) => data.get(k) ?? null, setItem: (k: string, v: string) => void data.set(k, v) };
}

describe("building access codes", () => {
  it("falls back to the published demo code for the seed building", () => {
    expect(getToken("kengeri-hostel-a", memoryStorage())).toBe("neeruguard-demo-kengeri-hostel-a");
    expect(getToken("other", memoryStorage())).toBeNull();
  });

  it("stores, overrides and clears a code", () => {
    const s = memoryStorage();
    setToken("b1", "  secret  ", s);
    expect(getToken("b1", s)).toBe("secret");
    setToken("kengeri-hostel-a", "custom", s);
    expect(getToken("kengeri-hostel-a", s)).toBe("custom");
    setToken("b1", "", s);
    expect(getToken("b1", s)).toBeNull();
  });
});
