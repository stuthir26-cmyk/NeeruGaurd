/** Helpers for roof outlines picked or drawn on the map. */
export type Position = [number, number]; // [lon, lat]
export type Polygon = Position[][]; // outside ring first, then holes

export interface RoofChoice {
  latitude: number;
  longitude: number;
  footprintIds: string[];
  drawn: Position[][];
  /** Shown while choosing. The server measures the outline again when it is saved. */
  areaM2: number;
}

/** Flat area in m² of one ring, for the live figure while drawing. */
export function ringAreaM2(ring: Position[]): number {
  if (ring.length < 3) return 0;
  const [lon0, lat0] = ring[0];
  const p = (lat0 * Math.PI) / 180;
  const kx = 111412.84 * Math.cos(p) - 93.5 * Math.cos(3 * p);
  const ky = 111132.92 - 559.82 * Math.cos(2 * p) + 1.175 * Math.cos(4 * p);
  let twice = 0;
  ring.forEach(([lon, lat], i) => {
    const [nextLon, nextLat] = ring[(i + 1) % ring.length];
    twice += (lon - lon0) * kx * (nextLat - lat0) * ky - (nextLon - lon0) * kx * (lat - lat0) * ky;
  });
  return Math.abs(twice) / 2;
}

/** Plain-language key for where an outline came from. */
export function outlineSourceKey(dataset: string): "roofFromSatellite" | "roofFromMappers" | "roofFromDrawing" {
  if (dataset === "drawn_on_map") return "roofFromDrawing";
  return dataset === "Google Open Buildings" || dataset === "Microsoft ML Buildings" ? "roofFromSatellite" : "roofFromMappers";
}

/** Reads "12.9237, 77.4987", the form Google Maps copies, so a place can be pasted. */
export function parseCoordinates(text: string): { latitude: number; longitude: number } | null {
  const match = /^\s*(-?\d{1,2}(?:\.\d+)?)\s*,\s*(-?\d{1,3}(?:\.\d+)?)\s*$/.exec(text);
  if (!match) return null;
  const latitude = Number(match[1]);
  const longitude = Number(match[2]);
  return Math.abs(latitude) <= 90 && Math.abs(longitude) <= 180 ? { latitude, longitude } : null;
}
