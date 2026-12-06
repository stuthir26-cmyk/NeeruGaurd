export type PageId = "overview" | "building" | "plan" | "maintenance" | "impact";
export type Locale = "en" | "kn";
export type RainSource = "historical" | "csv";
export type TaskFilter = "all" | "open" | "done";
export type ImpactFilter = "record" | "monsoon";

export interface Copy {
  [key: string]: string;
}
