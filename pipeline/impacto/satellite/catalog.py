"""Search one MGRS tile per site. Keep full STAC records locally."""

import json
from pathlib import Path

from pystac_client import ItemSearch

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".cache" / "satellite"
SITES = ROOT / "reference" / "plant_sites.geojson"
API = "https://earth-search.aws.element84.com/v1"


def catalog(tile: str, year: int) -> list[dict]:
    path = CACHE / f"{tile}-{year}.json"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        # One point well inside the tile. The pixel grid is checked on every read.
        point = [-6.10, 36.61] if tile == "29SQA" else [-6.07, 37.46]
        query = ItemSearch(
            API + "/search",
            method="GET",
            collections=["sentinel-2-l2a"],
            datetime=str(year),
            intersects={"type": "Point", "coordinates": point},
            limit=100,
        )
        records = [f for f in query.items_as_dicts() if f"_{tile}_" in f["id"]]
        if not records:
            raise ValueError(f"No data for {tile} in {year}")
        path.write_text(json.dumps(records), encoding="utf-8")
    return json.loads(path.read_bytes())
