import { useCallback, useEffect, useState } from "react";
import { fetchLab, resetLab, setLabScenario, type LabState } from "../../api";
import { useAuth } from "../../hooks/AuthProvider";
import { useHubContext } from "../../hooks/HubProvider";
import { useLocale } from "../../hooks/useLocale";
import { SettingsShell } from "./SettingsShell";

export function SettingsLabPage() {
  const { snap } = useHubContext();
  const { t } = useLocale();
  const { canDeveloper, openUnlock } = useAuth();
  const [lab, setLab] = useState<LabState | null>(null);
  const [labBusy, setLabBusy] = useState<string | null>(null);

  const reloadLab = useCallback(() => {
    if (!canDeveloper) {
      setLab(null);
      return;
    }
    void fetchLab()
      .then(setLab)
      .catch(() => setLab(null));
  }, [canDeveloper]);

  useEffect(() => {
    reloadLab();
  }, [reloadLab, snap?.timestamp]);

  if (!canDeveloper) {
    return (
      <SettingsShell title={t("section.lab")} lead={t("section.lab.lead")}>
        <section className="section auth-locked-panel">
          <p>{t("auth.lab_locked")}</p>
          <button type="button" className="btn auth-modal-submit" onClick={() => openUnlock("developer")}>
            {t("auth.unlock")}
          </button>
        </section>
      </SettingsShell>
    );
  }

  return (
    <SettingsShell title={t("section.lab")} lead={t("section.lab.lead")}>
      <section className="section dev-panel settings-lab">
        <div className="lab-toolbar">
          <button
            type="button"
            className="btn"
            disabled={labBusy !== null}
            onClick={() => {
              setLabBusy("reset");
              void resetLab()
                .then(setLab)
                .finally(() => setLabBusy(null));
            }}
          >
            {labBusy === "reset" ? t("lab.resetting") : t("lab.reset_all")}
          </button>
          {lab?.emergency ? <span className="lab-badge danger">{t("lab.emergency_on")}</span> : null}
        </div>
        <ul className="lab-list">
          {(lab?.scenarios ?? []).map((s) => {
            const titleKey = `lab.scenario.${s.id}`;
            const descKey = `lab.scenario.${s.id}.desc`;
            const title = t(titleKey);
            const desc = t(descKey);
            return (
              <li
                key={s.id}
                className={`lab-row${s.active ? " is-active" : ""}`}
                data-priority={s.priority}
              >
                <div className="lab-row-main">
                  <span className={`prio prio-${s.priority.toLowerCase()}`}>{s.priority}</span>
                  <div>
                    <strong>{title === titleKey ? s.label : title}</strong>
                    <p>{desc === descKey ? s.description : desc}</p>
                  </div>
                  <code className="lab-tag">{s.tag}</code>
                </div>
                <button
                  type="button"
                  className="toggle"
                  data-on={s.active ? "true" : "false"}
                  aria-pressed={s.active}
                  disabled={labBusy !== null}
                  aria-label={s.active ? t("lab.turn_off") : t("lab.turn_on")}
                  onClick={() => {
                    setLabBusy(s.id);
                    void setLabScenario(s.id, !s.active)
                      .then(setLab)
                      .finally(() => setLabBusy(null));
                  }}
                />
              </li>
            );
          })}
        </ul>
      </section>
    </SettingsShell>
  );
}
