from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .catalog import catalog
from .metrics import clear, ndvi, offset_known, reflectance, sufficient

SPRING = (3, 4, 5)
YEARS = range(2018, 2027)


def candidates(props, selection=None):
    months = defaultdict(dict)
    pinned = {} if selection is None else dict.fromkeys(selection)
    for year in YEARS:
        for f in catalog(props["tile"], year):
            meta = f["properties"]
            if not offset_known(f):
                continue
            if selection is not None:
                if f["id"] not in pinned:
                    continue
                pinned[f["id"]] = True
            date = meta["datetime"][:10]
            group = months[date[:7]]
            # An acquisition can occur twice following reprocessing.
            if (
                date not in group
                or meta["s2:processing_baseline"]
                > group[date]["properties"]["s2:processing_baseline"]
            ):
                group[date] = f
    if not all(pinned.values()):
        raise ValueError("Pinned acquisitions missing or with an uncertain offset")
    return {
        f"{y}-{n:02}": sorted(
            months[f"{y}-{n:02}"].values(),
            key=lambda f: (f["properties"]["eo:cloud_cover"], f["id"]),
        )
        for y in YEARS
        for n in range(1, 13)
        if y != YEARS[-1] or n <= max(SPRING)
    }


def values(client, grid, f, colour):
    scl = grid.read(client, f, "scl")
    valid = clear(scl).repeat(2, axis=0).repeat(2, axis=1)

    def enough():
        return all(sufficient(valid, grid.masks[k]) for k in ("site", "control"))

    if not enough():
        return None

    def read(b):
        return reflectance(grid.read(client, f, b), f, b)

    red = read("red")
    index = ndvi(red, read("nir"))
    valid &= np.isfinite(index)
    if not enough():
        return None
    info = {
        "id": f["id"],
        "date": f["properties"]["datetime"][:10],
        "clear_pct": {
            k: round(100 * float(valid[mask].mean()), 4) for k, mask in grid.masks.items()
        },
        "offset_applied": f["properties"]["earthsearch:boa_offset_applied"],
    }
    rgb = None
    if colour:
        rgb = np.stack([red[grid.crop], read("green")[grid.crop], read("blue")[grid.crop]], axis=-1)
        rgb[~valid[grid.crop]] = np.nan
    return info, np.where(valid, index, np.nan), rgb


def collect(client, grid, props, consume, selection=None):
    groups = candidates(props, selection)

    def month(m):
        year, number = map(int, m.split("-"))
        target = number in SPRING
        colour = target and year in (props["before"], props["after"])
        scenes = []
        for f in groups[m]:
            result = values(client, grid, f, colour)
            if result is not None:
                scenes.append(result)
            if len(scenes) == (3 if target else 2):
                break
        if selection is not None and len(scenes) != len(groups[m]):
            raise ValueError(f"Pinned scene no longer clear in {m}")
        return consume(m, scenes, target)

    with ThreadPoolExecutor(12) as pool:
        return list(pool.map(month, sorted(groups)))
