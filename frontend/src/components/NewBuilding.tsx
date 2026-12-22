import { lazy, Suspense, useState, type FormEvent } from "react";
import { api, type BuildingType, type Place } from "../api/neeruguard";
import { errorText } from "../lib/errors";
import { formatNumber } from "../lib/format";
import type { RoofChoice } from "../lib/roof";
import type { PageProps } from "../state";

const RoofMap = lazy(() => import("./RoofMap/RoofMap"));
const TYPES: BuildingType[] = ["hostel", "apartment", "school"];

/** Add a building: the map gives its place and roof, the person adds what a map cannot know. */
export default function NewBuilding({ data, actions, onClose }: PageProps & { onClose: () => void }) {
  const { copy, locale, building } = data;
  const [choice, setChoice] = useState<RoofChoice | null>(null);
  const [place, setPlace] = useState<Place | null>(null);
  const [name, setName] = useState("");
  const [type, setType] = useState<BuildingType>("hostel");
  const [occupants, setOccupants] = useState("");
  const [demand, setDemand] = useState("");
  const [tank, setTank] = useState("0");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [accessCode, setAccessCode] = useState<{ id: string; code: string } | null>(null);

  const people = Number(occupants);
  const valid = choice && name.trim() && Number.isInteger(people) && people > 0
    && demand.trim() !== "" && Number(demand) >= 0 && tank.trim() !== "" && Number(tank) >= 0;

  async function create(event: FormEvent) {
    event.preventDefault();
    if (!choice || !valid) return;
    setSaving(true);
    setError("");
    try {
      const created = await api.createBuilding({
        name: name.trim(),
        building_type: type,
        locality: (place?.name ?? `${choice.latitude.toFixed(5)}, ${choice.longitude.toFixed(5)}`).slice(0, 200),
        roof_m2: choice.areaM2,
        existing_tank_l: Number(tank),
        occupants: people,
        demand_l_day: Number(demand),
        latitude: choice.latitude,
        longitude: choice.longitude,
      });
      // The building exists from here on, so its code is shown even if the outline fails to save.
      setAccessCode({ id: created.id, code: created.access_token });
      await api.saveRoof(created.id, choice, created.access_token);
    } catch (err) {
      setError(errorText(err, copy));
    } finally {
      setSaving(false);
    }
  }

  if (accessCode) {
    return (
      <section className="panel new-building" role="status">
        <h2>{copy.newBuildingDone}</h2>
        <p>{copy.newBuildingCode}</p>
        <pre className="command-block">{accessCode.code}</pre>
        {error && <p className="field-error">{error}</p>}
        <button className="button button--primary" disabled={saving} onClick={() => { actions.addBuilding(accessCode.id, accessCode.code); onClose(); }} type="button">{copy.newBuildingOpen}</button>
      </section>
    );
  }

  return (
    <section aria-labelledby="new-building-title" className="panel new-building">
      <div className="panel-heading">
        <div><h2 id="new-building-title">{copy.newBuilding}</h2><p className="muted">{copy.newBuildingIntro}</p></div>
        <button className="button button--quiet button--small" onClick={onClose} type="button">{copy.cancel}</button>
      </div>
      <Suspense fallback={<p className="loading-state">{copy.loading}</p>}>
        <RoofMap copy={copy} locale={locale} onChoice={(next, from) => { setChoice(next); setPlace(from); }} saved={[]} start={building} />
      </Suspense>
      <p className="roof-panel__area roof-panel__area--inline">
        <strong>{choice ? `${formatNumber(choice.areaM2, locale, 0)} m²` : "–"}</strong>
        <small>{choice ? copy.roofArea : copy.roofChooseFirst}</small>
      </p>
      <form className="field-form" noValidate onSubmit={create}>
        <label className="field"><span>{copy.buildingName}</span>
          <input maxLength={200} onChange={(e) => setName(e.target.value)} value={name} />
        </label>
        <label className="field"><span>{copy.buildingTypeLabel}</span>
          <select onChange={(e) => setType(e.target.value as BuildingType)} value={type}>
            {TYPES.map((value) => <option key={value} value={value}>{copy[`type_${value}`]}</option>)}
          </select>
        </label>
        <label className="field"><span>{copy.occupantsLabel}</span>
          <input inputMode="numeric" min="1" onChange={(e) => setOccupants(e.target.value)} type="number" value={occupants} />
        </label>
        <label className="field"><span>{copy.dailyDemand}</span>
          <span className="input-with-unit"><input inputMode="numeric" min="0" onChange={(e) => setDemand(e.target.value)} type="number" value={demand} /><span>{copy.litresPerDay}</span></span>
        </label>
        <label className="field"><span>{copy.existingTank}</span>
          <span className="input-with-unit"><input inputMode="numeric" min="0" onChange={(e) => setTank(e.target.value)} type="number" value={tank} /><span>L</span></span>
        </label>
        <div className="form-actions">
          <button className="button button--primary" disabled={!valid || saving} type="submit">{saving ? copy.saving : copy.newBuildingSave}</button>
          {error && <span aria-live="polite" className="field-error">{error}</span>}
        </div>
      </form>
    </section>
  );
}
