import { describe, expect, it } from "vitest";
import { outlineSourceKey, parseCoordinates, ringAreaM2, type Position } from "./roof";

describe("roof outline", () => {
  // 0.0001 degrees at 12.92 N is 10.85 m east by 11.06 m north
  const ring: Position[] = [[77.5, 12.92], [77.5001, 12.92], [77.5001, 12.9201], [77.5, 12.9201]];

  it("measures a ring in square metres, whichever way it is drawn", () => {
    expect(ringAreaM2(ring)).toBeCloseTo(120.0, 0);
    expect(ringAreaM2([...ring].reverse())).toBeCloseTo(ringAreaM2(ring), 3);
  });

  it("is zero until there are three corners", () => {
    expect(ringAreaM2(ring.slice(0, 2))).toBe(0);
  });

  it("names the source", () => {
    expect(outlineSourceKey("Google Open Buildings")).toBe("roofFromSatellite");
    expect(outlineSourceKey("OpenStreetMap")).toBe("roofFromMappers");
    expect(outlineSourceKey("drawn_on_map")).toBe("roofFromDrawing");
  });

  it("reads pasted coordinates but leaves names alone", () => {
    expect(parseCoordinates("12.9237, 77.4987")).toEqual({ latitude: 12.9237, longitude: 77.4987 });
    expect(parseCoordinates("95, 77")).toBeNull();
    expect(parseCoordinates("RV College")).toBeNull();
  });
});
