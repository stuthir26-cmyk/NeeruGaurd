import type { Building, DailyWaterRecord, MaintenanceTask } from "../types";
import { localReplay } from "./replay";

export const demoBuilding: Building = {
  id: "community-hall",
  name: "Community Hall",
  location: "Mysuru, Karnataka",
  roofM2: 220,
  collectionFactor: 0.8,
  capacityL: 25000,
  dailyDemandL: 1200,
};

export const demoBuildings: Building[] = [
  demoBuilding,
  {
    id: "ward-library",
    name: "Ward Library",
    location: "Mysuru, Karnataka",
    roofM2: 145,
    collectionFactor: 0.75,
    capacityL: 16000,
    dailyDemandL: 720,
  },
];

const today = new Date();
const isoDay = (offset: number) => {
  const date = new Date(today);
  date.setDate(date.getDate() + offset);
  return date.toISOString().slice(0, 10);
};

const rainfallObservations = [
  { day: isoDay(-6), rainMm: 8 },
  { day: isoDay(-5), rainMm: 0 },
  { day: isoDay(-4), rainMm: 14 },
  { day: isoDay(-3), rainMm: 3 },
  { day: isoDay(-2), rainMm: 21 },
  { day: isoDay(-1), rainMm: 0 },
  { day: isoDay(0), rainMm: 11 },
];

export function getDemoWaterData(building: Building): {
  records: DailyWaterRecord[];
  totals: ReturnType<typeof localReplay>["totals"];
} {
  const replay = localReplay({
    roof_m2: building.roofM2,
    factor: building.collectionFactor,
    demand_l_day: building.dailyDemandL,
    capacity_l: building.capacityL,
    rainfall: rainfallObservations.map(({ day, rainMm }) => ({
      date: day,
      rainfall_mm: rainMm,
    })),
  });
  return {
    records: replay.daily.map((row) => ({
      day: row.date,
      rainMm: row.rainfall_mm,
      capturedL: row.capture_l,
      usedL: row.used_l,
      overflowL: row.overflow_l,
      shortfallL: row.shortfall_l,
    })),
    totals: replay.totals,
  };
}

export const demoTasks: MaintenanceTask[] = [
  {
    id: 1,
    title: "Inspect the first-flush diverter",
    type: "inspection",
    due: isoDay(2),
    status: "due",
    notes: "",
  },
  {
    id: 2,
    title: "Clear leaves from the roof screen",
    type: "cleaning",
    due: isoDay(-2),
    status: "done",
    notes: "Screen cleared and checked.",
  },
  {
    id: 3,
    title: "Check the tank inlet seal",
    type: "repair",
    due: isoDay(6),
    status: "due",
    notes: "",
  },
];
