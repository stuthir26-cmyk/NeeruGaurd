import { useState, type FormEvent } from "react";
import type { Building, Copy, Locale } from "../types";
import PageHeading from "../components/PageHeading";
import { formatNumber } from "../lib/format";

interface BuildingProps {
  building: Building;
  buildings: Building[];
  copy: Copy;
  locale: Locale;
  onSave: (building: Building) => void;
  onSelectBuilding: (id: string) => void;
}

export default function BuildingPage({
  building,
  buildings,
  copy,
  locale,
  onSave,
  onSelectBuilding,
}: BuildingProps) {
  const [form, setForm] = useState(building);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [factorIsEmpty, setFactorIsEmpty] = useState(false);
  const [saved, setSaved] = useState(false);

  function updateNumber(key: "roofM2" | "collectionFactor" | "capacityL" | "dailyDemandL", value: string) {
    if (key === "collectionFactor") setFactorIsEmpty(value === "");
    setForm((current) => ({ ...current, [key]: value === "" ? 0 : Number(value) }));
    setSaved(false);
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const nextErrors: Record<string, string> = {};
    if (!Number.isFinite(form.roofM2) || form.roofM2 <= 0) nextErrors.roofM2 = copy.validationRequired;
    if (!Number.isFinite(form.capacityL) || form.capacityL <= 0) nextErrors.capacityL = copy.validationRequired;
    if (!Number.isFinite(form.dailyDemandL) || form.dailyDemandL <= 0) nextErrors.dailyDemandL = copy.validationRequired;
    if (factorIsEmpty || !Number.isFinite(form.collectionFactor) || form.collectionFactor < 0 || form.collectionFactor > 1) {
      nextErrors.collectionFactor = copy.validationFactor;
    }
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;
    onSave(form);
    setSaved(true);
  }

  const fields = [
    { key: "roofM2" as const, label: copy.roofArea, unit: "m²", step: "1", min: "0" },
    { key: "collectionFactor" as const, label: copy.collectionFactor, unit: "0–1", step: "0.01", min: "0" },
    { key: "capacityL" as const, label: copy.tankCapacity, unit: "L", step: "100", min: "0" },
    { key: "dailyDemandL" as const, label: copy.dailyDemand, unit: copy.litresPerDay, step: "50", min: "0" },
  ];

  return (
    <>
      <PageHeading
        action={
          <label className="building-switcher">
            <span>{copy.switchBuilding}</span>
            <select
              onChange={(event) => {
                const selected = buildings.find((item) => item.id === event.target.value);
                if (!selected) return;
                onSelectBuilding(selected.id);
                setForm(selected);
                setErrors({});
                setFactorIsEmpty(false);
                setSaved(false);
              }}
              value={building.id}
            >
              {buildings.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
          </label>
        }
        description={copy.buildingIntro}
        title={copy.buildingDetails}
      />
      <div className="content-grid content-grid--building">
        <section className="panel form-panel">
          <div className="panel-heading">
            <div><h2>{form.name}</h2><p className="muted">{form.location}</p></div>
            <span className="building-avatar" aria-hidden="true">
              {form.name.split(" ").map((word) => word[0]).join("").slice(0, 2).toUpperCase()}
            </span>
          </div>
          <form className="field-form" noValidate onSubmit={handleSubmit}>
            <label className="field">
              <span>{copy.location}</span>
              <input aria-readonly="true" readOnly value={form.location} />
            </label>
            {fields.map((field) => (
              <label className="field" key={field.key}>
                <span>{field.label}</span>
                <div className={`input-with-unit${errors[field.key] ? " has-error" : ""}`}>
                  <input
                    aria-describedby={errors[field.key] ? `${field.key}-error` : undefined}
                    aria-invalid={Boolean(errors[field.key])}
                    max={field.key === "collectionFactor" ? "1" : undefined}
                    min={field.min}
                    onChange={(event) => updateNumber(field.key, event.target.value)}
                    step={field.step}
                    type="number"
                    value={field.key === "collectionFactor"
                      ? factorIsEmpty ? "" : form[field.key]
                      : form[field.key] !== 0 ? form[field.key] : ""}
                  />
                  <span>{field.unit}</span>
                </div>
                {errors[field.key] && <span className="field-error" id={`${field.key}-error`}>{errors[field.key]}</span>}
              </label>
            ))}
            <p className="field-help">{copy.buildingHelp}</p>
            <div className="form-actions">
              <button className="button button--primary" type="submit">{copy.saveBuilding}</button>
              {saved && <span aria-live="polite" className="success-message">{copy.savedLocally}</span>}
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
              <span>{formatNumber(form.roofM2, locale)} m² <small>{copy.roofArea}</small></span>
              <span>{formatNumber(form.capacityL, locale)} L <small>{copy.tankCapacity}</small></span>
            </div>
          </section>
        </aside>
      </div>
    </>
  );
}
