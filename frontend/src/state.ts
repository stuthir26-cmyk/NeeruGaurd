import type {
  Building, BuildingSummary, MeterVolume, Plan, Quote, RainfallSeries, Task, WaterRecord,
} from "./api/neeruguard";
import type { Replay } from "./lib/replay";
import type { Copy, Locale, PageId, RainSource } from "./types";

/** Everything the pages read, loaded from the API by App. */
export interface AppData {
  copy: Copy;
  locale: Locale;
  building: Building;
  buildings: BuildingSummary[];
  token: string | null;
  series: RainfallSeries | null;
  rainSource: RainSource;
  rainBusy: boolean;
  rainError: string;
  /** Existing tank replayed on the loaded rainfall (client engine, parity-tested with the server). */
  replay: Replay | null;
  quotes: Quote[];
  plans: Plan[];
  tasks: Task[];
  records: WaterRecord[];
  meter: MeterVolume | null;
  /** Message when records could not be read (usually a missing access code). */
  recordsError: string;
}

export interface AppActions {
  navigate: (page: PageId) => void;
  selectBuilding: (id: string) => void;
  setBuilding: (building: Building) => void;
  saveToken: (token: string) => void;
  setRainSource: (source: RainSource) => void;
  loadSample: () => Promise<void>;
  uploadCsv: (file: File) => Promise<void>;
  loadYear: (year: number) => Promise<void>;
  refreshQuotes: () => Promise<void>;
  refreshPlans: () => Promise<void>;
  refreshTasks: () => Promise<void>;
  refreshRecords: () => Promise<void>;
}

export type PageProps = { data: AppData; actions: AppActions };
