import { useEffect, useMemo, useState } from "react";
import BranchedMenu, { navIcons } from "./components/BranchedMenu/BranchedMenu";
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
        return <Overview building={building} openTasks={tasks.filter((task) => task.status === "due").length} copy={copy} locale={locale} onNavigate={navigate} rainfall={waterData.records} totals={waterData.totals} />;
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

  const openTasks = tasks.filter((task) => task.status === "due").length;
  const navOptions = (["overview", "building", "plan", "maintenance", "impact"] as PageId[])
    .map((value) => ({ value, label: copy[value] }));

  return (
    <>
      <a className="skip-link" href="#main-content">{locale === "en" ? "Skip to main content" : "ಮುಖ್ಯ ವಿಷಯಕ್ಕೆ ಹೋಗಿ"}</a>
      <div className="app-shell">
        <aside className="sidebar">
          <a aria-label={copy.overview} className="brand" href="#overview" onClick={(event) => { event.preventDefault(); navigate("overview"); }}>
            <BrandMark />
            <span className="brand__text"><strong>NeeruGuard</strong><small>{copy.brandLine}</small></span>
          </a>
          <div className="sidebar-context">
            <small>{copy.workspace}</small>
            <strong>{building.name}</strong>
            <span>{building.location}</span>
          </div>
          <BranchedMenu activePage={page} badges={{ maintenance: openTasks }} copy={copy} onNavigate={navigate} />
          <div className="sidebar-footer">
            <span className="demo-indicator"><i aria-hidden="true" />{copy.demo}</span>
            <p>{copy.appFooter}</p>
          </div>
        </aside>

        <div className="app-main">
          <header className="topbar">
            <div className="mobile-brand">
              <BrandMark />
              <strong>NeeruGuard</strong>
            </div>
            <p className="topbar-crumb"><span>{building.name}</span><b aria-hidden="true">/</b><strong>{copy[pageCopy[page]]}</strong></p>
            <div className="topbar-actions">
              <span className="topbar-demo"><i aria-hidden="true" />{copy.demo}</span>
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
            <div className="demo-banner" role="note">
              <p><strong>{copy.demo}.</strong> {copy.demoNote}</p>
            </div>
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

function BrandMark() {
  return (
    <svg aria-hidden="true" className="brand-mark" viewBox="0 0 32 32">
      <path className="brand-mark__drop" d="M16 3c4.5 6 9 10.6 9 16a9 9 0 0 1-18 0c0-5.4 4.5-10 9-16z" />
      <path className="brand-mark__level" d="M8.2 20.5c2.6-1.4 5.2 1.4 7.8 0s5.2-1.4 7.8 0" />
    </svg>
  );
}
