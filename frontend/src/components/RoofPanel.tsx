import { lazy, Suspense, useEffect, useState } from "react";
import { api, type Place, type RoofPart } from "../api/neeruguard";
import { errorText } from "../lib/errors";
import { formatNumber } from "../lib/format";
import { outlineSourceKey, type RoofChoice } from "../lib/roof";
import type { PageProps } from "../state";

const RoofMap = lazy(() => import("./RoofMap/RoofMap"));

/** Roof area of the current building: find it on the map, detect it, save it. */
export default function RoofPanel({ data, actions }: PageProps) {
  const { copy, locale, building, token } = data;
  const [saved, setSaved] = useState<RoofPart[]>([]);
  const [choice, setChoice] = useState<RoofChoice | null>(null);
  const [place, setPlace] = useState<Place | null>(null);
  const [round, setRound] = useState(0); // a new map after each save, showing the saved roof
  const [status, setStatus] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let stale = false;
    api.getRoof(building.id).then((roof) => { if (!stale) setSaved(roof?.parts ?? []); }).catch(() => undefined);
    return () => { stale = true; };
  }, [building.id, building.roof_m2]);

  async function save() {
    if (!choice) return;
    setSaving(true);
    setStatus(null);
    try {
      actions.setBuilding(await api.saveRoof(building.id, choice, token, place?.name.slice(0, 200)));
      setChoice(null);
      setRound((n) => n + 1);
      setStatus({ kind: "ok", text: copy.roofSaved });
    } catch (error) {
      setStatus({ kind: "error", text: errorText(error, copy) });
    } finally {
      setSaving(false);
    }
  }

  const sources = [...new Set(saved.map((part) => copy[outlineSourceKey(part.dataset)]))].join(", ");

  return (
    <section aria-labelledby="roof-title" className="panel roof-panel">
      <div className="panel-heading">
        <div>
          <h2 id="roof-title">{copy.roofTitle}</h2>
          <p className="muted">{copy.roofIntro}</p>
        </div>
        <p className="roof-panel__area">
          <strong>{formatNumber(choice ? choice.areaM2 : building.roof_m2, locale, 0)} m²</strong>
          <small>{choice ? copy.roofNotSaved : sources || copy.roofNotDetected}</small>
        </p>
      </div>
      <Suspense fallback={<p className="loading-state">{copy.loading}</p>}>
        <RoofMap
          copy={copy}
          key={round}
          locale={locale}
          onChoice={(next, from) => { setChoice(next); setPlace(from); if (next) setStatus(null); }}
          saved={saved}
          start={building}
        />
      </Suspense>
      <div className="form-actions">
        <button className="button button--primary" disabled={!choice || saving} onClick={save} type="button">
          {saving ? copy.saving : copy.roofUse}
        </button>
        {status && <span aria-live="polite" className={status.kind === "ok" ? "success-message" : "field-error"}>{status.text}</span>}
      </div>
      <p className="field-help">{copy.roofCaveat}</p>
    </section>
  );
}
