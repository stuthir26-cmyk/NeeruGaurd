"""Building outlines detected from satellite imagery (Overture Maps buildings).

Overture merges Google Open Buildings and Microsoft ML Buildings (both detected by AI
from satellite and aerial images) with OpenStreetMap outlines. It is published every
month as public GeoParquet files on AWS, so no API key or billing account is needed.

Only the small part of the files around the requested place is downloaded. Answers are
kept on disk, so a place that was looked up once also works without internet.
"""

from __future__ import annotations

import json
import math
import re
import threading
import time
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

BUCKET = "overturemaps-us-west-2"
REGION = "us-west-2"
TILE_DEG = 0.005  # about 550 m; one cached answer per tile
REFRESH_AFTER_S = 90 * 24 * 3600  # look for a newer release after three months
ATTRIBUTION = "© OpenStreetMap contributors, Overture Maps Foundation"
SATELLITE_DATASETS = ("Google Open Buildings", "Microsoft ML Buildings")

Ring = list[tuple[float, float]]  # [(lon, lat), ...]

_lock = threading.Lock()


class FootprintUpstreamError(Exception):
    """Raised when the building data cannot be read."""


@dataclass(frozen=True)
class Footprint:
    """One building outline. Rings are [lon, lat]; the first ring of a polygon is the outside."""

    id: str
    dataset: str
    from_satellite: bool
    confidence: float | None
    name: str | None
    num_floors: int | None
    area_m2: float
    polygons: list[list[Ring]]
    release: str


def metres_per_degree(lat: float) -> tuple[float, float]:
    """Return (metres per degree longitude, metres per degree latitude) on WGS84."""
    p = math.radians(lat)
    m_lat = 111132.92 - 559.82 * math.cos(2 * p) + 1.175 * math.cos(4 * p)
    m_lon = 111412.84 * math.cos(p) - 93.5 * math.cos(3 * p)
    return m_lon, m_lat


def _to_metres(polygons: Sequence[Sequence[Sequence[Sequence[float]]]], lon0: float, lat0: float) -> Any:
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    kx, ky = metres_per_degree(lat0)
    shapes = []
    for rings in polygons:
        local = [[((x - lon0) * kx, (y - lat0) * ky) for x, y in ring] for ring in rings]
        shape = Polygon(local[0], local[1:])
        shapes.append(shape if shape.is_valid else shape.buffer(0))
    return unary_union(shapes)


def polygons_area_m2(polygons: Sequence[Sequence[Sequence[Sequence[float]]]]) -> float:
    """Flat area in m² of one or more polygons. Overlaps are counted once."""
    if not polygons:
        return 0.0
    lon0, lat0 = polygons[0][0][0]
    return float(_to_metres(polygons, lon0, lat0).area)


def distance_m(footprint: Footprint, lat: float, lon: float) -> float:
    """Distance from a point to the outline in metres; 0 when the point is inside."""
    from shapely.geometry import Point

    return float(_to_metres(footprint.polygons, lon, lat).distance(Point(0.0, 0.0)))


def _filesystem() -> Any:
    from pyarrow import fs

    return fs.S3FileSystem(anonymous=True, region=REGION, connect_timeout=10, request_timeout=30)


def _write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value), encoding="utf-8")
    tmp.replace(path)


def _latest_release(s3: Any) -> str:
    from pyarrow import fs

    names = [info.base_name for info in s3.get_file_info(fs.FileSelector(f"{BUCKET}/release"))]
    releases = sorted(n for n in names if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.\d+", n))
    if not releases:
        raise FootprintUpstreamError("No building data release found")
    return releases[-1]


def _build_index(s3: Any, release: str) -> list[dict[str, Any]]:
    """Read only the file footers and note which area each block of rows covers."""
    import pyarrow.parquet as pq
    from pyarrow import fs

    folder = f"{BUCKET}/release/{release}/theme=buildings/type=building"
    paths = [f.path for f in s3.get_file_info(fs.FileSelector(folder)) if f.path.endswith(".parquet")]

    def blocks(path: str) -> list[dict[str, Any]]:
        with s3.open_input_file(path) as handle:
            meta = pq.ParquetFile(handle).metadata
            first = meta.row_group(0)
            columns = {first.column(i).path_in_schema: i for i in range(meta.num_columns)}
            out = []
            for g in range(meta.num_row_groups):
                group = meta.row_group(g)
                stats = {k: group.column(columns[f"bbox.{k}"]).statistics for k in ("xmin", "xmax", "ymin", "ymax")}
                out.append({
                    "path": path, "group": g,
                    "box": [stats["xmin"].min, stats["ymin"].min, stats["xmax"].max, stats["ymax"].max],
                })
            return out

    with ThreadPoolExecutor(max_workers=32) as pool:
        return [block for found in pool.map(blocks, paths) for block in found]


def _load_index(s3: Any, cache_dir: Path) -> tuple[str, list[dict[str, Any]]]:
    release = _latest_release(s3)
    path = cache_dir / f"index-{release}.json"
    if path.exists():
        return release, json.loads(path.read_text(encoding="utf-8"))
    index = _build_index(s3, release)
    _write_json(path, index)
    return release, index


def _overlaps(a: Sequence[float], b: Sequence[float]) -> bool:
    return a[0] <= b[2] and a[2] >= b[0] and a[1] <= b[3] and a[3] >= b[1]


def _row_to_footprint(row: dict[str, Any], release: str) -> Footprint | None:
    from shapely import wkb

    shape = wkb.loads(row["geometry"])
    parts = list(shape.geoms) if shape.geom_type == "MultiPolygon" else [shape]
    if any(p.geom_type != "Polygon" for p in parts):
        return None
    polygons = [
        [[(round(x, 7), round(y, 7)) for x, y, *_ in ring.coords] for ring in (p.exterior, *p.interiors)]
        for p in parts
    ]
    source = (row["sources"] or [{}])[0]
    dataset = source.get("dataset") or "unknown"
    return Footprint(
        id=row["id"],
        dataset=dataset,
        from_satellite=dataset in SATELLITE_DATASETS,
        confidence=source.get("confidence"),
        name=(row["names"] or {}).get("primary"),
        num_floors=row["num_floors"],
        area_m2=round(polygons_area_m2(polygons), 1),
        polygons=polygons,
        release=release,
    )


def _download_tile(box: Sequence[float], cache_dir: Path) -> list[Footprint]:
    import pyarrow.parquet as pq

    try:
        s3 = _filesystem()
        release, index = _load_index(s3, cache_dir)
        wanted: dict[str, list[int]] = {}
        for block in index:
            if _overlaps(block["box"], box):
                wanted.setdefault(block["path"], []).append(block["group"])
        found = []
        for path, groups in wanted.items():
            with s3.open_input_file(path) as handle:
                table = pq.ParquetFile(handle).read_row_groups(
                    groups, columns=["id", "geometry", "bbox", "sources", "names", "num_floors"]
                )
            bbox = table.column("bbox").combine_chunks()
            edges = [bbox.field(k).to_pylist() for k in ("xmin", "ymin", "xmax", "ymax")]
            rows = [i for i, b in enumerate(zip(*edges)) if _overlaps(b, box)]
            for row in table.take(rows).to_pylist():
                footprint = _row_to_footprint(row, release)
                if footprint is not None:
                    found.append(footprint)
        return found
    except (OSError, KeyError, ValueError) as exc:  # pyarrow errors derive from these
        raise FootprintUpstreamError(f"Building data could not be read: {exc}") from exc


def _tile(ix: int, iy: int, cache_dir: Path) -> list[Footprint]:
    path = cache_dir / "tiles" / f"{ix}_{iy}.json"
    with _lock:
        saved = None
        if path.exists():
            saved = [Footprint(**item) for item in json.loads(path.read_text(encoding="utf-8"))]
            if time.time() - path.stat().st_mtime < REFRESH_AFTER_S:
                return saved
        box = (ix * TILE_DEG, iy * TILE_DEG, (ix + 1) * TILE_DEG, (iy + 1) * TILE_DEG)
        try:
            found = _download_tile(box, cache_dir)
        except FootprintUpstreamError:
            if saved is not None:  # an older outline is better than none when offline
                return saved
            raise
        _write_json(path, [asdict(f) for f in found])
        return found


def footprints_near(lat: float, lon: float, radius_m: float, cache_dir: Path) -> list[tuple[Footprint, float]]:
    """Return outlines within ``radius_m`` of the point with their distance, nearest first."""
    kx, ky = metres_per_degree(lat)
    dx, dy = radius_m / kx, radius_m / ky
    found: dict[str, Footprint] = {}
    for ix in range(math.floor((lon - dx) / TILE_DEG), math.floor((lon + dx) / TILE_DEG) + 1):
        for iy in range(math.floor((lat - dy) / TILE_DEG), math.floor((lat + dy) / TILE_DEG) + 1):
            for footprint in _tile(ix, iy, cache_dir):
                found[footprint.id] = footprint
    ranked = [(f, distance_m(f, lat, lon)) for f in found.values()]
    return sorted(((f, d) for f, d in ranked if d <= radius_m), key=lambda item: (item[1], item[0].area_m2))
