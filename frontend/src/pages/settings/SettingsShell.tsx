import type { ReactNode } from "react";
import { PageHeader } from "../../components/PageHeader";
import { useHubContext } from "../../hooks/HubProvider";
import { useLocale } from "../../hooks/useLocale";

type Props = {
  title: string;
  lead?: string;
  children: ReactNode;
};

/** Shared chrome for Settings sub-pages. */
export function SettingsShell({ title, lead, children }: Props) {
  const { snap } = useHubContext();
  const { locale, t } = useLocale();

  if (!snap) {
    return <div className="loading">OceaniqHub</div>;
  }

  return (
    <div className="page">
      <PageHeader
        title={title}
        lead={lead}
        backTo="/settings"
        backLabel={t("settings.back")}
      />

      {children}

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
