from datetime import date, timedelta

import numpy as np
import pytest

from impacto.satellite.history import history, match_land, seasonal_weather, study_years
from impacto.satellite.metrics import (
    clear,
    compare,
    composite,
    ndvi,
    offset_known,
    reflectance,
    sufficient,
)


@pytest.mark.parametrize(
    "applied,offset,dn",
    [
        (False, 0, 2000),  # pre-04.00, unmodified
        (False, -0.1, 3000),  # 04.00 with offset still to apply
        (True, -0.1, 2000),  # harmonised COG retaining the source offset
        (True, 0, 2000),
    ],
)
def test_reflectance_once_per_asset(applied, offset, dn):
    item = {
        "properties": {"earthsearch:boa_offset_applied": applied},
        "assets": {
            "red": {"raster:bands": [{"scale": 0.0001, "offset": offset, "nodata": 0}]},
            "nir": {"raster:bands": [{"scale": 0.0002, "offset": 0, "nodata": 0}]},
        },
    }
    np.testing.assert_allclose(
        reflectance(np.array([dn, 0]), item, "red"), [0.2, np.nan], atol=1e-7
    )
    np.testing.assert_allclose(reflectance(np.array([2000]), item, "nir"), [0.4])
    item["properties"]["earthsearch:boa_offset_applied"] = None
    with pytest.raises(TypeError):
        reflectance(np.array([dn]), item, "red")


@pytest.mark.parametrize(
    "applied,offset,known",
    [(True, -0.1, True), (False, 0, True), (False, -0.1, False), (None, 0, False)],
)
def test_scene_with_contradictory_offset_is_not_used(applied, offset, known):
    band = {"raster:bands": [{"scale": 0.0001, "offset": offset, "nodata": 0}]}
    item = {
        "properties": {"earthsearch:boa_offset_applied": applied},
        "assets": dict.fromkeys(("red", "green", "blue", "nir"), band),
    }
    assert offset_known(item) is known


def test_study_years_follow_one_rule():
    ids = "S2A_X_20221227_0", "S2A_X_20230814_0", "S2A_X_20231222_0"
    assert study_years(ids) == (2022, 2024)
    assert study_years(("S2A_X_20220201_0", *ids[1:2], "S2A_X_20240201_0")) == (2021, 2024)
    with pytest.raises(ValueError, match="order"):
        study_years(ids[::-1])


def test_scl_excludes_shadow_water_cloud_and_snow_and_threshold_is_local():
    np.testing.assert_array_equal(np.flatnonzero(clear(np.arange(12))), [4, 5])
    site = np.array([[True] * 10, [False] * 10])
    valid = clear(np.array([[4] * 8 + [5, 9], [5] * 8 + [3, 8]]))
    assert sufficient(valid, site)
    assert not sufficient(valid, ~site)
    assert not sufficient(valid, np.zeros_like(site))


def test_ndvi_and_invalid_observations():
    red = np.array([0.1, 0.3, 0, 0, -0.1, np.nan])
    nir = np.array([0.3, 0.1, 0, 0.2, 0.2, 0.3])
    np.testing.assert_allclose(ndvi(red, nir), [0.5, -0.5, np.nan, 1, np.nan, np.nan])


def test_months_get_equal_weight_and_missing_is_not_zero():
    march = np.array([0.9, np.nan, 0.4])
    april = np.array([0.8, np.nan, np.nan])
    may = composite([np.array([v, 0.1, 0.8]) for v in [0.1, 0.2, 0.3]])
    np.testing.assert_allclose(composite([march, april, may], minimum=2), [0.8, np.nan, 0.6])


def test_control_is_change_of_medians_over_common_pixels():
    site = np.array([[True] * 10, [False] * 10])
    inner = site.copy()
    inner[:, 0] = False
    masks = {"site": site, "control": ~site, "inner": inner}
    a = np.array([[0.9] + [0.6] * 4 + [0.2] * 5, [0.5] * 10])
    b = np.array([[np.nan] + [0.1] * 9, [0.3] * 10])
    out = compare(a, b, masks)
    assert out["pixels"] == {"site": 9, "control": 10, "inner": 9}
    assert out["change"] == pytest.approx(
        {"site": -0.1, "control": -0.2, "adjusted": 0.1, "inner_adjusted": 0.1}
    )
    b[0, 1] = np.nan
    with pytest.raises(ValueError, match="coverage"):
        compare(a, b, masks)


def test_weather_keeps_leap_day_and_march_apart():
    days = [(date(2019, 10, 1) + timedelta(days=i)).isoformat() for i in range(244)]
    assert days[-1] == "2020-05-31"
    records = {
        "time": days,
        "rain_sum": [1] * 152 + [2] * 92,
        "temperature_2m_mean": [0] * 152 + [10] * 46 + [20] * 46,
    }
    data = {"daily": records, "daily_units": {"rain_sum": "mm", "temperature_2m_mean": "°C"}}
    assert seasonal_weather(data, [2020])[2020] == {
        "previous_rain_mm": 152,
        "rain_mm": 184,
        "temperature_c": 15,
    }
    records["rain_sum"][200] = None
    with pytest.raises(ValueError, match="Invalid weather"):
        seasonal_weather(data, [2020])
    records["rain_sum"][200] = 2
    for values in records.values():
        values.pop(151)
    with pytest.raises(ValueError, match="2020-02-29"):
        seasonal_weather(data, [2020])


def test_matching_uses_prior_class_and_eligible_ring_only():
    land = np.array([211, 211, 211, 212, 211, 211, 121, 211])
    site = np.arange(len(land)) < 2
    ring = np.arange(len(land)) >= 3
    mask, info = match_land(land, site, ring)
    assert info == {"code": 211, "site_pct": 100, "ring_pct": 60, "pixels": 3}
    assert np.flatnonzero(mask).tolist() == [4, 5, 7]
    with pytest.raises(ValueError, match="Insufficient"):
        match_land(land, site, ring & (np.arange(len(land)) > 5))
    land[0] = 212
    with pytest.raises(ValueError, match="dominant"):
        match_land(land, site, ring)


def test_multiple_springs_skip_transition_and_incomplete_years():
    masks = {
        "site": np.array([True, False, False]),
        "control": np.array([False, True, True]),
        "matched": np.array([False, True, False]),
    }
    seasons = {
        y: np.array([v, 0.2, 0.4])
        for y, v in [(2018, 0.2), (2020, 0.8), (2021, 0.95), (2022, 0.4), (2023, 0.5)]
    }
    weather = {y: {"rain_mm": 10} for y in range(2018, 2024)}
    missing = {y: ([4] if y == 2019 else []) for y in weather}
    result = history(seasons, missing, weather, masks, 2020, 2022)
    assert result["annual"][1]["ndvi"] is None
    assert result["annual"][3]["phase"] == "transition"
    assert result["before"]["years"] == [2018, 2020]
    assert result["after"]["years"] == [2022, 2023]
    assert result["change"]["adjusted_matched"] == pytest.approx(-0.05)
    # Gaps with the field are 0 and 0.6 before, then 0.2 and 0.3.
    assert result["gaps"] == {
        "before_range": pytest.approx([0, 0.6]),
        "below": 0,
        "within": 2,
        "above": 0,
    }
    assert [r["year"] for r in result["leave_one_out"]] == [2018, 2020, 2022, 2023]
    assert result["leave_one_out"][1]["adjusted_matched"] == pytest.approx(0.25)
    seasons[2022][1] = np.nan
    with pytest.raises(ValueError, match="common pixels"):
        history(seasons, missing, weather, masks, 2020, 2022)
