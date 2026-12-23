import { BrowserRouter, Navigate, Route, Routes, useParams } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { DemoBar } from "./components/DemoBar";
import { AuthProvider } from "./hooks/AuthProvider";
import { HubProvider } from "./hooks/HubProvider";
import { LocaleProvider } from "./hooks/useLocale";
import { AlarmsPage } from "./pages/AlarmsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DevicePage } from "./pages/DevicePage";
import { JournalPage } from "./pages/JournalPage";
import { SettingsPage } from "./pages/SettingsPage";
import { SettingsCloudPage } from "./pages/settings/SettingsCloudPage";
import { SettingsHaPage } from "./pages/settings/SettingsHaPage";
import { SettingsEquipmentPage } from "./pages/settings/SettingsEquipmentPage";
import { SettingsExportPage } from "./pages/settings/SettingsExportPage";
import { SettingsGeneralPage } from "./pages/settings/SettingsGeneralPage";
import { SettingsHostPage } from "./pages/settings/SettingsHostPage";
import { SettingsIdentityPage } from "./pages/settings/SettingsIdentityPage";
import { SettingsLabPage } from "./pages/settings/SettingsLabPage";
import { SettingsProbesPage } from "./pages/settings/SettingsProbesPage";
import { SettingsSetpointsPage } from "./pages/settings/SettingsSetpointsPage";
import { PhotosPage } from "./pages/PhotosPage";
import { TestsPage } from "./pages/TestsPage";
import { WaterChangePage } from "./pages/WaterChangePage";

function RedirectLegacyEquipment() {
  const { deviceId } = useParams();
  return <Navigate to={`/settings/equipment/${deviceId}`} replace />;
}

export default function App() {
  return (
    <LocaleProvider>
      <AuthProvider>
        <HubProvider>
          <BrowserRouter basename={import.meta.env.BASE_URL}>
            {import.meta.env.VITE_DEMO ? <DemoBar /> : null}
            <Routes>
              <Route element={<AppShell />}>
                <Route index element={<DashboardPage />} />
                <Route path="alarms" element={<AlarmsPage />} />
                <Route path="journal" element={<JournalPage />} />
                <Route path="tests" element={<TestsPage />} />
                <Route path="photos" element={<PhotosPage />} />
                <Route path="water-change" element={<WaterChangePage />} />
                <Route path="settings" element={<SettingsPage />} />
                <Route path="settings/general" element={<SettingsGeneralPage />} />
                <Route path="settings/host" element={<SettingsHostPage />} />
                <Route path="settings/cloud" element={<SettingsCloudPage />} />
                <Route path="settings/ha" element={<SettingsHaPage />} />
                <Route path="settings/export" element={<SettingsExportPage />} />
                <Route path="settings/equipment" element={<SettingsEquipmentPage />} />
                <Route path="settings/equipment/:deviceId" element={<DevicePage />} />
                <Route path="settings/identity" element={<SettingsIdentityPage />} />
                <Route path="settings/setpoints" element={<SettingsSetpointsPage />} />
                <Route path="settings/probes" element={<SettingsProbesPage />} />
                <Route path="settings/lab" element={<SettingsLabPage />} />
                <Route path="equipment" element={<Navigate to="/settings/equipment" replace />} />
                <Route path="equipment/:deviceId" element={<RedirectLegacyEquipment />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
            </Routes>
          </BrowserRouter>
        </HubProvider>
      </AuthProvider>
    </LocaleProvider>
  );
}
