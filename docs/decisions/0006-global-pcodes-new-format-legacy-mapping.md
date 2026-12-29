# 0006: Use the new global P-code format and translate legacy codes with the Legacy P-Code column

## Status

Accepted — 2026-12-09

Coverage figures updated 2026-12-30 for the 18 December 2026 dataset. Figures marked (9 Dec) were
not recalculated.

## Context

The HDX global P-codes dataset changed format. `P-Code` is now dotted (`ABW.001`,
`COD.011.001.002`) and a new `Legacy P-Code` column holds the old code (`CD510102`). The old
codes no longer appear as `P-Code`, so existing `admin_name_mappings` values and p-codes in
source data stopped resolving (`get_pcode` raised `KeyError: 'CD510102'`).

The new codes come from the COD-AB "next" schema (launch planned for 2027, COD-210). The
`adm{n}_pcode` column description in the COD site's global layers
(`global/adm2-polygons/collection.json` at https://source.coop/hdx/cod-site) reads:

> OCHA P-code. Format: ISO3 country prefix, dot delimiter, 3-digit zero-padded integer groups
> (e.g., AFG, AFG.001, AFG.001.012). See P-code format.

All 394,130 rows of `global_pcodes.csv` (admin 1-4) follow this, with the prefix equal to
`Location`. The referenced "P-code format" definition was not found and it is unknown whether
`Legacy P-Code` will remain in the HDX file.

The old files are kept in the dataset as `legacy_global_pcodes.csv`,
`legacy_global_pcodes_adm_1_2.csv` and `legacy_global_pcode_lengths.csv` (114 countries).

Old codes cannot be derived from new ones (9 Dec). Where `Legacy P-Code` equals an old code, rebuilding
the new code structurally from the old one (old lengths, 3-digit groups) matches for 70% of admin
1, 62% of admin 2, 20% of admin 3 and 1.5% of admin 4 codes; 61 of 90 countries differ somewhere.

`Legacy P-Code` is not a clean key:

- Some countries hold source ids (DZA admin 1 `-10489092`, AGO admin 1 `BGO`, EGY `1`).
- Of 438,976 old rows, 185,426 are at country levels absent from the new file (eg. PRY admin 4).
  Of the remaining 253,550, the column covers 245,835 (97.0%, up from 94.3% on 9 Dec). Of the 7,715
  missing, 6,108 are EGY and 739 PAK.
- For admin 1 and 2 it covers 22,286 of 23,456 old codes (95.0%, up from 82.1% on 9 Dec). The
  largest gaps are EGY 392, AGO 179, PAK 162, NAM 107, BEN 78, PAN 76, SWZ 55, DZA 48.
- 51 values are duplicated within a country and admin level and some are placeholders (`1`, `1_11`).

A join of old to new rows on country, level, name and mapped parent would have added 6,311 rows
(9 Dec, 96.8% total), with about 0.4% wrong at admin 2 when tested against rows the column already
maps. The 18 December update now covers more than that join would have.

New codes are not stable between dataset versions. On 18 December AZE, ISL, ROU, RUS and SYC were
restructured: the old admin 1 level was dropped and its codes were reused (`AZE.001` was
Absheron-Khizi Economic Region and is now Baku).

## Decision

- `AdminLevel` returns the new dotted p-codes.
- New p-codes are standardised structurally (`convert_new_pcode`): upper case, dots inserted,
  short groups padded (`COD011001002`, `COD.11.1.2`). There is no per-country length data and no
  parent-based repair, because the format is fixed and unambiguous.
- Legacy codes are translated using the `Legacy P-Code` column only. No second mapping layer is
  added: it is Max's mapping, a name join would be a guess, and it needs its own maintenance.
  Values not matching the old format (`^[A-Za-z]{2,3}\d+$`) are skipped, and a legacy code shared
  by more than one p-code in a country is ambiguous, logged, and never resolved.
- `get_pcode` resolves legacy codes in `admin_name_mappings` values and in input names. Unknown
  mapped codes are ignored instead of raising `KeyError`.
- Legacy length repair (zero padding, country prefix, parent-based admin 2 repair) is kept for
  legacy inputs. It runs on the legacy codes and formats (`load_legacy_pcodes`,
  `load_legacy_pcode_formats`, which now default to the `legacy_*` resources) and the repaired code is
  then translated. A legacy code not in the column returns no match.
- Undotted inputs are tried as legacy codes before being read structurally as new codes. Order:
  exact new code, exact legacy code, legacy length repair (translated), structural new code.
  Dotted inputs are only ever new codes. Undotted strings can be both: 43 admin 1/2 legacy codes
  differ from their structural reading (eg. `MMR015006` is legacy for `MMR.015.004`, but reads as
  `MMR.015.006`). Simulating 73,398 admin 2 inputs from the fixtures (new codes without dots, and
  legacy codes with prefix swapped or a zero added or dropped) gave (9 Dec):

  | Input | Structural first, wrong | Legacy first, wrong |
  | --- | --- | --- |
  | New code without dots | 43 | 1,700 |
  | Legacy code, prefix swapped | 274 | 1 |

  Legacy first was chosen because old data is the likelier source of undotted inputs, and new
  codes are published with dots. A caller with undotted new codes should add the dots.

## Consequences

- Pipelines that publish p-codes output new codes; consumers keyed on legacy codes need checking.
- Old mappings and legacy-coded inputs keep working where the column translates them (97.0% of
  mappable old codes). The rest, mostly EGY, PAK, AGO and SLE, return no match until the column is
  completed upstream.
- Legacy repair needs the legacy files loaded; without them only exact legacy codes in the column
  resolve. Parent lists for it must hold legacy codes (`AdminLevel.legacy_pcodes`).
- New codes stored from an earlier dataset version can point to a different place after an update, so
  stored codes need the dataset version alongside them.
- If `Legacy P-Code` is dropped from the file, only new codes resolve.
- Parent codes passed to `get_pcode` and used in `admin_name_mappings` keys (`AF01|Name`) must be
  new codes; legacy parents are not translated.
- Admin levels absent from the new file (eg. PRY admin 4) have no new codes to translate to.
