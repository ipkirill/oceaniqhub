import { useLocale } from "../../hooks/useLocale";
import { SettingsShell } from "./SettingsShell";

export function SettingsGeneralPage() {
  const { locale, setLocale, t } = useLocale();

  return (
    <SettingsShell title={t("section.language")} lead={t("section.settings.lead")}>
      <section className="section">
        <div className="lang-switch" role="group" aria-label={t("settings.language")}>
          <button
            type="button"
            className={`btn lang-btn${locale === "ru" ? " active" : ""}`}
            onClick={() => setLocale("ru")}
          >
            {t("lang.ru")}
          </button>
          <button
            type="button"
            className={`btn lang-btn${locale === "en" ? " active" : ""}`}
            onClick={() => setLocale("en")}
          >
            {t("lang.en")}
          </button>
        </div>
      </section>
    </SettingsShell>
  );
}
