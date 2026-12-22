import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import BranchedMenu, { navIcons } from "./components/BranchedMenu/BranchedMenu";
import JellyRadio from "./components/JellyRadio/JellyRadio";
import BuildingPage from "./pages/Building";
import ImpactPage from "./pages/Impact";
import MaintenancePage from "./pages/Maintenance";
import Overview from "./pages/Overview";
import PlanPage from "./pages/Plan";
import { api } from "./api/neeruguard";
import type {
  Building, BuildingSummary, MeterVolume, Plan, Quote, RainfallSeries, SiteRainfall, Task, WaterRecord,
} from "./api/neeruguard";
import { errorText } from "./lib/errors";
import { localReplay } from "./lib/replay";
import { getToken, setToken } from "./lib/tokens";
import en from "./i18n/en";
import kn from "./i18n/kn";
import type { AppActions, AppData } from "./state";
import type { Locale, PageId } from "./types";

const SELECTED_KEY = "neeruguard.building";
const DEFAULT_BUILDING = "kengeri-hostel-a";
const SAMPLE_CSV_URL = `${import.meta.env.BASE_URL}sample_rainfall_2024.csv`;

type LoadState = "loading" | "ready" | "offline" | "empty";

export default function App() {
  const [page, setPage] = useState<PageId>("overview");
  const [locale, setLocale] = useState<Locale>(() => (localStorage.getItem("neeruguard.locale") === "kn" ? "kn" : "en"));
  const copy = locale === "kn" ? kn : en;

  const [loadState, setLoadState] = useState<LoadState>("loading");
  const [loadError, setLoadError] = useState("");
  const [buildings, setBuildings] = useState<BuildingSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string>(() => localStorage.getItem(SELECTED_KEY) ?? DEFAULT_BUILDING);
  const [building, setBuilding] = useState<Building | null>(null);
  const [token, setTokenState] = useState<string | null>(null);

  const [series, setSeries] = useState<RainfallSeries | null>(null);
  const [siteRain, setSiteRain] = useState<SiteRainfall | null>(null);
  const [rainBusy, setRainBusy] = useState(false);
  const [rainError, setRainError] = useState("");

  const [quotes, setQuotes] = useState<Quote[]>([]);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [records, setRecords] = useState<WaterRecord[]>([]);
  const [meter, setMeter] = useState<MeterVolume | null>(null);
  const [recordsError, setRecordsError] = useState("");
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    document.documentElement.lang = locale;
    document.title = locale === "kn" ? "NeeruGuard | ನೀರಿನ ನಿರ್ವಹಣೆ" : "NeeruGuard | Water, well managed";
    localStorage.setItem("neeruguard.locale", locale);
  }, [locale]);

  // 1. Building list, then the selected building's profile.
  useEffect(() => {
    let cancelled = false;
    setLoadState("loading");
    api.listBuildings()
      .then(async (list) => {
        if (cancelled) return;
        setBuildings(list);
        if (list.length === 0) {
          setLoadState("empty");
          return;
        }
        const id = list.some((b) => b.id === selectedId)
          ? selectedId
          : (list.find((b) => b.id === DEFAULT_BUILDING) ?? list[0]).id;
        const profile = await api.getBuilding(id);
        if (cancelled) return;
        setSelectedId(id);
        setBuilding(profile);
        setTokenState(getToken(id));
        setLoadState("ready");
      })
      .catch((error) => {
        if (cancelled) return;
        setLoadError(errorText(error, copy));
        setLoadState("offline");
      });
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId, reloadKey]);

  const buildingId = building?.id ?? null;

  const refreshQuotes = useCallback(async () => {
    if (buildingId) setQuotes(await api.listQuotes(buildingId));
  }, [buildingId]);
  const refreshPlans = useCallback(async () => {
    if (buildingId) setPlans(await api.listPlans(buildingId));
  }, [buildingId]);
  const refreshTasks = useCallback(async () => {
    if (buildingId) setTasks(await api.listTasks(buildingId));
  }, [buildingId]);
  const refreshRecords = useCallback(async () => {
    if (!buildingId) return;
    try {
      const [recs, vol] = await Promise.all([api.listRecords(buildingId, token), api.meterVolume(buildingId, token)]);
      setRecords(recs);
      setMeter(vol);
      setRecordsError("");
    } catch (error) {
      setRecords([]);
      setMeter(null);
      setRecordsError(errorText(error, copy));
    }
  }, [buildingId, token, copy]);

  // 2. Per-building data.
  useEffect(() => {
    if (!buildingId) return;
    setQuotes([]); setPlans([]); setTasks([]); setRecords([]); setMeter(null);
    Promise.all([refreshQuotes(), refreshPlans(), refreshTasks()]).catch(() => undefined);
  }, [buildingId, refreshQuotes, refreshPlans, refreshTasks]);
  useEffect(() => {
    refreshRecords().catch(() => undefined);
  }, [refreshRecords]);

  // 3. Rainfall for the building's own location. If it cannot be loaded, the bundled
  // sample year keeps the pages working, and is labelled as a sample.
  const latitude = building?.latitude;
  const longitude = building?.longitude;
  const rainRequest = useRef(0);
  const reloadRain = useCallback(async () => {
    if (latitude === undefined || longitude === undefined) return;
    const mine = ++rainRequest.current;
    setRainBusy(true);
    setRainError("");
    // Never show, or save a plan with, another place's rainfall while this one loads.
    setSiteRain(null);
    setSeries(null);
    try {
      const rain = await api.siteRainfall(latitude, longitude);
      if (mine !== rainRequest.current) return;
      setSiteRain(rain);
      setSeries(rain.latest_year);
    } catch (error) {
      if (mine !== rainRequest.current) return;
      setRainError(errorText(error, copy));
      setSiteRain(null);
      try {
        const res = await fetch(SAMPLE_CSV_URL);
        const sample = await api.uploadRainfall(await res.blob(), "sample_rainfall_2024.csv");
        if (mine === rainRequest.current) setSeries({ ...sample, source: "synthetic_sample" });
      } catch {
        if (mine === rainRequest.current) setSeries(null);
      }
    } finally {
      if (mine === rainRequest.current) setRainBusy(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [latitude, longitude]);
  useEffect(() => {
    reloadRain().catch(() => undefined);
  }, [reloadRain]);

  const replay = useMemo(() => {
    if (!building || !series || series.days.length === 0) return null;
    try {
      return localReplay({
        roof_m2: building.roof_m2,
        factor: building.factor,
        demand_l_day: building.demand_l_day,
        capacity_l: building.existing_tank_l,
        rainfall: series.days,
      });
    } catch {
      return null;
    }
  }, [building, series]);

  function navigate(nextPage: PageId) {
    setPage(nextPage);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  const actions: AppActions = {
    navigate,
    selectBuilding: (id) => {
      localStorage.setItem(SELECTED_KEY, id);
      setSelectedId(id);
    },
    setBuilding: (updated) => {
      setBuilding(updated);
      setBuildings((list) => list.map((b) => (b.id === updated.id ? { ...b, ...updated } : b)));
    },
    saveToken: (value) => {
      if (!buildingId) return;
      setToken(buildingId, value);
      setTokenState(getToken(buildingId));
    },
    addBuilding: (id, newToken) => {
      setToken(id, newToken);
      localStorage.setItem(SELECTED_KEY, id);
      setSelectedId(id);
    },
    reloadRain,
    refreshQuotes,
    refreshPlans,
    refreshTasks,
    refreshRecords,
  };

  const openTasks = tasks.filter((task) => task.status !== "done").length;
  const navOptions = (["overview", "building", "plan", "maintenance", "impact"] as PageId[])
    .map((value) => ({ value, label: copy[value] }));

  function renderPage() {
    if (loadState === "loading") {
      return <p className="loading-state" role="status">{copy.loading}</p>;
    }
    if (loadState === "offline") {
      return (
        <section className="panel offline-panel" role="alert">
          <h1>{copy.offlineTitle}</h1>
          <p>{copy.offlineText}</p>
          <pre className="command-block">cd backend{"\n"}python seed.py{"\n"}uvicorn app.main:app --reload --port 8000</pre>
          {loadError && <p className="field-help">{loadError}</p>}
          <button className="button button--primary" onClick={() => setReloadKey((k) => k + 1)} type="button">{copy.retry}</button>
        </section>
      );
    }
    if (loadState === "empty" || !building) {
      return (
        <section className="panel offline-panel" role="alert">
          <h1>{copy.noBuildingsTitle}</h1>
          <p>{copy.noBuildingsText}</p>
          <pre className="command-block">cd backend{"\n"}python seed.py</pre>
          <button className="button button--primary" onClick={() => setReloadKey((k) => k + 1)} type="button">{copy.retry}</button>
        </section>
      );
    }
    const data: AppData = {
      copy, locale, building, buildings, token, series, siteRain, rainBusy, rainError,
      replay, quotes, plans, tasks, records, meter, recordsError,
    };
    switch (page) {
      case "overview": return <Overview actions={actions} data={data} />;
      case "building": return <BuildingPage actions={actions} data={data} key={building.id} />;
      case "plan": return <PlanPage actions={actions} data={data} key={building.id} />;
      case "maintenance": return <MaintenancePage actions={actions} data={data} key={building.id} />;
      case "impact": return <ImpactPage actions={actions} data={data} key={building.id} />;
    }
  }

  return (
    <>
      <a className="skip-link" href="#main-content">{copy.skipLink}</a>
      <div className="app-shell">
        <aside className="sidebar">
          <a aria-label={copy.overview} className="brand" href="#overview" onClick={(event) => { event.preventDefault(); navigate("overview"); }}>
            <BrandMark />
            <span className="brand__text"><strong>NeeruGuard</strong><small>{copy.brandLine}</small></span>
          </a>
          <div className="sidebar-context">
            <small>{copy.workspace}</small>
            <strong>{building?.name ?? "—"}</strong>
            <span>{building?.locality ?? ""}</span>
          </div>
          <BranchedMenu activePage={page} badges={{ maintenance: openTasks }} copy={copy} onNavigate={navigate} />
          <div className="sidebar-footer">
            <ConnectionIndicator copy={copy} state={loadState} synthetic={building?.is_synthetic ?? false} />
            <p>{copy.appFooter}</p>
          </div>
        </aside>

        <div className="app-main">
          <header className="topbar">
            <div className="mobile-brand">
              <BrandMark />
              <strong>NeeruGuard</strong>
            </div>
            <p className="topbar-crumb"><span>{building?.name ?? "NeeruGuard"}</span><b aria-hidden="true">/</b><strong>{copy[page]}</strong></p>
            <div className="topbar-actions">
              <span className="topbar-demo"><ConnectionIndicator copy={copy} state={loadState} synthetic={building?.is_synthetic ?? false} /></span>
              <JellyRadio<Locale>
                className="language-radio"
                hideLabel
                label={copy.language}
                name="language"
                onChange={setLocale}
                options={[
                  { value: "en", label: "EN" },
                  { value: "kn", label: copy.kannada },
                ]}
                size="sm"
                value={locale}
              />
            </div>
          </header>

          <main className="page-content" id="main-content" tabIndex={-1}>
            {loadState === "ready" && building?.is_synthetic && (
              <div className="demo-banner" role="note">
                <p><strong>{copy.syntheticTitle}.</strong> {copy.syntheticNote}</p>
              </div>
            )}
            {renderPage()}
          </main>
        </div>
      </div>
      <div className="mobile-navigation">
        <JellyRadio<PageId>
          className="mobile-navigation__radio"
          hideLabel
          label={copy.mobileNav}
          name="mobile-navigation"
          onChange={navigate}
          options={navOptions}
          renderPrefix={(value) => (
            <svg aria-hidden="true" className="nav-icon" viewBox="0 0 20 20"><path d={navIcons[value]} /></svg>
          )}
          size="lg"
          value={page}
        />
      </div>
    </>
  );
}

function ConnectionIndicator({ copy, state, synthetic }: { copy: AppData["copy"]; state: LoadState; synthetic: boolean }) {
  if (state === "offline") return <span className="demo-indicator demo-indicator--offline"><i aria-hidden="true" />{copy.offlineShort}</span>;
  if (state === "loading") return <span className="demo-indicator"><i aria-hidden="true" />{copy.loading}</span>;
  return (
    <span className={`demo-indicator demo-indicator--live${synthetic ? " demo-indicator--synthetic" : ""}`}>
      <i aria-hidden="true" />{synthetic ? copy.liveSynthetic : copy.live}
    </span>
  );
}

function BrandMark() {
  return (
    <svg aria-hidden="true" className="brand-mark" viewBox="0 0 32 32">
      <path className="brand-mark__drop" d="M16 3c4.5 6 9 10.6 9 16a9 9 0 0 1-18 0c0-5.4 4.5-10 9-16z" />
      <path className="brand-mark__level" d="M8.2 20.5c2.6-1.4 5.2 1.4 7.8 0s5.2-1.4 7.8 0" />
    </svg>
  );
}
