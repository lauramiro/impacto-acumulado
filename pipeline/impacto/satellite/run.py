"""Create the static pilot export from approved sites only."""

import argparse
import json

import httpx
import imagecodecs
import numpy as np

from .acquire import SPRING, YEARS, collect
from .catalog import API, ROOT, SITES
from .context import CORINE, WEATHER, land_use, weather
from .grid import make_grid
from .history import history, match_land, seasonal_weather, study_years
from .metrics import compare, composite, medians

OUTPUT = ROOT.parent / "web" / "public" / "data" / "satellite"
MANIFEST = SITES.with_name("satellite_scenes.json")


def encode(months):
    # Same fixed reflectance range and gamma in both images. Missing data transparent.
    rgb = composite([composite([s[2] for s in scenes]) for scenes in months])
    valid = np.isfinite(rgb).all(axis=2)
    pixels = np.zeros((*valid.shape, 4), dtype=np.uint8)
    pixels[valid, :3] = np.rint(255 * np.clip(rgb[valid] / 0.30, 0, 1) ** (1 / 1.5))
    pixels[valid, 3] = 255
    data = imagecodecs.webp_encode(pixels, level=90, lossless=False)
    if len(data) >= 200_000:
        raise ValueError("WebP exceeds budget")
    return data


def season(springs, year, months, *, pooled=False):
    items = [s for m in months for s in springs[year, m]]
    if len(items) < 3 or any(not springs[year, m] for m in months):
        raise ValueError(f"Insufficient clear observations in {year}")
    if pooled:
        return composite([s[1] for s in items], minimum=2)
    return composite([composite([s[1] for s in springs[year, m]]) for m in months], minimum=2)


def comparison(springs, masks, first, last, months, *, pooled=False):
    a, b = (season(springs, y, months, pooled=pooled) for y in (first, last))
    return dict(years=[first, last], months=months, **compare(a, b, masks))


def extended(client, feature, grid, springs):
    props = feature["properties"]
    land, query = land_use(client, grid)
    masks = {k: grid.masks[k] for k in ("site", "control")}
    matched, info = match_land(land, masks["site"], masks["control"])
    masks["matched"] = matched
    climate, params = weather(client, feature)
    missing = {y: [m for m in SPRING if not springs[y, m]] for y in YEARS}
    seasons = {y: season(springs, y, SPRING) for y in YEARS if not missing[y]}
    out = history(
        seasons, missing, seasonal_weather(climate, YEARS), masks, props["before"], props["after"]
    )
    # Repeat the original pair changing only the control, on its own common pixels.
    pair = compare(
        seasons[props["before"]], seasons[props["after"]], {**grid.masks, "control": matched}
    )
    out["matched_pair"] = pair
    out["agriculture"] = {**info, "source": CORINE, "query": query, "year": 2018}
    out["weather"] = {
        "source": WEATHER,
        "query": params,
        "latitude": climate["latitude"],
        "longitude": climate["longitude"],
    }
    out["credit"] = (
        "Copernicus Land Monitoring Service, European Environment Agency, CORINE Land Cover 2018. ERA5 (Copernicus Climate Change Service, ECMWF) via Open-Meteo, CC BY 4.0."
    )
    return out


def process(client, feature, selection):
    props = feature["properties"]
    pid = props["project_id"]
    if (props["before"], props["after"]) != study_years(props["visual_checks"]):
        raise ValueError(f"Study years for {pid} do not follow the visual checks")
    grid = make_grid(client, feature)

    def consume(m, scenes, target):
        monthly = medians(composite([s[1] for s in scenes]), grid.masks) if scenes else None
        return {
            "month": m,
            "ndvi": monthly,
            "scenes": [s[0] for s in scenes],
        }, scenes if target else None

    results = collect(client, grid, props, consume, selection)
    ids = [s["id"] for row, _ in results for s in row["scenes"]]
    if selection is not None and sorted(ids) != sorted(selection):
        raise ValueError(f"Scene selection changed for {pid}")
    springs = {
        tuple(map(int, row["month"].split("-"))): scenes
        for row, scenes in results
        if scenes is not None
    }
    a, b = props["before"], props["after"]
    shared = [m for m in SPRING if springs[a - 1, m] and springs[a, m]]
    if len(shared) < 2:
        raise ValueError("Insufficient matched months for pre-construction check")
    main = comparison(springs, grid.masks, a, b, SPRING)
    pre = comparison(springs, grid.masks, a - 1, a, shared)
    images = {}
    for label, year in [("before", a), ("after", b)]:
        images[f"{pid}-{label}.webp"] = encode([springs[year, m] for m in SPRING])
    rows, cols = grid.crop
    data = dict(
        **props,
        source=API,
        collection="sentinel-2-l2a",
        difference_ha=round(props["area_ha"] - props["hectares"], 3),
        image={
            "outline": grid.outline,
            "width": cols.stop - cols.start,
            "height": rows.stop - rows.start,
            "left": grid.left + 10 * cols.start,
            "top": grid.top - 10 * rows.start,
            "epsg": 32629,
            "pixel_m": 10,
            "range": [0, 0.3],
            "gamma": 1.5,
        },
        pixels={k: int(mask.sum()) for k, mask in grid.masks.items()},
        spring=main,
        history=extended(client, feature, grid, springs),
        pretrend=pre,
        pooled=comparison(springs, grid.masks, a, b, SPRING, pooled=True),
        monthly=[row for row, _ in results],
        credit=f"Contiene datos modificados de Copernicus Sentinel {YEARS[0]}–{YEARS[-1]}. © ESA WorldCover project 2021. Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium.",
    )
    print(
        f"{props['name']}: {len(ids)} scenes, adjusted NDVI {main['change']['adjusted']:+.3f}",
        flush=True,
    )
    return ids, {
        **images,
        f"{pid}.json": (
            json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
        ).encode(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--reselect",
        action="store_true",
        help="Re-rank cached catalogues and replace the acquisition manifest",
    )
    args = parser.parse_args(argv)
    manifest = {} if args.reselect else json.loads(MANIFEST.read_bytes())
    outputs = {}
    with httpx.Client(timeout=60) as client:
        for feature in json.loads(SITES.read_bytes())["features"]:
            key = str(feature["properties"]["project_id"])
            manifest[key], files = process(
                client, feature, None if args.reselect else manifest[key]
            )
            outputs.update(files)
    if args.reselect:
        MANIFEST.write_bytes((json.dumps(manifest, indent=2) + "\n").encode())
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name, data in outputs.items():
        (OUTPUT / name).write_bytes(data)
