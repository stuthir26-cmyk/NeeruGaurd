/** Typed calls to the NeeruGuard FastAPI backend (docs/integration-contracts-m2.md and -m3.md). */
import type { SimulationTotals } from "../lib/replay";
import { requestBlob, requestJson } from "./client";

export type BuildingType = "hostel" | "apartment" | "school";
export type IssueType = "no_water" | "blocked_gutter" | "filter_cleaning" | "leak" | "other";
export type TaskStatus = "open" | "in_progress" | "done";
export type EvidenceClass = "reported_use" | "dedicated_meter" | "utility_meter";

export interface BuildingSummary {
  id: string;
  name: string;
  building_type: BuildingType;
  locality: string;
  roof_m2: number;
  existing_tank_l: number;
  is_synthetic: boolean;
  updated_at: string;
}

export interface Building extends BuildingSummary {
  factor: number;
  factor_confirmed: boolean;
  footprint_m2: number | null;
  occupants: number;
  demand_l_day: number;
  budget_inr: number | null;
  latitude: number;
  longitude: number;
  created_at: string;
}

export type BuildingPatch = Partial<
  Pick<Building, "roof_m2" | "factor" | "factor_confirmed" | "existing_tank_l" | "demand_l_day" | "occupants">
> & { updated_by?: string };

export interface RainDay {
  date: string;
  rainfall_mm: number;
}

export interface RainfallSeries {
  source: string;
  model: string;
  latitude: number | null;
  longitude: number | null;
  start_date: string;
  end_date: string;
  fetched_at: string;
  sha256: string;
  day_count: number;
  complete_year: boolean;
  missing_date_count: number;
  days: RainDay[];
}

export interface Recommendation {
  rule: "a" | "b" | "c" | "balanced" | string;
  text: string;
  inputs: Record<string, unknown>;
}

export interface CompareOptionInput {
  capacity_l: number;
  installed_inr?: number | null;
  footprint_m2?: number | null;
  supplier_note?: string | null;
}

export interface ComparedOption {
  capacity_l: number;
  installed_inr: number | null;
  footprint_m2: number | null;
  supplier_note: string | null;
  totals: SimulationTotals;
  incremental_used_l: number;
  inr_per_incremental_l: number | null;
  recommendation: Recommendation;
}

export interface CompareResponse {
  baseline_capacity_l: number;
  baseline_totals: SimulationTotals;
  options: ComparedOption[];
  complete_year: boolean;
  day_count: number;
  assumption: string;
  recommendation: Recommendation;
}

export interface Quote {
  id: string;
  building_id: string;
  capacity_l: number;
  installed_inr: number;
  footprint_m2: number | null;
  supplier_note: string | null;
  observed_at: string | null;
  created_at: string;
}

export interface QuoteCreate {
  capacity_l: number;
  installed_inr: number;
  supplier_note?: string | null;
}

export interface MonthlyBalance {
  month: string;
  captured_l: number;
  used_l: number;
  overflow_l: number;
}

export interface Plan {
  id: string;
  building_id: string;
  rainfall_run_id: string;
  quote_id: string | null;
  capacity_l: number;
  opening_l: number;
  baseline_capacity_l: number;
  incremental_used_l: number;
  totals: SimulationTotals;
  monthly: MonthlyBalance[];
  recommendation: Recommendation;
  assumption: string;
  rainfall_run: Omit<RainfallSeries, "days"> & { id: string };
  is_active: boolean;
  created_at: string;
}

export interface Task {
  id: string;
  building_id: string;
  issue_type: IssueType;
  issue: string;
  assignee: string;
  due_date: string;
  status: TaskStatus;
  note: string | null;
  evidence: string | null;
  completed_at: string | null;
  photo_ref: string | null;
  created_at: string;
  updated_at: string;
}

export interface TaskCreate {
  issue_type: IssueType;
  issue: string;
  assignee: string;
  due_date: string;
  note?: string | null;
  contact_id?: string | null;
}

export type AlertChannel = "sms" | "call";

export interface Contact {
  id: string;
  building_id: string;
  name: string;
  role: string;
  phone: string;
  channel: AlertChannel | "both";
  issue_types: IssueType[];
  created_at: string;
}

export interface ContactCreate {
  name: string;
  role: string;
  phone: string;
  channel: Contact["channel"];
  issue_types: IssueType[];
  consent: boolean;
}

export interface TaskAlert {
  id: string;
  task_id: string;
  contact_id: string | null;
  contact_name: string;
  channel: AlertChannel;
  /** "accepted" means the SMS or call service took it, not that it was delivered. */
  status: "sending" | "accepted" | "failed" | "not_configured" | "limit_reached";
  provider: string | null;
  error: string | null;
  message: string;
  created_at: string;
}

export type AlertSetup = Record<AlertChannel, string | null>;

export interface TaskPatch {
  status?: TaskStatus;
  note?: string | null;
  actor?: string | null;
}

export interface TaskEvent {
  id: string;
  task_id: string;
  event_type: string;
  from_status: string | null;
  to_status: string;
  note: string | null;
  evidence: string | null;
  actor: string | null;
  created_at: string;
}

export interface WaterRecord {
  id: string;
  building_id: string;
  evidence_class: EvidenceClass;
  value_l: number;
  units: "L";
  meter_id: string | null;
  recorded_date: string;
  period_start: string | null;
  period_end: string | null;
  note: string | null;
  created_at: string;
}

export interface RecordCreate {
  evidence_class: EvidenceClass;
  value_l: number;
  meter_id?: string | null;
  recorded_date: string;
  period_start?: string | null;
  period_end?: string | null;
  note?: string | null;
}

export interface MeterVolume {
  building_id: string;
  status: "paired_readings_available" | "no_paired_readings";
  total_measured_l: number | null;
  units: "L";
  meters: {
    meter_id: string;
    reading_count: number;
    valid_pair_count: number;
    reset_or_error_count: number;
    total_measured_l: number;
    intervals: { from_date: string; to_date: string; difference_l: number; status: string; flag: string | null }[];
  }[];
  utility_meter_excluded_note: string;
}

const b = (id: string) => `/api/buildings/${encodeURIComponent(id)}`;

export const api = {
  health: () => requestJson<{ status: string; storage: string }>("/api/health"),

  listBuildings: () => requestJson<BuildingSummary[]>("/api/buildings"),
  getBuilding: (id: string) => requestJson<Building>(b(id)),
  patchBuilding: (id: string, patch: BuildingPatch, token: string | null) =>
    requestJson<Building>(b(id), { method: "PATCH", body: patch, token }),

  rainfallYears: () => requestJson<{ min_year: number; max_year: number }>("/api/rainfall/years"),
  historicalRainfall: (year: number, lat: number, lon: number) =>
    requestJson<RainfallSeries>(`/api/rainfall?year=${year}&lat=${lat}&lon=${lon}`),
  uploadRainfall: (file: Blob, filename = "rainfall.csv") => {
    const form = new FormData();
    form.append("file", file, filename);
    return requestJson<RainfallSeries>("/api/rainfall/upload", { method: "POST", body: form });
  },

  compare: (body: {
    roof_m2: number;
    factor: number;
    factor_confirmed: boolean;
    demand_l_day: number;
    baseline_capacity_l: number;
    rainfall: RainDay[];
    options: CompareOptionInput[];
  }, signal?: AbortSignal) => requestJson<CompareResponse>("/api/compare", { method: "POST", body, signal }),

  listQuotes: (id: string) => requestJson<Quote[]>(`${b(id)}/quotes`),
  createQuote: (id: string, quote: QuoteCreate, token: string | null) =>
    requestJson<Quote>(`${b(id)}/quotes`, { method: "POST", body: quote, token }),

  listPlans: (id: string) => requestJson<Plan[]>(`${b(id)}/plans`),
  savePlan: (
    id: string,
    plan: { capacity_l: number; quote_id: string | null; rainfall_run: RainfallSeries },
    token: string | null,
  ) => requestJson<Plan>(`${b(id)}/plans`, { method: "POST", body: { opening_l: 0, ...plan }, token }),

  listTasks: (id: string) => requestJson<Task[]>(`${b(id)}/tasks`),
  createTask: (id: string, task: TaskCreate, token: string | null, idempotencyKey: string) =>
    requestJson<Task>(`${b(id)}/tasks`, {
      method: "POST",
      body: task,
      token,
      headers: { "Idempotency-Key": idempotencyKey },
    }),
  patchTask: (id: string, taskId: string, patch: TaskPatch, token: string | null) =>
    requestJson<Task>(`${b(id)}/tasks/${encodeURIComponent(taskId)}`, { method: "PATCH", body: patch, token }),
  alertSetup: () => requestJson<AlertSetup>("/api/alert-setup"),
  listContacts: (id: string, token: string | null) => requestJson<Contact[]>(`${b(id)}/contacts`, { token }),
  createContact: (id: string, contact: ContactCreate, token: string | null) =>
    requestJson<Contact>(`${b(id)}/contacts`, { method: "POST", body: contact, token }),
  deleteContact: (id: string, contactId: string, token: string | null) =>
    requestBlob(`${b(id)}/contacts/${encodeURIComponent(contactId)}`, { method: "DELETE", token }),
  listAlerts: (id: string, token: string | null) => requestJson<TaskAlert[]>(`${b(id)}/alerts`, { token }),
  sendAlert: (id: string, taskId: string, contactId: string, token: string | null) =>
    requestJson<TaskAlert[]>(`${b(id)}/tasks/${encodeURIComponent(taskId)}/alerts`, {
      method: "POST",
      body: { contact_id: contactId },
      token,
    }),
  taskEvents: (id: string, taskId: string) =>
    requestJson<TaskEvent[]>(`${b(id)}/tasks/${encodeURIComponent(taskId)}/events`),
  uploadTaskPhoto: (id: string, taskId: string, file: File, token: string | null) => {
    const form = new FormData();
    form.append("consent", "true");
    form.append("file", file, file.name);
    return requestJson<{ id: string }>(`${b(id)}/tasks/${encodeURIComponent(taskId)}/photo`, {
      method: "POST",
      body: form,
      token,
    });
  },

  listRecords: (id: string, token: string | null) => requestJson<WaterRecord[]>(`${b(id)}/records`, { token }),
  createRecord: (id: string, record: RecordCreate, token: string | null) =>
    requestJson<WaterRecord>(`${b(id)}/records`, { method: "POST", body: { units: "L", ...record }, token }),
  meterVolume: (id: string, token: string | null) => requestJson<MeterVolume>(`${b(id)}/meter-volume`, { token }),

  exportReport: (id: string, format: "csv" | "pdf", token: string | null, includeNames = false) =>
    requestBlob(`${b(id)}/export?format=${format}&include_names=${includeNames}`, { token }),
};
