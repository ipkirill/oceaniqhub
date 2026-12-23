import { PageHeader } from "../components/PageHeader";
import { ackAlarm, ackAllAlarms, setHornSilence, type AlarmRecord } from "../api";
import { useAuth } from "../hooks/AuthProvider";
import { useHubContext } from "../hooks/HubProvider";
import { useLocale } from "../hooks/useLocale";
import { alarmBanner, alarmMessage } from "../lib/alarms";

function fmtTs(iso: string, locale: string): string {
  try {
    return new Date(iso).toLocaleString(locale === "ru" ? "ru-RU" : "en-GB", {
      hour12: false,
    });
  } catch {
    return iso;
  }
}

export function AlarmsPage() {
  const { snap } = useHubContext();
  const { locale, t } = useLocale();
  const { canAdmin, openUnlock } = useAuth();

  if (!snap) {
    return <div className="loading">OceaniqHub</div>;
  }

  const panel = snap.alarm_panel;
  const sensorLabel = (id: string) => t(`sensor.${id}`);
  const msg = (a: AlarmRecord) => alarmMessage(t, sensorLabel, a);
  const needAdmin = (fn: () => void) => {
    if (!canAdmin) {
      openUnlock("admin");
      return;
    }
    fn();
  };

  return (
    <div className="page">
      <PageHeader
        title={t("alarms.page.title")}
        lead={t("alarms.page.lead")}
        backTo="/"
      />

      <section className="section alarms-console">
        <div className={`ams-banner ${panel.banner_level}`} role="status">
          {alarmBanner(t, panel)}
        </div>

        <div className="ams-toolbar">
          <div className="ams-stats">
            <span>
              {t("alarms.stat.unack")}:{" "}
              <b className={panel.unack_count ? "bad" : "ok"}>{panel.unack_count}</b>
            </span>
            <span>
              {t("alarms.stat.active")}:{" "}
              <b className={panel.active_count ? "bad" : "ok"}>{panel.active_count}</b>
            </span>
            <span>
              {t("alarms.stat.horn")}:{" "}
              <b className={panel.horn ? "horn" : "ok"}>
                {panel.horn ? t("alarms.horn.on") : t("alarms.horn.off")}
              </b>
            </span>
            {panel.horn_silence ? (
              <span>
                <b className="horn">{t("alarms.horn.silenced")}</b>
              </span>
            ) : null}
          </div>

          <div className="ams-actions">
            <button
              type="button"
              className="btn btn-touch"
              disabled={panel.unack_count === 0}
              onClick={() => needAdmin(() => void ackAllAlarms())}
            >
              {t("alarms.btn.ack_all")}
            </button>
            <button
              type="button"
              className="btn btn-touch"
              disabled={!panel.horn && !panel.horn_silence}
              onClick={() => needAdmin(() => void setHornSilence(!panel.horn_silence))}
            >
              {panel.horn_silence ? t("alarms.btn.horn_restore") : t("alarms.btn.horn_silence")}
            </button>
          </div>
        </div>

        <div className="ams-table-wrap">
          {panel.alarms.length === 0 ? (
            <div className="ams-empty">{t("alarms.empty")}</div>
          ) : (
            <table className="ams-table">
              <thead>
                <tr>
                  <th>{t("alarms.col.prio")}</th>
                  <th>{t("alarms.col.state")}</th>
                  <th>{t("alarms.col.tag")}</th>
                  <th>{t("alarms.col.message")}</th>
                  <th>{t("alarms.col.raised")}</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {panel.alarms.map((a) => (
                  <tr key={a.tag} className={a.state.toLowerCase()}>
                    <td className={`prio-${a.priority}`}>{t(`alarms.prio.${a.priority}`)}</td>
                    <td>{t(`alarms.state.${a.state}`)}</td>
                    <td className="ams-tag">{a.tag}</td>
                    <td>{msg(a)}</td>
                    <td className="ams-ts">{fmtTs(a.raised_at, locale)}</td>
                    <td>
                      {(a.state === "UNACK" || a.state === "CLEARED_UNACK") && (
                        <button
                          type="button"
                          className="btn btn-touch"
                          onClick={() => needAdmin(() => void ackAlarm(a.tag))}
                        >
                          {t("alarms.btn.ack")}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <p className="ams-legend">{t("alarms.legend")}</p>
      </section>

      <section className="section">
        <h2>{t("alarms.history.title")}</h2>
        <p className="lead">{t("alarms.history.lead")}</p>
        <div className="ams-history">
          {panel.history.length === 0 ? (
            <div className="ams-empty soft">{t("alarms.history.empty")}</div>
          ) : (
            <table className="ams-table ams-history-table">
              <thead>
                <tr>
                  <th>{t("alarms.col.time")}</th>
                  <th>{t("alarms.col.action")}</th>
                  <th>{t("alarms.col.prio")}</th>
                  <th>{t("alarms.col.tag")}</th>
                  <th>{t("alarms.col.detail")}</th>
                </tr>
              </thead>
              <tbody>
                {panel.history.map((h, i) => (
                  <tr key={`${h.ts}-${h.tag}-${h.action}-${i}`}>
                    <td className="ams-ts">{fmtTs(h.ts, locale)}</td>
                    <td>{t(`alarms.action.${h.action}`)}</td>
                    <td className={`prio-${h.priority}`}>{t(`alarms.prio.${h.priority}`)}</td>
                    <td className="ams-tag">{h.tag}</td>
                    <td>{h.detail}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </section>
    </div>
  );
}
