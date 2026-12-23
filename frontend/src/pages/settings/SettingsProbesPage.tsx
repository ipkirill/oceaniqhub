import { useState } from "react";
import { calibrateProbe, patchProbe, type ProbeSnapshot } from "../../api";
import { LabelWithHint } from "../../components/ParamHint";
import { useHubContext } from "../../hooks/HubProvider";
import { useLocale } from "../../hooks/useLocale";
import { SettingsShell } from "./SettingsShell";

export function SettingsProbesPage() {
  const { snap } = useHubContext();
  const { t } = useLocale();
  const [probeDraft, setProbeDraft] = useState<Record<string, Partial<ProbeSnapshot>>>({});
  const [probeBusy, setProbeBusy] = useState<string | null>(null);

  return (
    <SettingsShell title={t("section.probes")} lead={t("section.probes.lead")}>
      <section className="section settings-probes">
        <ul className="probe-list">
          {(snap?.probes ?? []).map((p) => {
            const d = probeDraft[p.id] ?? {};
            const interval = d.interval_days ?? p.interval_days;
            const life = d.expected_life_days ?? p.expected_life_days;
            const installed = d.installed_on !== undefined ? d.installed_on : p.installed_on;
            const notes = d.notes !== undefined ? d.notes : p.notes;
            const statusKey = p.aging ? "aging" : p.cal_status;
            const dirty = Object.keys(d).length > 0;
            return (
              <li key={p.id} className={`probe-row status-${statusKey}`}>
                <div className="probe-row-head">
                  <strong>{t(`probe.${p.id}`)}</strong>
                  <span className={`probe-chip ${statusKey}`}>
                    {t(`probe.status.${statusKey}`)}
                  </span>
                </div>
                <p className="probe-meta">
                  {p.last_calibrated_on
                    ? t("probe.last_cal", {
                        date: p.last_calibrated_on,
                        days: p.days_since_cal ?? 0,
                      })
                    : t("probe.never_cal")}
                  {p.days_installed != null
                    ? ` · ${t("probe.installed_age", {
                        days: p.days_installed,
                        life: p.expected_life_days,
                      })}`
                    : ""}
                </p>
                <div className="form-grid probe-fields">
                  <LabelWithHint label={t("probe.interval")} helpKey="help.probe.interval">
                    <input
                      type="number"
                      value={interval}
                      onChange={(e) =>
                        setProbeDraft((prev) => ({
                          ...prev,
                          [p.id]: { ...prev[p.id], interval_days: Number(e.target.value) },
                        }))
                      }
                    />
                  </LabelWithHint>
                  <LabelWithHint label={t("probe.life")} helpKey="help.probe.life">
                    <input
                      type="number"
                      value={life}
                      onChange={(e) =>
                        setProbeDraft((prev) => ({
                          ...prev,
                          [p.id]: { ...prev[p.id], expected_life_days: Number(e.target.value) },
                        }))
                      }
                    />
                  </LabelWithHint>
                  <LabelWithHint label={t("probe.installed_on")} helpKey="help.probe.installed_on">
                    <input
                      type="date"
                      value={installed ?? ""}
                      onChange={(e) =>
                        setProbeDraft((prev) => ({
                          ...prev,
                          [p.id]: { ...prev[p.id], installed_on: e.target.value || null },
                        }))
                      }
                    />
                  </LabelWithHint>
                  <LabelWithHint
                    className="span-2"
                    label={t("probe.notes")}
                    helpKey="help.probe.notes"
                  >
                    <input
                      type="text"
                      value={notes}
                      onChange={(e) =>
                        setProbeDraft((prev) => ({
                          ...prev,
                          [p.id]: { ...prev[p.id], notes: e.target.value },
                        }))
                      }
                    />
                  </LabelWithHint>
                </div>
                <div className="dev-actions">
                  <button
                    type="button"
                    className="btn"
                    disabled={probeBusy !== null}
                    onClick={() => {
                      setProbeBusy(p.id);
                      void calibrateProbe(p.id)
                        .then(() =>
                          setProbeDraft((prev) => {
                            const next = { ...prev };
                            delete next[p.id];
                            return next;
                          }),
                        )
                        .finally(() => setProbeBusy(null));
                    }}
                  >
                    {probeBusy === p.id ? t("probe.calibrating") : t("probe.mark_calibrated")}
                  </button>
                  <button
                    type="button"
                    className="btn"
                    disabled={probeBusy !== null || !dirty}
                    onClick={() => {
                      setProbeBusy(p.id);
                      const patch = { ...probeDraft[p.id] };
                      void patchProbe(p.id, patch)
                        .then(() =>
                          setProbeDraft((prev) => {
                            const next = { ...prev };
                            delete next[p.id];
                            return next;
                          }),
                        )
                        .finally(() => setProbeBusy(null));
                    }}
                  >
                    {t("probe.save")}
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      </section>
    </SettingsShell>
  );
}
