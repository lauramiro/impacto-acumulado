"""Pure array operations, importable without the satellite dependency group."""

import numpy as np


def offset_known(item, bands=("red", "green", "blue", "nir")):
    """Reject scenes whose metadata leaves the reflectance offset in doubt.

    Earth Search marks some baseline 04.00 scenes as not harmonised although their
    stored values already are, so applying the listed offset would subtract it twice.
    """
    applied = item["properties"].get("earthsearch:boa_offset_applied")
    if not isinstance(applied, bool):
        return False
    return applied or all(item["assets"][b]["raster:bands"][0]["offset"] == 0 for b in bands)


def reflectance(raw, item, band):
    metadata = item["assets"][band]["raster:bands"][0]
    applied = item["properties"]["earthsearch:boa_offset_applied"]
    if not isinstance(applied, bool):
        raise TypeError("Unknown offset state")
    offset = metadata["offset"]
    scale = metadata["scale"]
    # Earth Search may retain the source offset on already harmonised COGs.
    result = raw.astype(np.float32) * scale + (0 if applied else offset)
    return np.where(raw == metadata["nodata"], np.nan, result)


def clear(scl):
    # Vegetation and non-vegetated land only. Water is also excluded.
    return (scl == 4) | (scl == 5)


def sufficient(valid, area):
    n = np.count_nonzero(area)
    return n > 0 and np.count_nonzero(valid & area) * 10 >= 9 * n


def ndvi(red, nir):
    total = nir + red
    return np.divide(
        nir - red,
        total,
        out=np.full(red.shape, np.nan, dtype=np.float32),
        where=(red >= 0) & (nir >= 0) & (total > 0),
    )


def change(before, after):
    site = after["site"] - before["site"]
    control = after["control"] - before["control"]
    return {
        "site": site,
        "control": control,
        "adjusted": site - control,
        "inner_adjusted": after["inner"] - before["inner"] - control,
    }


def composite(arrays, minimum=1):
    stack = np.stack(arrays)
    missing = np.isfinite(stack).sum(axis=0) < minimum
    # Avoid all-NaN reductions without modifying thread-global warning filters.
    stack[0][missing] = 0
    result = np.nanmedian(stack, axis=0)
    result[missing] = np.nan
    return result


def medians(index, masks):
    return {k: float(np.nanmedian(index[mask])) for k, mask in masks.items()}


def compare(first, last, masks):
    # Keep exactly the same ground in each half of a comparison.
    valid = np.isfinite(first) & np.isfinite(last)
    if not all(sufficient(valid, mask) for mask in masks.values()):
        raise ValueError("Insufficient common coverage")
    common = {k: valid & mask for k, mask in masks.items()}
    a, b = medians(first, common), medians(last, common)
    return {
        "before": a,
        "after": b,
        "change": change(a, b),
        "pixels": {k: int(mask.sum()) for k, mask in common.items()},
    }
