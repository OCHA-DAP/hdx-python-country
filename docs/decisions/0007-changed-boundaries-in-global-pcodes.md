# 0007: Leave p-codes blank in pipelines where boundaries have clearly changed

## Status

Accepted — 2026-12-31

## Context

The new global p-codes (0006, in PR #104) also bring in updated boundaries for some countries. A
legacy p-code is translated to the unit that replaced it, and names are matched to the unit that
now has that name. Neither says whether the area is the same. Figures collected for the 119 communes
of Burundi would otherwise be published against its 42 current ones.

The previous official boundaries were not available to compare with. We used:

| Boundaries | Source | Version |
| --- | --- | --- |
| Older | geoBoundaries gbOpen | Snapshot `1c423398df24...`, years 2006 to 2021 depending on country and level |
| Current | `cod-ab-<iso3>` datasets on HDX | Updated 18 December 2026 |

The older boundaries are unofficial, and some are rough or have wrong names.

## Decision

A unit has clearly changed if at least 25% of the old unit's area is now in other units, or at least
25% of the current unit's area came from other units. Pipelines list these units in `changed_pcodes`
in their configuration and leave their p-codes blank. Source names and figures are kept.

- Only the changed unit is left blank. The admin 1 of a changed admin 2 is kept, unless at least 25%
  of the admin 2 is now in another admin 1 (`changed_pcodes_other_admin1`).
- Units that changed less, or that are not known to have changed, keep their p-codes. Requiring an
  exact match was tried first. It left unchanged units blank, as redrawn lines are never identical.
- If a source starts to use the current boundaries, the rule applies only to earlier dates
  (`changed_pcodes_until`).
- Each pipeline lists only the countries for which its source uses the older boundaries. The names in the
  source are not enough to tell, as sources can have old names with figures for the current units (see
  DR Congo below).
- hdx-python-country does not do this, as whether a unit has changed depends on which boundaries the
  source uses.

The 265 units are in `0007/changed_pcodes.txt`. They were chosen as follows:

| Countries | Units | How they were chosen |
| --- | --- | --- |
| MOZ, MLI, MRT | 18, 44, 6 | Overlap of each old unit with the current unit that it is matched to |
| BDI | 46 | All 5 provinces, and communes of which no old commune covers more than 75% |
| CAF, ETH, KHM, MDG, PRY | 9, 8, 4, 2, 10 | Existing units that lost at least 25% to units that were added since the legacy p-codes |
| AGO | 79 | As above, and municipalities that kept less than 60% of the old one, as the older map is rough |
| VNM | 15 | Provinces in the source that were merged |
| COD | 23 | Existing units marked by the script below |
| GUF | 1 | Cayenne, from which Saint-Georges was split after 2016 with 61% of the area. There is no older map |

Not included:

- **Afghanistan.** About 67 districts look clearly changed (about 53,800 rows, mostly in ACLED), but
  the older map can't show that the others are the same. The previous official boundaries are needed.
- **WFP food prices.** A market is a point, so its p-code is right if the market is inside the current
  unit, however much the unit has changed. Only bad name matches were fixed there.
## DR Congo

23 territories and cities kept their name but were redrawn, eg. Kikwit, Goma and Kisangani, which are now
larger. The current units are made up of whole health zones, and some sources already used those areas:

| Source | Evidence | P-codes left blank |
| --- | --- | --- |
| ACLED | Has events in 13 small towns that are separate units only on the older map, eg. Kaoze | All 23 |
| WFP rainfall | Number of pixels matches the older areas, eg. Bandundu is about 367 km2, not 1,834 km2 | All 23 |
| EVE | All 23 differ by at least 25% from GAUL 2024 | All 23 |
| COD population | Figures are sums of health zones. 22 units have the same zones as now | Kolwezi, which has a population of 0 as it is counted in Mutshatsha |
| Operational presence | The health zones listed for each unit are in the same unit now | None |
| IPC | Population is the same multiple of the health zone totals for all units in a province | None |
| IOM DTM | Unclear | None |

## Checking the list

`0007/compare_boundaries.py` calculates both percentages for all units in 19 countries in the same
way, and writes `0007/changed_boundaries.csv`. It pairs each current unit with the overlapping old unit
that has the most similar name, or that covers most of it if no name is similar.

It agrees with 263 of the 265 units. The others are Quelimane (`MOZ.004.001`), which it paired with a
different old unit (Maquival), and Cayenne (`GUF.001`), which has no older map.

It also marks 615 units as changed that are not in the list. Most are not errors:

- 531 are in Ethiopia, or have a new name so are paired by area. The older map of Ethiopia (2016) has 74
  zones and predates the boundaries that sources use, eg. sources already have West Gondar. Data for a
  unit with a new name is already for the current unit.
- 84 are outside Ethiopia and have the same name as the old unit, or a similar one:

| Country | Units | Finding |
| --- | --- | --- |
| Angola | 17 | Malanje and Cacolo are clear. The others changed by 26% to 41% |
| Namibia | 13 | Unclear. Several show 100%, which suggests wrong names on the older map |
| Mauritania | 11 | Mostly small districts of Nouakchott, where the older map is rough |
| Georgia | 10 | Unclear. Most both lost and gained area, which suggests a rough map |
| Viet Nam | 8 | Real changes, as other provinces were merged into them, eg. Đà Nẵng. No p-codes are output for these at present |
| Djibouti | 6 | Unclear. The older map is too rough |
| Bolivia | 5 | Four are called Cercado, so were probably paired wrongly. Most other units are identical |
| Kyrgyzstan | 4 | Unclear. They are 25% to 48% |
| Others | 10 | Bangui, Koui, Ta Khmau, Gao, Bella Vista, Nanawa, Puerto Casado, Cotonou, Lago, and Kasaï-Central, which was paired wrongly |

Burkina Faso split three regions, but rows get the region from their province, so they are in the right
new region.

`Lago` (`MOZ.001.003`) is left out on purpose, as it only gained the area of Lake Niassa.

## Consequences

- Some rows lose p-codes. The pull request for each pipeline has the number of rows.
- The list is an estimate. Units near 25% could be misjudged, and it should be recalculated with the
  previous official boundaries once they are available.
- New versions of the global p-codes can change boundaries again, so the comparison has to be repeated
  for them.
- Pipelines need no boundary files at run time, but the lists have to be maintained in each one.
