import { useEffect, useState } from "react";
import { api, type Building, type Sizing } from "../api/neeruguard";
import { errorText } from "../lib/errors";
import { formatLitres, formatNumber } from "../lib/format";
import type { Copy, Locale } from "../types";

interface Props {
  copy: Copy;
  locale: Locale;
  building: Building;
  onTry: (capacityL: number) => void;
}

/** Suggested total storage from the detected roof and ten years of rainfall. */
export default function TankEstimate({ copy, locale, building, onTry }: Props) {
  const [sizing, setSizing] = useState<Sizing | null>(null);
  const [error, setError] = useState("");
  const { latitude, longitude, roof_m2, factor, demand_l_day, existing_tank_l } = building;

  useEffect(() => {
    let stale = false;
    setSizing(null);
    setError("");
    api.sizing({ latitude, longitude, roof_m2, factor, demand_l_day, existing_tank_l })
      .then((res) => { if (!stale) setSizing(res); })
      .catch((err) => { if (!stale) setError(errorText(err, copy)); });
    return () => { stale = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [latitude, longitude, roof_m2, factor, demand_l_day, existing_tank_l]);

  if (error) return <section className="panel estimate"><h2>{copy.estimateTitle}</h2><p className="field-error">{error}</p></section>;
  if (!sizing) return <section className="panel estimate"><h2>{copy.estimateTitle}</h2><p className="muted">{copy.comparing}</p></section>;

  const at = sizing.options.findIndex((o) => o.capacity_l === sizing.recommended_l);
  const pick = sizing.options[at];
  const next = sizing.options[at + 1];
  const fill = (text: string) => text
    .replace("{tank}", formatLitres(sizing.recommended_l, locale))
    .replace("{existing}", formatLitres(existing_tank_l, locale))
    .replace("{extra}", formatLitres(sizing.extra_needed_l, locale))
    .replace("{first}", String(sizing.first_year))
    .replace("{last}", String(sizing.last_year))
    .replace("{roof}", formatNumber(roof_m2, locale, 0))
    .replace("{turns}", formatNumber(sizing.min_turns_per_year, locale, 0));

  return (
    <section aria-labelledby="estimate-title" className="panel estimate">
      <div className="estimate__answer">
        <h2 id="estimate-title">{copy.estimateTitle}</h2>
        <p className="estimate__size">{formatLitres(sizing.recommended_l, locale)}</p>
        <p>{fill(sizing.recommended_l === 0 ? copy.estimateNone : sizing.extra_needed_l > 0 ? copy.estimateAdd : copy.estimateEnough)}</p>
        {pick && <button className="button button--primary button--small" onClick={() => onTry(sizing.recommended_l)} type="button">{copy.estimateTry}</button>}
      </div>
      <div>
        {pick && (
          <dl className="rain-facts">
            <div><dt>{copy.estimateUsed}</dt><dd>{formatLitres(pick.used_l_year, locale)}</dd></div>
            <div><dt>{copy.daysCovered}</dt><dd>{formatNumber(pick.covered_days_year, locale, 0)}</dd></div>
            <div><dt>{copy.estimateSpill}</dt><dd>{formatLitres(pick.overflow_l_year, locale)}</dd></div>
          </dl>
        )}
        <p className="muted">{fill(copy.estimateWhy)}</p>
        {pick && next && (
          <p className="muted">
            {copy.estimateNext
              .replace("{next}", formatLitres(next.capacity_l, locale))
              .replace("{gain}", formatLitres(next.used_l_year - pick.used_l_year, locale))}
          </p>
        )}
        <p className="field-help">{copy.estimateCaveat}</p>
      </div>
    </section>
  );
}
