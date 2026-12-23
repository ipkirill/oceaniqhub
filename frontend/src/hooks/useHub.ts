import { useCallback, useEffect, useMemo, useState } from "react";
import {
  fetchHistory,
  wsUrl,
  type SensorHistory,
  type SystemSnapshot,
} from "../api";

export function useHub() {
  const [snap, setSnap] = useState<SystemSnapshot | null>(null);
  const [history, setHistory] = useState<Record<string, SensorHistory["points"]>>({});
  const [connected, setConnected] = useState(false);

  const loadHistory = useCallback(async () => {
    try {
      const rows = await fetchHistory();
      const map: Record<string, SensorHistory["points"]> = {};
      for (const row of rows) map[row.id] = row.points;
      setHistory(map);
    } catch {
      /* ignore while backend warms up */
    }
  }, []);

  useEffect(() => {
    let ws: WebSocket | null = null;
    let alive = true;
    let retry: number | undefined;

    const connect = () => {
      ws = new WebSocket(wsUrl());
      ws.onopen = () => {
        if (!alive) return;
        setConnected(true);
        void loadHistory();
      };
      ws.onclose = () => {
        if (!alive) return;
        setConnected(false);
        retry = window.setTimeout(connect, 2000);
      };
      ws.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);
        if (msg.type === "snapshot") {
          setSnap(msg.data as SystemSnapshot);
          void loadHistory();
        }
      };
    };

    connect();
    return () => {
      alive = false;
      if (retry) window.clearTimeout(retry);
      ws?.close();
    };
  }, [loadHistory]);

  const overall = useMemo(() => {
    if (!snap) return "ok" as const;
    const panel = snap.alarm_panel;
    if (
      snap.mode?.mode === "emergency" ||
      (panel && panel.unack_count > 0) ||
      snap.alarms?.some((a) => a.priority === "E" && a.state !== "NORMAL")
    ) {
      return "crit" as const;
    }
    if ((panel && panel.active_count > 0) || snap.mode?.mode !== "normal") return "warn" as const;
    return "ok" as const;
  }, [snap]);

  return { snap, history, connected, overall };
}
