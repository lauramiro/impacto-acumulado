# Spring greenness at three Andalusian solar plants

**Question.** How did spring vegetation greenness change inside three built solar plants, compared with nearby farmland of the same type?

**Answer.** Only Las Quinientas shows a drop larger than its earlier year-to-year variation, and it had gone by 2026. Dulcinea and Aljarafe show no clear change.

**Data.** I matched BOE plans to regional energy map points, aerial photographs and dated Sentinel-2 images of the works, then traced the visible panel blocks by hand. The traces fall 6.0%, 22.8% and 18.8% below the declared areas. [Site evidence and exclusions](sources.md#identifying-the-three-sites) document the gaps. Imagery is Sentinel-2 L2A from January 2018 to May 2026.

**Method.** I kept scenes with at least 90% clear pixels over both the site and a ring from 500 m to 2 km around it, without water, built-up land or other known plants. NDVI, from near infrared and red reflectance at 10 m, is the median within each month and then across March, April and May. I compared the medians of all complete springs before and after construction, for the site and for ring pixels in its CORINE 2018 farm class. The adjusted change is the site change minus the field change.

| Site | Springs before / after | Site change | Field change | Adjusted change | Range leaving out one spring |
|---|---|---:|---:|---:|---:|
| Las Quinientas | 3 / 4 | −0.209 | −0.002 | −0.207 | −0.272 to −0.142 |
| Dulcinea | 2 / 3 | +0.198 | +0.140 | +0.058 | −0.110 to +0.227 |
| Aljarafe | 3 / 2 | +0.099 | −0.008 | +0.107 | −0.013 to +0.182 |

**Is it more than normal variation?** Before the works, the yearly gap between site and fields already moved within these ranges.

| Site | Gap before works | Gaps with panels |
|---|---|---|
| Las Quinientas | +0.049 to +0.230 | −0.172 (2022), −0.170 (2023), −0.057 (2024), +0.211 (2026) |
| Dulcinea | −0.240 to +0.097 | −0.013 (2024), −0.118 (2025), +0.111 (2026) |
| Aljarafe | −0.239 to +0.151 | −0.013 (2025), −0.036 (2026) |

**Why not just two years?** Comparing the last spring before works with the first full spring after gives −0.449, +0.240 and +0.156 against the whole ring. Those figures lean on the crop of one year: at Las Quinientas the same measure moved by +0.253 between 2019 and 2020, before any works. Pooling all dates instead of weighting months equally shrinks them to −0.087, +0.030 and +0.019. Moving the boundary 10 m inward changes them by less than 0.01.

**Limits.** Two or three earlier springs give a rough range, not a statistical test, and cannot establish parallel trends. One date can stand for a month. A pixel mixes panels, shadow, soil and plants. Weather is shown but not adjusted for. Crops, irrigation and ground management were not measured. The results do not isolate an effect of construction, do not assess biodiversity, soil quality or legality, and do not represent other plants.

**Next steps.** Several matched control fields per site, crop declarations to separate rotation from construction, and more plants. Later: deep learning, automatic plant detection, wind farms and a map layer.

[Reproduce the export](../README.md#sentinel-2-pilot) · [Sources, credits and processing](sources.md#sentinel-2-pilot)
