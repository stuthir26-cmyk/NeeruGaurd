import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { api, type Footprint, type Place, type RoofPart } from "../../api/neeruguard";
import { errorText } from "../../lib/errors";
import { formatNumber } from "../../lib/format";
import { outlineSourceKey, parseCoordinates, ringAreaM2, type Position, type RoofChoice } from "../../lib/roof";
import type { Copy, Locale } from "../../types";

// A satellite photo background needs a map provider key, so it is optional.
// See docs/site-detection.md.
const SATELLITE_URL = import.meta.env.VITE_SATELLITE_TILE_URL ?? "";
const SATELLITE_CREDIT = import.meta.env.VITE_SATELLITE_ATTRIBUTION ?? "";
const LISTED = 6;

const toLatLng = (ring: Position[]): L.LatLngTuple[] => ring.map(([lon, lat]) => [lat, lon]);

interface Props {
  copy: Copy;
  locale: Locale;
  start: { latitude: number; longitude: number };
  /** Outline already saved for this building, shown until a new place is picked. */
  saved: RoofPart[];
  onChoice: (choice: RoofChoice | null, place: Place | null) => void;
}

export default function RoofMap({ copy, locale, start, saved, onChoice }: Props) {
  const holder = useRef<HTMLDivElement>(null);
  const map = useRef<L.Map | null>(null);
  const shapes = useRef<L.LayerGroup | null>(null);
  const request = useRef(0);

  const [spot, setSpot] = useState<{ latitude: number; longitude: number } | null>(null);
  const [place, setPlace] = useState<Place | null>(null);
  const [found, setFound] = useState<Footprint[]>([]);
  const [chosen, setChosen] = useState<string[]>([]);
  const [drawn, setDrawn] = useState<Position[][]>([]);
  const [corners, setCorners] = useState<Position[] | null>(null); // not null while drawing
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [query, setQuery] = useState("");
  const [places, setPlaces] = useState<Place[] | null>(null);

  const detect = useCallback(async (latitude: number, longitude: number, from: Place | null) => {
    const mine = ++request.current;
    setBusy(true);
    setMessage("");
    setPlaces(null);
    setPlace(from);
    setSpot({ latitude, longitude });
    setFound([]); setChosen([]); setDrawn([]); setCorners(null);
    const current = map.current;
    current?.setView([latitude, longitude], Math.max(current.getZoom(), 18));
    try {
      const res = await api.footprints(latitude, longitude);
      if (mine !== request.current) return;
      setFound(res.footprints);
      setChosen(res.detected_id ? [res.detected_id] : []);
      if (!res.detected_id) setMessage(res.footprints.length ? copy.roofPickOne : copy.roofNoneFound);
    } catch (error) {
      if (mine === request.current) setMessage(errorText(error, copy));
    } finally {
      if (mine === request.current) setBusy(false);
    }
  }, [copy]);

  // Leaflet keeps the first click handler, so it reads the latest one from here.
  const onMapClick = useRef<(at: L.LatLng) => void>(() => undefined);
  onMapClick.current = (at) => {
    if (corners) setCorners([...corners, [at.lng, at.lat]]);
    else detect(at.lat, at.lng, null);
  };

  useEffect(() => {
    if (!holder.current) return;
    const created = L.map(holder.current).setView([start.latitude, start.longitude], 18);
    const streets = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxNativeZoom: 19, maxZoom: 21,
      attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>, Overture Maps Foundation',
    });
    if (SATELLITE_URL) {
      const photo = L.tileLayer(SATELLITE_URL, {
        maxNativeZoom: 19, maxZoom: 21,
        attribution: `${SATELLITE_CREDIT} · © OpenStreetMap contributors, Overture Maps Foundation`,
      }).addTo(created);
      L.control.layers({ [copy.mapSatellite]: photo, [copy.mapStreets]: streets }).addTo(created);
    } else {
      streets.addTo(created);
    }
    shapes.current = L.layerGroup().addTo(created);
    created.on("click", (event) => onMapClick.current(event.latlng));
    map.current = created;
    return () => { created.remove(); map.current = null; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const toggle = useCallback((id: string) => {
    setMessage("");
    setChosen((ids) => (ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id]));
  }, []);

  // Draw every outline again whenever the choice changes.
  useEffect(() => {
    const layer = shapes.current;
    if (!layer) return;
    layer.clearLayers();
    if (!spot) {
      saved.forEach((part) => part.polygons.forEach((polygon) => {
        L.polygon(polygon.map(toLatLng), { className: "roof-shape is-chosen", interactive: false }).addTo(layer);
      }));
    }
    found.forEach((item) => {
      const picked = chosen.includes(item.id);
      item.polygons.forEach((polygon) => {
        const shape = L.polygon(polygon.map(toLatLng), {
          className: `roof-shape${picked ? " is-chosen" : ""}`,
          interactive: !corners,
        }).addTo(layer);
        shape.on("click", (event) => { L.DomEvent.stopPropagation(event); toggle(item.id); });
      });
    });
    drawn.forEach((ring) => L.polygon(toLatLng(ring), { className: "roof-shape is-chosen", interactive: false }).addTo(layer));
    if (corners) {
      L.polygon(toLatLng(corners), { className: "roof-shape is-drawing", interactive: false }).addTo(layer);
      corners.forEach(([lon, lat]) => L.circleMarker([lat, lon], { radius: 5, className: "roof-corner", interactive: false }).addTo(layer));
    }
    if (spot) L.circleMarker([spot.latitude, spot.longitude], { radius: 4, className: "roof-spot", interactive: false }).addTo(layer);
  }, [spot, saved, found, chosen, drawn, corners, toggle]);

  const areaM2 = found.filter((f) => chosen.includes(f.id)).reduce((sum, f) => sum + f.area_m2, 0)
    + drawn.reduce((sum, ring) => sum + ringAreaM2(ring), 0);

  useEffect(() => {
    const any = spot && (chosen.length > 0 || drawn.length > 0);
    onChoice(any ? { ...spot, footprintIds: chosen, drawn, areaM2 } : null, place);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [spot, chosen, drawn, areaM2, place]);

  async function search(event: FormEvent) {
    event.preventDefault();
    if (query.trim().length < 3) return;
    const pasted = parseCoordinates(query);
    if (pasted) { detect(pasted.latitude, pasted.longitude, null); return; }
    setBusy(true);
    setMessage("");
    try {
      setPlaces(await api.searchPlaces(query.trim(), start.latitude, start.longitude));
    } catch (error) {
      setMessage(errorText(error, copy));
    } finally {
      setBusy(false);
    }
  }

  function locate() {
    if (!navigator.geolocation) { setMessage(copy.roofNoLocation); return; }
    setBusy(true);
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => detect(coords.latitude, coords.longitude, null),
      () => { setBusy(false); setMessage(copy.roofNoLocation); },
      { enableHighAccuracy: true, timeout: 15000 },
    );
  }

  function startDrawing() {
    if (!spot) {
      const centre = map.current?.getCenter();
      if (centre) setSpot({ latitude: centre.lat, longitude: centre.lng });
    }
    setMessage("");
    setCorners([]);
  }

  function finishDrawing() {
    if (corners && corners.length >= 3) {
      // A drawn outline replaces the detected ones: it is there because they were wrong.
      setDrawn((rings) => [...rings, corners]);
      setChosen([]);
      const centre = L.latLngBounds(toLatLng(corners)).getCenter();
      setSpot({ latitude: centre.lat, longitude: centre.lng });
    }
    setCorners(null);
  }

  // The nearest outlines plus anything already chosen, for people not using a pointer.
  const listed = found.filter((f, i) => i < LISTED || chosen.includes(f.id));

  return (
    <div className="roof-map">
      <form className="roof-map__find" onSubmit={search} role="search">
        <label className="sr-only" htmlFor="place-query">{copy.roofSearch}</label>
        <input id="place-query" onChange={(e) => setQuery(e.target.value)} placeholder={copy.roofSearch} type="search" value={query} />
        <button className="button button--quiet button--small" disabled={busy || query.trim().length < 3} type="submit">{copy.roofSearchGo}</button>
        <button className="button button--quiet button--small" disabled={busy} onClick={locate} type="button">{copy.roofLocate}</button>
      </form>
      {places && (
        <ul className="roof-map__places">
          {places.length === 0 && <li className="muted">{copy.roofNoPlace}</li>}
          {places.map((item) => (
            <li key={`${item.latitude},${item.longitude}`}>
              <button className="text-button" onClick={() => detect(item.latitude, item.longitude, item)} type="button">{item.name}</button>
            </li>
          ))}
        </ul>
      )}

      <div aria-label={copy.roofMapLabel} className={`roof-map__canvas${corners ? " is-drawing" : ""}`} ref={holder} role="region" />

      <div className="roof-map__tools">
        {corners ? (
          <>
            <span>{copy.roofDrawHelp}</span>
            <button className="button button--primary button--small" disabled={corners.length < 3} onClick={finishDrawing} type="button">{copy.roofDrawDone}</button>
            <button className="button button--quiet button--small" disabled={corners.length === 0} onClick={() => setCorners(corners.slice(0, -1))} type="button">{copy.roofDrawUndo}</button>
            <button className="button button--quiet button--small" onClick={() => setCorners(null)} type="button">{copy.cancel}</button>
          </>
        ) : (
          <>
            <span aria-live="polite">{busy ? copy.roofDetecting : message || copy.roofMapHelp}</span>
            <button className="text-button" onClick={startDrawing} type="button">{copy.roofDraw}</button>
          </>
        )}
      </div>

      {listed.length > 0 && !corners && (
        <fieldset className="roof-list">
          <legend>{copy.roofNearby}</legend>
          {listed.map((item, i) => (
            <label className="check-field" key={item.id}>
              <input checked={chosen.includes(item.id)} onChange={() => toggle(item.id)} type="checkbox" />
              <span>
                {item.name ?? `${copy.roofUnnamed} ${formatNumber(i + 1, locale)}`} · <strong>{formatNumber(item.area_m2, locale, 0)} m²</strong>
                <small>{copy[outlineSourceKey(item.dataset)]}</small>
              </span>
            </label>
          ))}
        </fieldset>
      )}
    </div>
  );
}
