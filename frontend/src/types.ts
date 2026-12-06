export type PageId = "overview" | "building" | "plan" | "maintenance" | "impact";
export type Locale = "en" | "kn";
export type RainSource = "station" | "csv";
export type TaskFilter = "all" | "due" | "done";
export type ImpactFilter = "sevenDays" | "fourDays";

export interface Building {
  id: string;
  name: string;
  location: string;
  roofM2: number;
  collectionFactor: number;
  capacityL: number;
  dailyDemandL: number;
}

export interface MaintenanceTask {
  id: number;
  title: string;
  type: "inspection" | "cleaning" | "repair";
  due: string;
  status: "due" | "done";
  notes: string;
  evidenceType?: "photo" | "receipt" | "meter" | "other";
  meterReadingL?: number;
  meterReadingDate?: string;
}

export interface DailyWaterRecord {
  day: string;
  rainMm: number;
  capturedL: number;
  usedL: number;
  overflowL: number;
  shortfallL: number;
}

export interface Copy {
  [key: string]: string;
}
