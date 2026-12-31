# 0006: Use the new global P-code format and translate legacy codes with the Legacy P-Code column

## Status

Accepted — 2026-12-09

Figures recalculated 2026-12-30 with the 18 December 2026 dataset.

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

Old codes cannot be derived from new ones. Where `Legacy P-Code` equals an old code, rebuilding
the new code structurally from the old one (old lengths, 3-digit groups) matches for 62% of admin
1, 55% of admin 2, 21% of admin 3 and 1.5% of admin 4 codes; 78 of 110 countries differ somewhere.

`Legacy P-Code` is not a clean key:

- Some countries hold source ids (DZA admin 1 `-10489092`, AGO admin 1 `BGO`, EGY `1`).
- Of 438,976 old rows, 185,426 are at country levels absent from the new file (eg. PRY admin 4).
  Of the remaining 253,550, the column covers 245,834 (97.0%, up from 94.3% on 9 Dec). Of the 7,716
  missing, 6,108 are EGY and 739 PAK.
- For admin 1 and 2 it covers 22,244 of 23,414 old codes (95.0%, up from 82.1% on 9 Dec). The
  largest gaps are EGY 392, AGO 179, PAK 162, NAM 107, BEN 78, PAN 76, SWZ 55, DZA 48.
- 269 admin 1/2 values are duplicated (70 within a country) and some are placeholders (`1`, `1_11`).

A join of old to new rows on country, level, name and mapped parent would add 792 rows (97.3%
total). Tested against rows the column already maps, it is wrong for 3 of 51,608 at admin 3 and none
at admin 1, 2 and 4.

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
  Values not matching the old format (`^[A-Za-z]{2,3}\d[A-Za-z0-9]*$`, which allows IRQ `IQG08Q02` and
  MMR `MMR015S002`) are skipped, and a legacy code shared
  by more than one p-code in a country is ambiguous, logged, and never resolved.
- `get_pcode` resolves legacy codes in `admin_name_mappings` values and in input names. Unknown
  mapped codes are ignored instead of raising `KeyError`.
- Legacy length repair (zero padding, country prefix, parent-based admin 2 repair) is kept for
  legacy inputs. It runs on the legacy codes and formats (`load_legacy_pcodes`,
  `load_legacy_pcode_formats`, which now default to the `legacy_*` resources) and the repaired code is
  then translated. A legacy code not in the column returns no match.
- Dotted inputs are only ever new codes. Undotted inputs can be a legacy code or a new code without
  dots. Order: exact new code, exact legacy code, then legacy length repair (translated) and the
  structural new code together. If those two give different p-codes, the one under the given parent
  is returned. If there is no parent or it does not decide, there is no match. `get_pcode` then logs
  a warning with both readings. `convert_admin_pcode_length` does not log, so that callers such as
  `complete_admins` can use the name instead and report the outcome (see `get_ambiguous_pcodes`).
- If the legacy reading (exact or repaired) is a known legacy code that the column does not
  translate, or that more than one new code shares, the new reading is returned only if it is under
  the given parent, otherwise there is no match. At admin 1 there is never a match, as the parent is
  just the country. Eg. `DZA001` is legacy `DZ001` (Adrar, `DZA.005`), but was read as `DZA.001`
  (Ouled Djellal). `get_untranslatable_legacy_pcode` returns the legacy code (`DZ001`) so that
  callers can report it. This was added on 30 December, after the simulation below.
  With legacy codes and formats loaded and no parent, running every fixture code gave:

  | Input | Result | Admin 1 before | Admin 1 after | Admin 2 before | Admin 2 after |
  | --- | --- | --- | --- | --- | --- |
  | Untranslatable legacy code, prefix swapped | Wrong | 56 | 0 | 3 | 0 |
  | New code without dots | No match | 324 | 441 | 3,121 | 3,657 |

  Supplying the correct parent recovers all 536 admin 2 codes lost, and lets back 1 of the 3
  wrong matches (in MAR).

  Most of the new codes lost need a zero removed as well as the prefix swapped to be read as legacy
  (eg. `EGY001001` as `EG0101`). They are treated like the translatable ones above.
- 43 admin 1/2 legacy codes are also the undotted form of a different new code (eg. `MMR015006` is
  legacy for `MMR.015.004`, but reads as `MMR.015.006`). These are read as legacy, as only the source
  can say which is meant.

  Simulating admin 2 inputs from the fixtures without a parent (26,256 new codes without dots and
  21,334 legacy codes with prefix swapped) gave:

  | Input | Result | Structural first | Legacy first | No match if they differ |
  | --- | --- | --- | --- | --- |
  | New code without dots | Wrong | 43 | 3,164 | 43 |
  | | No match | 0 | 0 | 3,121 |
  | Legacy code, prefix swapped | Wrong | 1,450 | 1 | 1 |
  | | No match | 1,153 | 1,153 | 2,602 |

  Legacy first was the original choice (9 December). It was replaced on 30 December because a missing
  match is logged and can be resolved by name, whereas a wrong one is silent. Of the 3,164 wrong
  matches, 2,598 had a different parent from the right p-code, so a correct parent resolves them.

## Consequences

- Pipelines that publish p-codes output new codes; consumers keyed on legacy codes need checking.
- Old mappings and legacy-coded inputs keep working where the column translates them (97.0% of
  mappable old codes). The rest, mostly EGY, PAK, AGO and SLE, return no match until the column is
  completed upstream.
- Legacy repair needs the legacy files loaded; without them only exact legacy codes in the column
  resolve. The parent check uses the parent's legacy codes and is skipped for countries where it
  has none.
- New codes stored from an earlier dataset version can point to a different place after an update, so
  stored codes need the dataset version alongside them.
- If `Legacy P-Code` is dropped from the file, only new codes resolve.
- Parent codes passed to `get_pcode` and used in `admin_name_mappings` keys (`AF01|Name`) must be
  new codes; legacy parents are not translated.
- Legacy codes with a swapped prefix that are also a new code without dots (1,449 at admin 2) need a
  parent or name to match.
- Legacy codes with an extra zero that can be read as two known codes return no match, so the name can
  be used instead. For example, ARM `AM0101` is `AM011` (Yerevan) or `AM101` (Yeghegnadzor).
  Simulating an extra zero in one part of each admin 2 code changed 666 wrong and 666 right matches
  of 40,542 to no match. Codes with a missing zero are not checked in this way.
- Admin levels absent from the new file (eg. PRY admin 4) have no new codes to translate to.
