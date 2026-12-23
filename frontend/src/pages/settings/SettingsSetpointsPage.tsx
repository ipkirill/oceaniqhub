import { Link } from "react-router-dom";
import { LabelWithHint } from "../../components/ParamHint";
import { useLocale } from "../../hooks/useLocale";
import { SettingsShell } from "./SettingsShell";
import { useParamDraft } from "./useParamDraft";

export function SettingsSetpointsPage() {
  const { t } = useLocale();
  const { draft, setDraft, saving, field, save } = useParamDraft();

  return (
    <SettingsShell title={t("section.setpoints")} lead={t("section.setpoints.lead")}>
      <section className="section">
        <div className="form-grid">
          <LabelWithHint label={t("field.target_temp")} helpKey="help.field.target_temp">
            <input
              type="number"
              step="0.1"
              value={field("target_temp_c")}
              onChange={(e) => setDraft((d) => ({ ...d, target_temp_c: Number(e.target.value) }))}
            />
          </LabelWithHint>
          <LabelWithHint label={t("field.hysteresis")} helpKey="help.field.hysteresis">
            <input
              type="number"
              step="0.1"
              value={field("temp_hysteresis_c")}
              onChange={(e) =>
                setDraft((d) => ({ ...d, temp_hysteresis_c: Number(e.target.value) }))
              }
            />
          </LabelWithHint>
          <LabelWithHint label={t("field.cooler_above")} helpKey="help.field.cooler_above">
            <input
              type="number"
              step="0.1"
              value={field("cooler_on_above_c")}
              onChange={(e) =>
                setDraft((d) => ({ ...d, cooler_on_above_c: Number(e.target.value) }))
              }
            />
          </LabelWithHint>
          <LabelWithHint label={t("field.target_salinity")} helpKey="help.field.target_salinity">
            <input
              type="number"
              step="0.1"
              value={field("target_salinity_ppt")}
              onChange={(e) =>
                setDraft((d) => ({ ...d, target_salinity_ppt: Number(e.target.value) }))
              }
            />
          </LabelWithHint>
          <LabelWithHint label={t("field.feed_duration")} helpKey="help.field.feed_duration">
            <input
              type="number"
              value={field("feed_duration_min")}
              onChange={(e) =>
                setDraft((d) => ({ ...d, feed_duration_min: Number(e.target.value) }))
              }
            />
          </LabelWithHint>
          <LabelWithHint label={t("field.alk")} helpKey="help.field.alk">
            <input
              type="number"
              step="0.1"
              value={field("alk_dkh") ?? ""}
              onChange={(e) => setDraft((d) => ({ ...d, alk_dkh: Number(e.target.value) }))}
            />
          </LabelWithHint>
          <LabelWithHint label={t("field.ca")} helpKey="help.field.ca">
            <input
              type="number"
              value={field("ca_ppm") ?? ""}
              onChange={(e) => setDraft((d) => ({ ...d, ca_ppm: Number(e.target.value) }))}
            />
          </LabelWithHint>
          <LabelWithHint label={t("field.mg")} helpKey="help.field.mg">
            <input
              type="number"
              value={field("mg_ppm") ?? ""}
              onChange={(e) => setDraft((d) => ({ ...d, mg_ppm: Number(e.target.value) }))}
            />
          </LabelWithHint>
          <LabelWithHint label={t("field.no3")} helpKey="help.field.no3">
            <input
              type="number"
              step="0.1"
              value={field("no3_ppm") ?? ""}
              onChange={(e) => setDraft((d) => ({ ...d, no3_ppm: Number(e.target.value) }))}
            />
          </LabelWithHint>
          <LabelWithHint label={t("field.po4")} helpKey="help.field.po4">
            <input
              type="number"
              step="0.01"
              value={field("po4_ppm") ?? ""}
              onChange={(e) => setDraft((d) => ({ ...d, po4_ppm: Number(e.target.value) }))}
            />
          </LabelWithHint>
          <p className="lead soft">
            <Link to="/tests">{t("tests.history_link")}</Link>
          </p>
          <LabelWithHint label={t("field.last_wc")} helpKey="help.field.last_wc">
            <input
              type="date"
              value={field("last_water_change_on") ?? ""}
              onChange={(e) => setDraft((d) => ({ ...d, last_water_change_on: e.target.value }))}
            />
          </LabelWithHint>
          <LabelWithHint label={t("field.wc_interval")} helpKey="help.field.wc_interval">
            <input
              type="number"
              min={1}
              value={field("water_change_interval_days") ?? ""}
              onChange={(e) =>
                setDraft((d) => ({ ...d, water_change_interval_days: Number(e.target.value) }))
              }
            />
          </LabelWithHint>
          <LabelWithHint label={t("field.wc_pct")} helpKey="help.field.wc_pct">
            <input
              type="number"
              step={0.5}
              min={0.1}
              max={100}
              value={field("last_water_change_pct") ?? ""}
              onChange={(e) =>
                setDraft((d) => ({ ...d, last_water_change_pct: Number(e.target.value) }))
              }
            />
          </LabelWithHint>
          <LabelWithHint label={t("field.salt_g_per_l")} helpKey="help.field.salt_g_per_l">
            <input
              type="number"
              step={0.1}
              min={1}
              value={field("salt_g_per_l") ?? ""}
              onChange={(e) => setDraft((d) => ({ ...d, salt_g_per_l: Number(e.target.value) }))}
            />
          </LabelWithHint>
          <p className="lead soft">
            <Link to="/water-change">{t("wc.planner_link")}</Link>
          </p>
        </div>
        <div className="dev-actions">
          <button
            className="btn"
            disabled={saving || !Object.keys(draft).length}
            onClick={() => void save()}
          >
            {saving ? t("btn.saving") : t("btn.save")}
          </button>
        </div>
      </section>
    </SettingsShell>
  );
}
