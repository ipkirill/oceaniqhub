import { LabelWithHint } from "../../components/ParamHint";
import { useLocale } from "../../hooks/useLocale";
import { SettingsShell } from "./SettingsShell";
import { useParamDraft } from "./useParamDraft";

export function SettingsIdentityPage() {
  const { t } = useLocale();
  const { draft, setDraft, saving, field, save } = useParamDraft();

  return (
    <SettingsShell title={t("section.identity")} lead={t("section.identity.lead")}>
      <section className="section">
        <div className="identity-form">
          <LabelWithHint label={t("field.hero_title")} helpKey="help.field.hero_title">
            <input
              type="text"
              value={field("hero_title")}
              onChange={(e) => setDraft((d) => ({ ...d, hero_title: e.target.value }))}
            />
          </LabelWithHint>
          <LabelWithHint label={t("field.tank_volume")} helpKey="help.field.tank_volume">
            <input
              type="number"
              min={1}
              value={field("tank_volume_l")}
              onChange={(e) => setDraft((d) => ({ ...d, tank_volume_l: Number(e.target.value) }))}
            />
          </LabelWithHint>
          <LabelWithHint
            className="span-2"
            label={t("field.aquarium_description")}
            helpKey="help.field.aquarium_description"
          >
            <textarea
              rows={3}
              value={field("aquarium_description")}
              onChange={(e) =>
                setDraft((d) => ({ ...d, aquarium_description: e.target.value }))
              }
            />
          </LabelWithHint>
          <LabelWithHint
            className="span-2"
            label={t("field.system_description")}
            helpKey="help.field.system_description"
          >
            <textarea
              rows={3}
              value={field("system_description")}
              onChange={(e) => setDraft((d) => ({ ...d, system_description: e.target.value }))}
            />
          </LabelWithHint>
        </div>
        <div className="dev-actions">
          <button
            className="btn"
            disabled={
              saving ||
              !["hero_title", "aquarium_description", "system_description", "tank_volume_l"].some(
                (k) => k in draft,
              )
            }
            onClick={() => void save()}
          >
            {saving ? t("btn.saving") : t("btn.save_identity")}
          </button>
        </div>
      </section>
    </SettingsShell>
  );
}
