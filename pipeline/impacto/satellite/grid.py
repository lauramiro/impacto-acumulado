"""Centre-of-pixel masks on the native Sentinel-2 grid for western Andalusia."""

import math
from dataclasses import dataclass

import numpy as np
import shapely
from pyproj import Transformer
from rasterio.features import geometry_mask
from rasterio.transform import from_origin

from .cog import window

# Conservative boxes around neighbouring arrays and development, checked on
# IGN aerial photography and recent Sentinel-2. ETRS89 / UTM 30N in metres.
EXCLUDE = {
    1: [
        (221300, 4051700, 222900, 4052930),
        (222230, 4052900, 222830, 4053080),  # northern edge of Planta Solar Cartuja
    ],
    4: [(258000, 4153320, 258900, 4154100), (258650, 4152910, 260850, 4153770)],
    7: [
        (226820, 4148320, 228900, 4150020),  # Casilla / Pizana
        (229430, 4149560, 230730, 4151460),  # industrial estate
        (229530, 4146350, 231000, 4148750),
    ],
}
WC = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N36W{west:03}_Map.tif"


def land(client, x, y):
    # WorldCover v200: 3 degree tiles, 12000 cells per degree. Nearest centre.
    lon, lat = Transformer.from_crs(32629, 4326, always_xy=True).transform(x, y)
    west = 9 if lon.max() < -6 else 6
    cols = np.floor((lon + west) * 12000).astype(int)
    rows = np.floor((39 - lat) * 12000).astype(int)
    c, r = int(cols.min()), int(rows.min())
    cover = window(
        client, WC.format(west=west), c, r, int(cols.max() - c + 1), int(rows.max() - r + 1)
    )
    return ~np.isin(cover[rows - r, cols - c], [0, 50, 80])


@dataclass
class Grid:
    left: int
    top: int
    masks: dict
    crop: tuple
    outline: list

    def read(self, client, item, band):
        a = item["assets"][band]
        step = 20 if band == "scl" else 10
        dx, rx, x, ry, dy, y = a["proj:transform"][:6]
        if (dx, rx, ry, dy, item["properties"]["proj:epsg"]) != (step, 0, 0, -step, 32629):
            raise ValueError(f"Unexpected grid: {item['id']}")
        if (self.left - x) % step or (y - self.top) % step:
            raise ValueError("Unaligned grid")
        h, w = self.masks["site"].shape
        factor = step // 10
        return window(
            client,
            a["href"],
            int((self.left - x) / step),
            int((y - self.top) / step),
            w // factor,
            h // factor,
        )


def make_grid(client, feature):
    pid = feature["properties"]["project_id"]

    def project(geom, src):
        return shapely.transform(
            geom, Transformer.from_crs(src, 32629, always_xy=True).transform, interleaved=False
        )

    site = project(shapely.geometry.shape(feature["geometry"]), 4326)
    ring = site.buffer(2000).difference(site.buffer(500))
    for box in EXCLUDE[pid]:
        ring = ring.difference(project(shapely.box(*box), 25830))
    l, b, r, t = site.bounds
    left = math.floor(l / 20) * 20 - 2000
    top = math.ceil(t / 20) * 20 + 2000
    w = (math.ceil(r / 20) * 20 + 2000 - left) // 10
    h = (top - math.floor(b / 20) * 20 + 2000) // 10
    transform = from_origin(left, top, 10, 10)

    def mask(poly):
        return geometry_mask([poly], (h, w), transform, invert=True)

    y, x = np.indices((h, w))
    control = mask(ring) & land(client, left + 10 * x + 5, top - 10 * y - 5)
    masks = {"site": mask(site), "control": control, "inner": mask(site.buffer(-10))}
    # Leave about 400 m around the approved blocks in both images.
    crop = (slice(160, h - 160), slice(160, w - 160))
    outline = [
        [
            [round((x - left) / 10 - crop[1].start, 2), round((top - y) / 10 - crop[0].start, 2)]
            for x, y in boundary.coords
        ]
        for polygon in site.geoms
        for boundary in (polygon.exterior, *polygon.interiors)
    ]
    return Grid(left, top, masks, crop, outline)
