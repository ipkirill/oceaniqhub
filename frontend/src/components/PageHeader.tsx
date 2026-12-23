import { motion } from "framer-motion";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { useHubContext } from "../hooks/HubProvider";
import { useLocale } from "../hooks/useLocale";

type Props = {
  title: string;
  lead?: string;
  /** Extra status pill (AMS, journal, due, …) */
  badge?: string;
  badgeWarn?: boolean;
  backTo?: string;
  backLabel?: string;
  actions?: ReactNode;
  children?: ReactNode;
};

/** Compact page chrome: logo + title + status — same language as dashboard. */
export function PageHeader({
  title,
  lead,
  badge,
  badgeWarn,
  backTo,
  backLabel,
  actions,
  children,
}: Props) {
  const { snap, connected, overall } = useHubContext();
  const { t } = useLocale();

  if (!snap) {
    return <div className="loading">OceaniqHub</div>;
  }

  return (
    <motion.header
      className="page-chrome"
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
    >
      <div className="page-identity">
        <img
          className="page-logo"
          src={`${import.meta.env.BASE_URL}oceaniq-mark.png`}
          alt=""
          width={36}
          height={36}
          decoding="async"
        />
        <div className="page-identity-text">
          <strong>{title}</strong>
          {lead ? <span>{lead}</span> : null}
        </div>
        <div className="page-identity-status">
          <span className="pill">
            <span className={`dot ${overall}`} />
            <strong>{t(`status.${overall}`)}</strong>
          </span>
          <span className="pill">
            {t("pill.live")}{" "}
            <strong>{connected ? t("pill.connected") : t("pill.reconnecting")}</strong>
          </span>
          {badge ? (
            <span className={`pill${badgeWarn ? " warn" : ""}`}>{badge}</span>
          ) : null}
        </div>
        {backTo ? (
          <Link to={backTo} className="nav-link page-back">
            {backLabel ?? t("nav.dashboard")}
          </Link>
        ) : null}
        {actions}
      </div>
      {children}
    </motion.header>
  );
}
