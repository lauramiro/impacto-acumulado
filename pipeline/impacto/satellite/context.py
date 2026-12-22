"""Historical context for the three reviewed sites. Raw responses stay in the local cache."""

import json

from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import transform_geom
from shapely.geometry import shape

from .catalog import CACHE

CORINE = "https://copernicus.discomap.eea.europa.eu/arcgis/rest/services/Corine/CLC2018_LAEA/MapServer/0/query"
WEATHER = "https://archive-api.open-meteo.com/v1/archive"


def cached_json(client, url, params, key):
    path = CACHE / key
    if not path.exists():
        response = client.get(url, params=params, follow_redirects=True)
        response.raise_for_status()
        data = response.json()
        if "error" in data or data.get("exceededTransferLimit"):
            raise ValueError(f"Incomplete response from {url}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
    return json.loads(path.read_bytes())


def land_use(client, grid):
    rows, cols = grid.masks["site"].shape
    envelope = (grid.left, grid.top - 10 * rows, grid.left + 10 * cols, grid.top)
    bbox = Transformer.from_crs(32629, 3035, always_xy=True).transform_bounds(*envelope)
    bounds = ",".join(str(round(v)) for v in bbox)
    params = {
        "geometry": bounds,
        "geometryType": "esriGeometryEnvelope",
        "inSR": 3035,
        "outSR": 4326,
        "outFields": "Code_18",
        "f": "geojson",
    }
    features = cached_json(
        client, CORINE, params, "clc2018-" + bounds.replace(",", "-") + ".geojson"
    )["features"]
    shapes = [
        (transform_geom("EPSG:4326", "EPSG:32629", f["geometry"]), int(f["properties"]["Code_18"]))
        for f in features
    ]
    classes = rasterize(
        shapes,
        out_shape=(rows, cols),
        transform=from_origin(grid.left, grid.top, 10, 10),
        dtype="uint16",
    )
    return classes, params


def weather(client, feature):
    centre = shape(feature["geometry"]).centroid
    params = {
        "latitude": round(centre.y, 5),
        "longitude": round(centre.x, 5),
        "start_date": "2017-10-01",
        "end_date": "2026-05-31",
        "daily": "temperature_2m_mean,rain_sum",
        "models": "era5",
        "timezone": "GMT",
        "elevation": "nan",
        "cell_selection": "nearest",
    }
    key = f"era5-{params['latitude']}-{params['longitude']}-{params['start_date']}-{params['end_date']}.json"
    data = cached_json(client, WEATHER, params, key)
    return data, params
