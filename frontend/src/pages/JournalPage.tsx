import { useMemo, useState } from "react";
import { PageHeader } from "../components/PageHeader";
import { useHubContext } from "../hooks/HubProvider";
import { useLocale } from "../hooks/useLocale";
import type { JournalCategory, JournalEvent } from "../api";

const FILTERS: Array<"all" | JournalCategory> = [
  "all",
  "mode",
  "equipment",
  "safety",
  "parameters",
  "system",
];

function fmtTs(iso: string, locale: string): string {
  try {
    return new Date(iso).toLocaleString(locale === "ru" ? "ru-RU" : "en-GB", {
      hour12: false,
    });
  } catch {
    return iso;
  }
}

function eventText(
  t: (key: string, params?: Record<string, string | number>) => string,
  e: JournalEvent,
): string {
  const params: Record<string, string | number> = {};
  for (const [k, v] of Object.entries(e.params ?? {})) {
    if (typeof v === "string" || typeof v === "number") params[k] = v;
  }
  const key = `journal.event.${e.code}`;
  const translated = t(key, params);
  return translated === key ? e.message || e.code : translated;
}

export function JournalPage() {
  const { snap } = useHubContext();
  const { locale, t } = useLocale();
  const [filter, setFilter] = useState<"all" | JournalCategory>("all");

  const events = useMemo(() => {
    const rows = snap?.journal ?? [];
    if (filter === "all") return rows;
    return rows.filter((e) => e.category === filter);
  }, [snap?.journal, filter]);

  if (!snap) {
    return <div className="loading">OceaniqHub</div>;
  }

  return (
    <div className="page">
      <PageHeader
        title={t("journal.page.title")}
        lead={t("journal.page.lead")}
        badge={t("journal.pill")}
        backTo="/"
      />

      <section className="section">
        <div className="journal-filters" role="tablist" aria-label={t("journal.filter")}>
          {FILTERS.map((f) => (
            <button
              key={f}
              type="button"
              role="tab"
              aria-selected={filter === f}
              className={`filter-chip${filter === f ? " active" : ""}`}
              onClick={() => setFilter(f)}
            >
              {t(`journal.filter.${f}`)}
            </button>
          ))}
        </div>

        <div className="journal-list">
          {events.length === 0 ? (
            <div className="ams-empty soft">{t("journal.empty")}</div>
          ) : (
            events.map((e) => (
              <article key={e.id} className={`journal-item sev-${e.severity}`}>
                <time dateTime={e.ts}>{fmtTs(e.ts, locale)}</time>
                <span className={`journal-cat cat-${e.category}`}>
                  {t(`journal.filter.${e.category}`)}
                </span>
                <span className={`journal-sev ${e.severity}`}>{e.severity}</span>
                <p>{eventText(t, e)}</p>
              </article>
            ))
          )}
        </div>
      </section>
    </div>
  );
}
