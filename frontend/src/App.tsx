import { useEffect, useMemo, useState } from "react";
import BranchedMenu from "./components/BranchedMenu/BranchedMenu";
import JellyRadio from "./components/JellyRadio/JellyRadio";
import BuildingPage from "./pages/Building";
import ImpactPage from "./pages/Impact";
import MaintenancePage from "./pages/Maintenance";
import Overview from "./pages/Overview";
import PlanPage from "./pages/Plan";
import { demoBuildings, demoTasks, getDemoWaterData } from "./lib/demo";
import en from "./i18n/en";
import kn from "./i18n/kn";
import type { Building, Copy, ImpactFilter, Locale, MaintenanceTask, PageId, RainSource } from "./types";

const pageCopy: Record<PageId, keyof Copy> = {
  overview: "overview",
  building: "building",
  plan: "plan",
  maintenance: "maintenance",
  impact: "impact",
};

export default function App() {
  const [page, setPage] = useState<PageId>("overview");
  const [locale, setLocale] = useState<Locale>("en");
  const [buildings, setBuildings] = useState<Building[]>(demoBuildings);
  const [selectedBuildingId, setSelectedBuildingId] = useState(demoBuildings[0].id);
  const [tasks, setTasks] = useState<MaintenanceTask[]>(demoTasks);
  const [rainSource, setRainSource] = useState<RainSource>("csv");
  const [impactFilter, setImpactFilter] = useState<ImpactFilter>("sevenDays");
  const building = buildings.find((item) => item.id === selectedBuildingId) ?? demoBuildings[0];
  const waterData = useMemo(() => getDemoWaterData(building), [building]);
  const copy = locale === "kn" ? kn : en;

  useEffect(() => {
    document.documentElement.lang = locale;
    document.title = locale === "kn"
      ? "NeeruGuard | ನೀರಿನ ನಿರ್ವಹಣೆ"
      : "NeeruGuard | Water, well managed";
  }, [locale]);

  function navigate(nextPage: PageId) {
    setPage(nextPage);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function saveBuilding(updatedBuilding: Building) {
    setBuildings((current) =>
      current.map((item) => item.id === updatedBuilding.id ? updatedBuilding : item),
    );
  }

  function renderPage() {
    switch (page) {
      case "overview":
        return <Overview buildingName={building.name} copy={copy} locale={locale} onNavigate={navigate} rainfall={waterData.records} totals={waterData.totals} />;
      case "building":
        return <BuildingPage building={building} buildings={buildings} copy={copy} locale={locale} onSave={saveBuilding} onSelectBuilding={setSelectedBuildingId} />;
      case "plan":
        return <PlanPage building={building} copy={copy} locale={locale} onSourceChange={setRainSource} rainfall={waterData.records} source={rainSource} />;
      case "maintenance":
        return <MaintenancePage copy={copy} locale={locale} onTasksChange={setTasks} tasks={tasks} />;
      case "impact":
        return <ImpactPage copy={copy} filter={impactFilter} locale={locale} onFilterChange={setImpactFilter} rainfall={waterData.records} />;
    }
  }

  return (
    <>
      <a className="skip-link" href="#main-content">{locale === "en" ? "Skip to main content" : "ಮುಖ್ಯ ವಿಷಯಕ್ಕೆ ಹೋಗಿ"}</a>
      <div className="app-shell">
        <aside className="sidebar">
          <a aria-label={copy.overview} className="brand" href="#overview" onClick={(event) => { event.preventDefault(); navigate("overview"); }}>
            <span className="brand-mark" aria-hidden="true"><i /></span>
            <span><strong>neeru<span>guard</span></strong><small>{copy.brandLine}</small></span>
          </a>
          <div className="sidebar-context">
            <span className="context-icon" aria-hidden="true">⌂</span>
            <span><small>{copy.workspace}</small><strong>{building.name}</strong></span>
            <span className="context-chevron" aria-hidden="true">⌄</span>
          </div>
          <BranchedMenu activePage={page} copy={copy} onNavigate={navigate} />
          <div className="sidebar-footer">
            <span className="demo-indicator"><i />{copy.demo}</span>
            <p>{copy.appFooter}</p>
          </div>
        </aside>

        <div className="app-main">
          <header className="topbar">
            <div className="mobile-brand">
              <span className="brand-mark" aria-hidden="true"><i /></span>
              <strong>neeru<span>guard</span></strong>
            </div>
            <div className="topbar-crumb"><span>{copy.workspace}</span><b aria-hidden="true">/</b><strong>{copy[pageCopy[page]]}</strong></div>
            <div className="topbar-actions">
              <span className="topbar-demo"><i />{copy.demo}</span>
              <label className="language-select">
                <span className="sr-only">{copy.language}</span>
                <select aria-label={copy.language} onChange={(event) => setLocale(event.target.value === "kn" ? "kn" : "en")} value={locale}>
                  <option value="en">{copy.english}</option>
                  <option value="kn">{copy.kannada}</option>
                </select>
              </label>
              <span aria-label={copy.workspace} className="profile-avatar">N</span>
            </div>
          </header>

          <main className="page-content" id="main-content" tabIndex={-1}>
            <div className="demo-banner" role="note">
              <span className="demo-banner__icon" aria-hidden="true">i</span>
              <p><strong>{copy.demo}.</strong> {copy.demoNote}</p>
              <span className="demo-banner__water" aria-hidden="true">⌁</span>
            </div>
            {renderPage()}
            <footer className="page-footer">{copy.appFooter}<span>·</span>{copy.demo}</footer>
          </main>
        </div>
      </div>
      <div className="mobile-navigation">
        <JellyRadio<PageId>
          className="mobile-navigation__radio"
          label={copy.mobileNav}
          name="mobile-navigation"
          onChange={navigate}
          options={[
            { value: "overview", label: copy.overview },
            { value: "building", label: copy.building },
            { value: "plan", label: copy.plan },
            { value: "maintenance", label: copy.maintenance },
            { value: "impact", label: copy.impact },
          ]}
          value={page}
        />
      </div>
    </>
  );
}
