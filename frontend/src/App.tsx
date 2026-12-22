import { useState } from "react";
import AppShell from "./components/layout/AppShell";
import DashboardPage from "./features/dashboard/DashboardPage";
import type { PageName } from "./types/navigation";
import "./App.css";
import IdentifyPage from "./identify/IdentifyPage";
import SightingsPage from "./sightings/SightingsPage";
import AlertsPage from "./features/alerts/AlertsPage";
import SpeciesPage from "./features/species/SpeciesPage";

const pageDescriptions: Record<PageName, string> = {
  Overview: "A clear view of the wildlife activity you record.",
  Identify: "Turn a wildlife photo into a structured sighting.",
  Sightings: "Review and manage recorded observations.",
  Alerts: "Keep track of sightings that need attention.",
  Species: "Explore species and conservation status.",
};

function App() {
  const [activePage, setActivePage] = useState<PageName>("Overview");

  return (
    <AppShell
      activePage={activePage}
      description={pageDescriptions[activePage]}
      onNavigate={setActivePage}
    >
      {activePage === "Overview" ? (
  <DashboardPage onNavigate={setActivePage} />
) : activePage === "Identify" ? (
  <IdentifyPage />
  ) : activePage === "Sightings" ? (
  <SightingsPage />
  ) : activePage === "Alerts" ? (
  <AlertsPage />
  ) : activePage === "Species" ? (
  <SpeciesPage />
      ) : null}
    </AppShell>
  );
}

export default App;
