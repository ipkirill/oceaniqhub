import { useCallback, useEffect, useState } from "react";
import {
  deletePhoto,
  fetchPhotos,
  mockPhoto,
  photoFileUrl,
  uploadPhoto,
  type PhotoEntry,
} from "../api";
import { PageHeader } from "../components/PageHeader";
import { useHubContext } from "../hooks/HubProvider";
import { useLocale } from "../hooks/useLocale";

function fmtWhen(iso: string, locale: string): string {
  try {
    return new Date(iso).toLocaleString(locale === "ru" ? "ru-RU" : "en-GB", {
      hour12: false,
      year: "numeric",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

export function PhotosPage() {
  const { snap } = useHubContext();
  const { locale, t } = useLocale();
  const [photos, setPhotos] = useState<PhotoEntry[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [pickA, setPickA] = useState<string | null>(null);
  const [pickB, setPickB] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setPhotos(await fetchPhotos(60));
    } catch {
      setPhotos([]);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load, snap?.timestamp]);

  if (!snap) {
    return <div className="loading">OceaniqHub</div>;
  }

  const photoA = photos.find((p) => p.id === pickA) ?? null;
  const photoB = photos.find((p) => p.id === pickB) ?? null;

  const selectForCompare = (id: string) => {
    if (pickA === id) {
      setPickA(null);
      return;
    }
    if (pickB === id) {
      setPickB(null);
      return;
    }
    if (!pickA) {
      setPickA(id);
      return;
    }
    if (!pickB) {
      setPickB(id);
      return;
    }
    setPickA(pickB);
    setPickB(id);
  };

  const onUpload = async (file: File | null) => {
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      await uploadPhoto(file, note);
      setNote("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="page">
      <PageHeader title={t("photos.title")} lead={t("photos.lead")} backTo="/" />

      <section className="section">
        <h2>{t("photos.add")}</h2>
        <p className="lead">{t("photos.add.lead")}</p>
        <div className="form-grid">
          <label className="span-2">
            {t("photos.note")}
            <input
              type="text"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder={t("photos.note_ph")}
            />
          </label>
        </div>
        <div className="dev-actions">
          <label className="btn">
            {t("photos.upload")}
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              hidden
              disabled={busy}
              onChange={(e) => {
                const f = e.target.files?.[0] ?? null;
                e.target.value = "";
                void onUpload(f);
              }}
            />
          </label>
          <button
            type="button"
            className="btn"
            disabled={busy}
            onClick={() => {
              setBusy(true);
              setError("");
              void mockPhoto(note)
                .then(async () => {
                  setNote("");
                  await load();
                })
                .catch((err) => setError(err instanceof Error ? err.message : String(err)))
                .finally(() => setBusy(false));
            }}
          >
            {t("photos.mock")}
          </button>
        </div>
        {error ? <p className="form-error">{error}</p> : null}
      </section>

      {(photoA || photoB) && (
        <section className="section">
          <div className="section-head">
            <div>
              <h2>{t("photos.compare")}</h2>
              <p className="lead">{t("photos.compare.lead")}</p>
            </div>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => {
                setPickA(null);
                setPickB(null);
              }}
            >
              {t("photos.compare.clear")}
            </button>
          </div>
          <div className="photo-compare">
            <div className="photo-compare-pane">
              {photoA ? (
                <>
                  <img src={photoFileUrl(photoA.id)} alt={photoA.note || photoA.id} />
                  <p>{fmtWhen(photoA.taken_at, locale)}</p>
                  <p className="hint">{photoA.note || "—"}</p>
                </>
              ) : (
                <div className="ams-empty soft">{t("photos.compare.pick_a")}</div>
              )}
            </div>
            <div className="photo-compare-pane">
              {photoB ? (
                <>
                  <img src={photoFileUrl(photoB.id)} alt={photoB.note || photoB.id} />
                  <p>{fmtWhen(photoB.taken_at, locale)}</p>
                  <p className="hint">{photoB.note || "—"}</p>
                </>
              ) : (
                <div className="ams-empty soft">{t("photos.compare.pick_b")}</div>
              )}
            </div>
          </div>
        </section>
      )}

      <section className="section">
        <h2>{t("photos.gallery")}</h2>
        <p className="lead">{t("photos.gallery.lead")}</p>
        {photos.length === 0 ? (
          <div className="ams-empty soft">{t("photos.empty")}</div>
        ) : (
          <div className="photo-grid">
            {photos.map((p) => {
              const selected = p.id === pickA || p.id === pickB;
              const tag =
                p.id === pickA ? "A" : p.id === pickB ? "B" : null;
              return (
                <article
                  key={p.id}
                  className={`photo-card${selected ? " selected" : ""}`}
                >
                  <button
                    type="button"
                    className="photo-thumb"
                    onClick={() => selectForCompare(p.id)}
                    title={t("photos.select_compare")}
                  >
                    <img src={photoFileUrl(p.id)} alt={p.note || p.id} loading="lazy" />
                    {tag ? <span className="photo-pick-tag">{tag}</span> : null}
                  </button>
                  <div className="photo-meta">
                    <time dateTime={p.taken_at}>{fmtWhen(p.taken_at, locale)}</time>
                    <span className="hint">
                      {p.source === "mock" ? t("photos.source.mock") : t("photos.source.upload")}
                      {p.width && p.height ? ` · ${p.width}×${p.height}` : ""}
                    </span>
                    <p>{p.note || "—"}</p>
                    <button
                      type="button"
                      className="btn btn-sm danger"
                      disabled={busy}
                      onClick={() => {
                        if (!window.confirm(t("photos.confirm_delete"))) return;
                        setBusy(true);
                        void deletePhoto(p.id)
                          .then(async () => {
                            if (pickA === p.id) setPickA(null);
                            if (pickB === p.id) setPickB(null);
                            await load();
                          })
                          .finally(() => setBusy(false));
                      }}
                    >
                      {t("photos.delete")}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
