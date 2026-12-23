import { NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../hooks/AuthProvider";
import { useLocale } from "../hooks/useLocale";
import { AlarmStrip } from "./AlarmStrip";

export function AppShell() {
  const { t } = useLocale();
  const { pathname } = useLocation();
  const { role, canAdmin, openUnlock, lock } = useAuth();
  const showStrip = pathname !== "/alarms";

  return (
    <>
      <div className="sea-caustics" aria-hidden />
      {showStrip ? (
        <div className="alarm-strip-bar">
          <AlarmStrip />
        </div>
      ) : null}
      <div className="app-shell">
        <nav className="top-nav" aria-label="OceaniqHub">
          <NavLink to="/" end className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}>
            {t("nav.dashboard")}
          </NavLink>
          <NavLink
            to="/alarms"
            className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
          >
            {t("nav.alarms")}
          </NavLink>
          <NavLink
            to="/journal"
            className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
          >
            {t("nav.journal")}
          </NavLink>
          <NavLink
            to="/tests"
            className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
          >
            {t("nav.tests")}
          </NavLink>
          <NavLink
            to="/photos"
            className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
          >
            {t("nav.photos")}
          </NavLink>
          <NavLink
            to="/water-change"
            className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
          >
            {t("nav.wc")}
          </NavLink>
          <NavLink
            to="/settings"
            className={({ isActive }) => `nav-link${isActive ? " active" : ""}`}
          >
            {t("nav.settings")}
          </NavLink>
          {import.meta.env.VITE_DEMO ? null : <div className="nav-auth">
            <span className={`nav-role role-${role}`}>{t(`auth.role.${role}`)}</span>
            {canAdmin ? (
              <button type="button" className="nav-auth-btn" onClick={() => void lock()}>
                {t("auth.lock")}
              </button>
            ) : (
              <button type="button" className="nav-auth-btn" onClick={() => openUnlock("admin")}>
                {t("auth.unlock")}
              </button>
            )}
          </div>}
        </nav>
        <Outlet />
      </div>
    </>
  );
}
