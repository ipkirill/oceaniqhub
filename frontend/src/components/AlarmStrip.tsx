import { AnimatePresence, motion } from "framer-motion";
import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ackAlarm, setHornSilence } from "../api";
import { useAuth } from "../hooks/AuthProvider";
import { useHubContext } from "../hooks/HubProvider";
import { useLocale } from "../hooks/useLocale";
import { alarmBanner, alarmMessage } from "../lib/alarms";

const ROTATE_MS = 4200;

export function AlarmStrip() {
  const { snap } = useHubContext();
  const { t } = useLocale();
  const { canAdmin, openUnlock } = useAuth();
  const [index, setIndex] = useState(0);
  const [acking, setAcking] = useState(false);

  const panel = snap?.alarm_panel;
  const alarms = panel?.alarms ?? [];

  const queue = useMemo(() => {
    const unack = alarms.filter((a) => a.state === "UNACK" || a.state === "CLEARED_UNACK");
    const rest = alarms.filter((a) => a.state !== "UNACK" && a.state !== "CLEARED_UNACK");
    return [...unack, ...rest];
  }, [alarms]);

  const queueKey = queue.map((a) => `${a.tag}:${a.state}`).join("|");

  useEffect(() => {
    setIndex(0);
  }, [queueKey]);

  useEffect(() => {
    if (queue.length <= 1) return;
    const id = window.setInterval(() => {
      setIndex((i) => (i + 1) % queue.length);
    }, ROTATE_MS);
    return () => window.clearInterval(id);
  }, [queue.length, queueKey]);

  if (!panel) return null;

  const sensorLabel = (id: string) => t(`sensor.${id}`);
  const current = queue.length ? queue[index % queue.length] : null;
  const canAck =
    current != null && (current.state === "UNACK" || current.state === "CLEARED_UNACK");
  const needsAttention = panel.banner_level === "alarm" && (panel.horn || !panel.horn_silence);
  const quieted = panel.banner_level === "alarm" && panel.horn_silence;

  const silenceStrip = () => {
    if (!canAdmin) {
      openUnlock("admin");
      return;
    }
    if (panel.unack_count > 0 && !panel.horn_silence) {
      void setHornSilence(true);
    }
  };

  const onAck = async () => {
    if (!current || !canAck || acking) return;
    if (!canAdmin) {
      openUnlock("admin");
      return;
    }
    setAcking(true);
    try {
      await ackAlarm(current.tag);
    } finally {
      setAcking(false);
    }
  };

  return (
    <div
      className={`alarm-strip ${panel.banner_level}${quieted ? " silenced" : ""}${needsAttention ? " clickable" : ""}${current ? "" : " is-idle"}`}
      role="status"
      title={needsAttention ? t("alarms.strip.silence_hint") : undefined}
      onClick={needsAttention ? silenceStrip : undefined}
    >
      <div className="alarm-strip-main">
        <Link
          to="/alarms"
          className="alarm-strip-banner"
          onClick={(e) => {
            if (needsAttention) {
              e.preventDefault();
              silenceStrip();
            }
          }}
        >
          {alarmBanner(t, panel)}
          {panel.horn ? <span className="alarm-strip-horn">{t("alarms.stat.horn")}</span> : null}
          {quieted ? <span className="alarm-strip-silenced">{t("alarms.horn.silenced")}</span> : null}
          {queue.length > 1 ? (
            <span className="alarm-strip-count">
              {(index % queue.length) + 1}/{queue.length}
            </span>
          ) : null}
        </Link>

        <div className={`alarm-strip-stage${current ? "" : " is-empty"}`}>
          <AnimatePresence mode="wait">
            {current ? (
              <motion.div
                key={current.tag}
                className="alarm-strip-line"
                initial={{ opacity: 0, y: 10, filter: "blur(4px)" }}
                animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                exit={{ opacity: 0, y: -10, filter: "blur(4px)" }}
                transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
              >
                <span className={`prio-${current.priority}`}>{t(`alarms.prio.${current.priority}`)}</span>
                <span className="alarm-strip-msg">
                  {alarmMessage(t, sensorLabel, current)}
                </span>
              </motion.div>
            ) : null}
          </AnimatePresence>
          {queue.length > 1 ? (
            <div className="alarm-strip-dots" aria-hidden>
              {queue.map((a, i) => (
                <button
                  key={a.tag}
                  type="button"
                  className={`alarm-dot${i === index % queue.length ? " active" : ""}`}
                  onClick={(e) => {
                    e.stopPropagation();
                    setIndex(i);
                  }}
                  tabIndex={-1}
                />
              ))}
            </div>
          ) : null}
        </div>

        {canAck ? (
          <button
            type="button"
            className="btn btn-sm alarm-strip-ack"
            disabled={acking}
            onClick={(e) => {
              e.stopPropagation();
              void onAck();
            }}
          >
            {t("alarms.btn.ack")}
          </button>
        ) : (
          <Link
            to="/alarms"
            className="alarm-strip-link"
            onClick={(e) => e.stopPropagation()}
          >
            {t("alarms.open_console")}
          </Link>
        )}
      </div>
    </div>
  );
}
