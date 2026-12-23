import { Link } from "react-router-dom";
import { PageHeader } from "../components/PageHeader";
import { useAuth } from "../hooks/AuthProvider";
import { useHubContext } from "../hooks/HubProvider";
import { useLocale } from "../hooks/useLocale";

type SettingsItem = {
  to: string;
  titleKey: string;
  leadKey: string;
  meta?: string;
  needsDeveloper?: boolean;
};

export function SettingsPage() {
  const { snap } = useHubContext();
  const { locale, t } = useLocale();
  const { canDeveloper } = useAuth();

  if (!snap) {
    return <div className="loading">OceaniqHub</div>;
  }

  const deviceCount = (snap.devices ?? []).length;
  const items: SettingsItem[] = [
    {
      to: "/settings/general",
      titleKey: "section.language",
      leadKey: "settings.nav.general.lead",
    },
    {
      to: "/settings/host",
      titleKey: "host.section",
      leadKey: "settings.nav.host.lead",
    },
    {
      to: "/settings/cloud",
      titleKey: "cloud.section",
      leadKey: "settings.nav.cloud.lead",
    },
    {
      to: "/settings/ha",
      titleKey: "ha.section",
      leadKey: "settings.nav.ha.lead",
    },
    {
      to: "/settings/export",
      titleKey: "export.section",
      leadKey: "settings.nav.export.lead",
    },
    {
      to: "/settings/equipment",
      titleKey: "settings.equipment_hub",
      leadKey: "settings.nav.equipment.lead",
      meta: t("settings.nav.equipment.meta", { n: String(deviceCount) }),
    },
    {
      to: "/settings/identity",
      titleKey: "section.identity",
      leadKey: "settings.nav.identity.lead",
    },
    {
      to: "/settings/setpoints",
      titleKey: "section.setpoints",
      leadKey: "settings.nav.setpoints.lead",
    },
    {
      to: "/settings/probes",
      titleKey: "section.probes",
      leadKey: "settings.nav.probes.lead",
    },
    {
      to: "/settings/lab",
      titleKey: "section.lab",
      leadKey: "settings.nav.lab.lead",
      needsDeveloper: true,
    },
  ].filter((item) => !item.needsDeveloper || canDeveloper);

  return (
    <div className="page">
      <PageHeader title={t("nav.settings")} lead={t("settings.page.lead")} />

      <section className="section">
        <nav className="settings-index" aria-label={t("nav.settings")}>
          {items.map((item) => (
            <Link key={item.to} to={item.to} className="settings-index-link">
              <strong>{t(item.titleKey)}</strong>
              <span>{t(item.leadKey)}</span>
              {item.meta ? <em>{item.meta}</em> : null}
            </Link>
          ))}
        </nav>
      </section>

      <footer className="footer">
        <span>{t("footer.mqtt")}</span>
        <span>
          {t("footer.updated", {
            time: new Date(snap.timestamp).toLocaleTimeString(locale === "ru" ? "ru-RU" : "en-US"),
          })}
        </span>
      </footer>
    </div>
  );
}
