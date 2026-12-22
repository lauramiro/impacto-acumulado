"""Annual spring estimates, fixed controls and seasonal weather summaries."""

from datetime import date, timedelta
from statistics import fmean, median

import numpy as np

from .metrics import medians, sufficient


def seasonal_weather(data, years):
    """Use complete UTC days. Keep preceding rainfall separate from spring."""
    daily = data["daily"]
    if (
        data["daily_units"]["rain_sum"] != "mm"
        or data["daily_units"]["temperature_2m_mean"] != "°C"
    ):
        raise ValueError("Unexpected ERA5 units")
    records = {}
    for day, mm, c in zip(
        daily["time"], daily["rain_sum"], daily["temperature_2m_mean"], strict=True
    ):
        if day in records or mm is None or c is None or not np.isfinite([mm, c]).all() or mm < 0:
            raise ValueError(f"Invalid weather record for {day}")
        records[day] = (mm, c)

    def interval(start, end):
        for i in range((end - start).days):
            key = (start + timedelta(days=i)).isoformat()
            if key not in records:
                raise ValueError(f"Missing ERA5 day {key}")
            yield records[key]

    out = {}
    for year in years:
        march = date(year, 3, 1)
        previous = interval(date(year - 1, 10, 1), march)
        spring = list(interval(march, date(year, 6, 1)))
        out[year] = {
            "previous_rain_mm": round(sum(mm for mm, _ in previous), 1),
            "rain_mm": round(sum(mm for mm, _ in spring), 1),
            "temperature_c": round(fmean(c for _, c in spring), 2),
        }
    return out


def match_land(classes, site, ring):
    """Require one unambiguous pre-works agricultural class on the footprint."""
    codes, counts = np.unique(classes[site], return_counts=True)
    code = int(codes[counts.argmax()])
    share = float((classes[site] == code).mean())
    if code not in (211, 212) or share < 0.95:
        raise ValueError("No dominant 2018 agricultural class")
    matched = ring & (classes == code)
    if matched.sum() < site.sum():
        raise ValueError("Insufficient agricultural comparison area")
    return matched, {
        "code": code,
        "site_pct": round(100 * share, 3),
        "ring_pct": round(100 * float(matched.sum() / ring.sum()), 3),
        "pixels": int(matched.sum()),
    }


def period(rows, phase, *, minimum=2):
    valid = [r for r in rows if r["phase"] == phase and r["ndvi"] is not None]
    if len(valid) < minimum:
        raise ValueError(f"Fewer than two complete {phase} springs")
    return {
        "years": [r["year"] for r in valid],
        "median": {k: median(r["ndvi"][k] for r in valid) for k in ("site", "control", "matched")},
        "median_absolute_gap": {
            k: median(abs(r["ndvi"]["site"] - r["ndvi"][k]) for r in valid)
            for k in ("control", "matched")
        },
    }


def difference(a, b):
    change = {k: b["median"][k] - v for k, v in a["median"].items()}
    return {
        **change,
        "adjusted": change["site"] - change["control"],
        "adjusted_matched": change["site"] - change["matched"],
    }


def study_years(checks):
    """One rule for every site: last spring before works, first spring after panels.

    The checks are the last scene without works, the first with works and the first
    with panels. Scene IDs carry the acquisition date.
    """
    last_without, first_works, panels = (date.fromisoformat(c.split("_")[2]) for c in checks)
    if not last_without < first_works <= panels:
        raise ValueError("Visual checks out of order")
    before = last_without.year if last_without.month > 5 else last_without.year - 1
    after = panels.year if panels.month < 3 else panels.year + 1
    return before, after


def gaps(rows):
    """Place each later site-minus-field gap against the range seen before works."""
    values = {
        phase: [
            r["ndvi"]["site"] - r["ndvi"]["matched"]
            for r in rows
            if r["phase"] == phase and r["ndvi"] is not None
        ]
        for phase in ("before", "after")
    }
    low, high = min(values["before"]), max(values["before"])
    return {
        "before_range": [low, high],
        "below": sum(v < low for v in values["after"]),
        "within": sum(low <= v <= high for v in values["after"]),
        "above": sum(v > high for v in values["after"]),
    }


def history(seasons, missing, weather, masks, before_year, after_year):
    # The multi-year comparison holds ground fixed across all complete springs.
    valid = np.logical_and.reduce([np.isfinite(index) for index in seasons.values()])
    if not all(sufficient(valid, m) for m in masks.values()):
        raise ValueError("Insufficient common pixels across springs")
    common = {k: valid & m for k, m in masks.items()}
    rows = []
    for year, climate in weather.items():
        phase = "before" if year <= before_year else "after" if year >= after_year else "transition"
        rows.append(
            {
                "year": year,
                "phase": phase,
                "missing_months": missing[year],
                **climate,
                "ndvi": medians(seasons[year], common) if year in seasons else None,
            }
        )
    a, b = period(rows, "before"), period(rows, "after")
    # Keep the masks fixed for this sensitivity check, even when a period
    # is reduced to just one spring. Never use a transition year to fill a gap.
    omitted = []
    for year in a["years"] + b["years"]:
        subset = [r for r in rows if r["year"] != year]
        delta = difference(period(subset, "before", minimum=1), period(subset, "after", minimum=1))
        omitted.append({"year": year, "adjusted_matched": delta["adjusted_matched"]})
    return {
        "annual": rows,
        "before": a,
        "after": b,
        "pixels": {k: int(m.sum()) for k, m in common.items()},
        "change": difference(a, b),
        "gaps": gaps(rows),
        "leave_one_out": omitted,
    }
