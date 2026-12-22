import type {
  Building, BuildingSummary, MeterVolume, Plan, Quote, RainfallSeries, SiteRainfall, Task, WaterRecord,
} from "./api/neeruguard";
import type { Replay } from "./lib/replay";
import type { Copy, Locale, PageId } from "./types";

/** Everything the pages read, loaded from the API by App. */
export interface AppData {
  copy: Copy;
  locale: Locale;
  building: Building;
  buildings: BuildingSummary[];
  token: string | null;
  series: RainfallSeries | null;
  /** Automatic rainfall for the building's location; null when it could not be loaded. */
  siteRain: SiteRainfall | null;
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
  /** Show a building that was just created and remember its access code. */
  addBuilding: (id: string, token: string) => void;
  reloadRain: () => Promise<void>;
  refreshQuotes: () => Promise<void>;
  refreshPlans: () => Promise<void>;
  refreshTasks: () => Promise<void>;
  refreshRecords: () => Promise<void>;
}

export type PageProps = { data: AppData; actions: AppActions };
