import { useState, type FormEvent } from "react";
import NewBuilding from "../components/NewBuilding";
import PageHeading from "../components/PageHeading";
import RoofPanel from "../components/RoofPanel";
import { api, type BuildingPatch } from "../api/neeruguard";
import { errorText } from "../lib/errors";
import { formatNumber } from "../lib/format";
import type { PageProps } from "../state";

type NumericKey = "factor" | "existing_tank_l" | "demand_l_day";

export default function BuildingPage({ data, actions }: PageProps) {
  const { copy, locale, building, buildings, token } = data;
  const [form, setForm] = useState<Record<NumericKey, string>>({
    factor: String(building.factor),
    existing_tank_l: String(building.existing_tank_l),
    demand_l_day: String(building.demand_l_day),
  });
  const [factorConfirmed, setFactorConfirmed] = useState(building.factor_confirmed);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [status, setStatus] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [saving, setSaving] = useState(false);
  const [tokenDraft, setTokenDraft] = useState("");
  const [adding, setAdding] = useState(false);

  function update(key: NumericKey, value: string) {
    setForm((current) => ({ ...current, [key]: value }));
    setStatus(null);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const num = (key: NumericKey) => (form[key].trim() === "" ? NaN : Number(form[key]));
    const nextErrors: Record<string, string> = {};
    if (!(num("existing_tank_l") >= 0)) nextErrors.existing_tank_l = copy.validationNonNegative;
    if (!(num("demand_l_day") >= 0)) nextErrors.demand_l_day = copy.validationNonNegative;
    const factor = num("factor");
    if (!(factor >= 0 && factor <= 1)) nextErrors.factor = copy.validationFactor;
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    const patch: BuildingPatch = {};
    if (factor !== building.factor) patch.factor = factor;
    if (num("existing_tank_l") !== building.existing_tank_l) patch.existing_tank_l = num("existing_tank_l");
    if (num("demand_l_day") !== building.demand_l_day) patch.demand_l_day = num("demand_l_day");
    if (factorConfirmed !== building.factor_confirmed) patch.factor_confirmed = factorConfirmed;
    if (Object.keys(patch).length === 0) {
      setStatus({ kind: "ok", text: copy.nothingChanged });
      return;
    }
    setSaving(true);
    try {
      const updated = await api.patchBuilding(building.id, patch, token);
      actions.setBuilding(updated);
      setStatus({ kind: "ok", text: copy.savedServer });
    } catch (error) {
      setStatus({ kind: "error", text: errorText(error, copy) });
    } finally {
      setSaving(false);
    }
  }

  const fields: { key: NumericKey; label: string; unit: string; step: string }[] = [
    { key: "factor", label: copy.collectionFactor, unit: "0–1", step: "0.01" },
    { key: "existing_tank_l", label: copy.tankCapacity, unit: "L", step: "100" },
    { key: "demand_l_day", label: copy.dailyDemand, unit: copy.litresPerDay, step: "50" },
  ];

  return (
    <>
      <PageHeading
        action={
          <div className="building-actions">
          <label className="building-switcher">
            <span>{copy.switchBuilding}</span>
            <select onChange={(event) => actions.selectBuilding(event.target.value)} value={building.id}>
              {buildings.map((item) => (
                <option key={item.id} value={item.id}>{item.name}{item.is_synthetic ? ` (${copy.synthetic})` : ""}</option>
              ))}
            </select>
          </label>
          {!adding && <button className="button button--quiet" onClick={() => setAdding(true)} type="button">{copy.newBuilding}</button>}
          </div>
        }
        description={copy.buildingIntro}
        title={copy.buildingDetails}
      />
      {adding ? <NewBuilding actions={actions} data={data} onClose={() => setAdding(false)} /> : <RoofPanel actions={actions} data={data} />}
      <div className="content-grid content-grid--building">
        <section className="panel form-panel">
          <div className="panel-heading">
            <div><h2>{building.name}</h2><p className="muted">{building.locality} · {copy[`type_${building.building_type}`] ?? building.building_type} · {formatNumber(building.occupants, locale)} {copy.occupants}</p></div>
            <span className="building-avatar" aria-hidden="true">
              {building.name.split(" ").map((word) => word[0]).join("").slice(0, 2).toUpperCase()}
            </span>
          </div>
          <form className="field-form" noValidate onSubmit={handleSubmit}>
            <label className="field">
              <span>{copy.location}</span>
              <input aria-readonly="true" readOnly value={`${building.locality} (${formatNumber(building.latitude, locale, 4)}, ${formatNumber(building.longitude, locale, 4)})`} />
            </label>
            {fields.map((field) => (
              <label className="field" key={field.key}>
                <span>{field.label}</span>
                <div className={`input-with-unit${errors[field.key] ? " has-error" : ""}`}>
                  <input
                    aria-describedby={errors[field.key] ? `${field.key}-error` : field.key === "factor" ? "factor-status" : undefined}
                    aria-invalid={Boolean(errors[field.key])}
                    inputMode="decimal"
                    max={field.key === "factor" ? "1" : undefined}
                    min="0"
                    onChange={(event) => update(field.key, event.target.value)}
                    step={field.step}
                    type="number"
                    value={form[field.key]}
                  />
                  <span>{field.unit}</span>
                </div>
                {errors[field.key] && <span className="field-error" id={`${field.key}-error`}>{errors[field.key]}</span>}
                {field.key === "factor" && !errors.factor && (
                  <span className={`field-help${factorConfirmed ? "" : " field-help--warn"}`} id="factor-status">
                    {factorConfirmed ? copy.factorConfirmed : copy.factorDefault}
                  </span>
                )}
              </label>
            ))}
            <label className="check-field">
              <input checked={factorConfirmed} onChange={(event) => { setFactorConfirmed(event.target.checked); setStatus(null); }} type="checkbox" />
              <span>{copy.factorCheckbox}</span>
            </label>
            <p className="field-help">{copy.buildingHelp}</p>
            <div className="form-actions">
              <button className="button button--primary" disabled={saving} type="submit">{saving ? copy.saving : copy.saveBuilding}</button>
              {status && (
                <span aria-live="polite" className={status.kind === "ok" ? "success-message" : "field-error"}>{status.text}</span>
              )}
            </div>
          </form>
        </section>

        <aside className="building-aside">
          <section className="panel building-illustration">
            <svg aria-hidden="true" className="catchment-diagram" viewBox="0 0 280 170">
              <g className="catchment-diagram__rain">
                <path d="M60 8v14M92 4v14M124 10v14M156 4v14M188 8v14" />
              </g>
              <path className="catchment-diagram__roof" d="M34 70 122 34l88 36" />
              <path className="catchment-diagram__wall" d="M50 66v86h144V66" />
              <path className="catchment-diagram__pipe" d="M210 70h22v34" />
              <rect className="catchment-diagram__tank" height="52" rx="8" width="44" x="210" y="104" />
              <rect className="catchment-diagram__water" height="30" rx="4" width="36" x="214" y="122" />
              <path className="catchment-diagram__ground" d="M16 156h252" />
            </svg>
            <div className="building-facts">
              <span>{formatNumber(building.roof_m2, locale)} m² <small>{copy.roofArea}</small></span>
              <span>{formatNumber(building.existing_tank_l, locale)} L <small>{copy.tankCapacity}</small></span>
            </div>
          </section>

          <section className="panel access-panel">
            <h2>{copy.accessTitle}</h2>
            <p className="muted">{token ? copy.accessHave : copy.accessNeed}</p>
            <form className="access-form" onSubmit={(event) => { event.preventDefault(); actions.saveToken(tokenDraft); setTokenDraft(""); }}>
              <label className="field">
                <span className="sr-only">{copy.accessTitle}</span>
                <input autoComplete="off" onChange={(event) => setTokenDraft(event.target.value)} placeholder={copy.accessPlaceholder} type="password" value={tokenDraft} />
              </label>
              <button className="button button--quiet button--small" disabled={!tokenDraft.trim()} type="submit">{copy.accessSave}</button>
            </form>
          </section>
        </aside>
      </div>
    </>
  );
}
