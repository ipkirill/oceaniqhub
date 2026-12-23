import { useState } from "react";
import { downloadExport, type ExportKind } from "../../api";
import { useAuth } from "../../hooks/AuthProvider";
import { useLocale } from "../../hooks/useLocale";
import { SettingsShell } from "./SettingsShell";

type Row = {
  kind: ExportKind;
  titleKey: string;
  leadKey: string;
};

const ROWS: Row[] = [
  {
    kind: "backup",
    titleKey: "export.json",
    leadKey: "export.json.lead",
  },
  {
    kind: "tests",
    titleKey: "export.tests",
    leadKey: "export.tests.lead",
  },
  {
    kind: "alarms",
    titleKey: "export.alarms",
    leadKey: "export.alarms.lead",
  },
  {
    kind: "journal",
    titleKey: "export.journal",
    leadKey: "export.journal.lead",
  },
];

export function SettingsExportPage() {
  const { t } = useLocale();
  const { canAdmin, openUnlock } = useAuth();
  const [busy, setBusy] = useState<ExportKind | null>(null);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");

  const run = async (kind: ExportKind) => {
    if (!canAdmin) {
      openUnlock();
      return;
    }
    setBusy(kind);
    setError("");
    setDone("");
    try {
      await downloadExport(kind);
      setDone(kind);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  };

  return (
    <SettingsShell title={t("export.section")} lead={t("export.section.lead")}>
      <section className="section">
        <p className="hint">{t("export.note")}</p>
        {error ? <div className="ams-empty soft">{error}</div> : null}
        {done ? (
          <div className="ams-empty soft">{t("export.done", { kind: t(`export.${done === "backup" ? "json" : done}`) })}</div>
        ) : null}
        <div className="settings-index" role="list">
          {ROWS.map((row) => (
            <div key={row.kind} className="settings-index-link" role="listitem">
              <strong>{t(row.titleKey)}</strong>
              <span>{t(row.leadKey)}</span>
              <button
                type="button"
                className="btn btn-sm"
                disabled={busy !== null}
                onClick={() => void run(row.kind)}
              >
                {busy === row.kind ? t("export.downloading") : t("export.download")}
              </button>
            </div>
          ))}
        </div>
      </section>
    </SettingsShell>
  );
}
