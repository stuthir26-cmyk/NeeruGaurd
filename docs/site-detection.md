# Automatic roof area, rainfall and tank size

Nobody types a roof area or uploads rainfall. The person finds the building on a map; the app does the rest.
They still enter what a map cannot show: people, daily demand, the existing tank and the collection factor.

| Step | Source | Key or billing | Code |
|---|---|---|---|
| Roof outline and area | [Overture Maps buildings](https://docs.overturemaps.org/guides/buildings): Google Open Buildings and Microsoft ML Buildings (AI on satellite images) plus OpenStreetMap | None | `backend/footprints.py` |
| Rainfall | [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api) ERA5: ten full years plus this year so far, about five days behind | None for non-commercial use, under 10,000 calls a day | `backend/rainfall.py` |
| Place search | [Nominatim](https://operations.osmfoundation.org/policies/nominatim/), one request a second, no autocomplete | None | `backend/app/routes/site.py` |
| Tank size | Our own daily replay over the ten years | – | `backend/sizing.py` |

## Why not the Google Maps API

- The [Google Maps Platform terms](https://cloud.google.com/maps-platform/terms), section 3.2.3(c), forbid tracing building
  outlines from the satellite base map.
- The Google Solar API measures roofs and covers India, but its
  [service terms](https://cloud.google.com/maps-platform/terms/maps-service-terms), section 21.1, allow it only for energy systems.
- Google Open Buildings is Google's own satellite detection, published under an open licence, so it can be used here.

## How the tank size is chosen

Each standard size from 500 L to 200,000 L is replayed over every day of the ten years. The suggestion is the largest size
where each added litre is still used at least 10 times a year (`MIN_TURNS_PER_YEAR`). **That 10 is a provisional rule of
thumb.** Replace it when local tank and tanker-water prices are known.

## Limits

- An outline is the roof seen from above. It can be missing, merged with a neighbour, out of date or a few metres off.
  The map lets people pick several outlines or draw the roof. Check one side on site.
- ERA5 rainfall is a weather-model estimate for a cell about 25 km wide, not a rain gauge.
- If rainfall cannot be loaded, the synthetic sample year is shown, labelled, and no size is suggested.
- The first lookup reads an index of the building files and can take up to a minute. Places already looked up are kept in
  `backend/.site_cache/` and work without internet.

## Optional: satellite photo behind the outlines

Without a key the background is the OpenStreetMap street map. For a satellite photo, create `frontend/.env.local`:

```
VITE_SATELLITE_TILE_URL=https://ibasemaps-api.arcgis.com/arcgis/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}?token=YOUR_KEY
VITE_SATELLITE_ATTRIBUTION=Powered by Esri
```

[ArcGIS Location Platform](https://location.arcgis.com/pricing/) lists 2 million free map tiles a month. Do not use Google
satellite tiles: Google does not allow its map in an app that also shows a non-Google map.
This option has not been tried with a real key yet.

## API

- `GET /api/site/footprints?lat=&lon=` outlines within 200 m and the detected one
- `GET /api/site/places?q=&lat=&lon=` place search
- `GET /api/site/rainfall?lat=&lon=` yearly totals, this year so far, latest full year by day
- `POST /api/site/sizing` suggested size and the figures for every size
- `GET` and `PUT /api/buildings/{id}/roof` the saved outline; the server measures the area itself
