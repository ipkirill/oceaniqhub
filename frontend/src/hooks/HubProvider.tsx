import { createContext, useContext, type ReactNode } from "react";
import { useHub } from "../hooks/useHub";
import type { SensorHistory, SystemSnapshot } from "../api";

type HubContextValue = {
  snap: SystemSnapshot | null;
  history: Record<string, SensorHistory["points"]>;
  connected: boolean;
  overall: "ok" | "warn" | "crit";
};

const HubContext = createContext<HubContextValue | null>(null);

export function HubProvider({ children }: { children: ReactNode }) {
  const hub = useHub();
  return <HubContext.Provider value={hub}>{children}</HubContext.Provider>;
}

export function useHubContext() {
  const ctx = useContext(HubContext);
  if (!ctx) throw new Error("useHubContext must be used within HubProvider");
  return ctx;
}
