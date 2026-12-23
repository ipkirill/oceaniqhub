import { useState } from "react";
import { patchParameters, type TankParameters } from "../../api";
import { useHubContext } from "../../hooks/HubProvider";

export function useParamDraft() {
  const { snap } = useHubContext();
  const [draft, setDraft] = useState<Partial<TankParameters>>({});
  const [saving, setSaving] = useState(false);
  const params = snap?.parameters;

  const field = <K extends keyof TankParameters>(key: K): TankParameters[K] | "" => {
    if (draft[key] !== undefined) return draft[key] as TankParameters[K];
    if (!params) return "" as TankParameters[K];
    return params[key];
  };

  const save = async () => {
    setSaving(true);
    try {
      await patchParameters(draft);
      setDraft({});
    } finally {
      setSaving(false);
    }
  };

  return { draft, setDraft, saving, field, save, ready: !!params };
}
