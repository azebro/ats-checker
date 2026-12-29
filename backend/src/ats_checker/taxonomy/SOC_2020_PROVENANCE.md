# UK Standard Occupational Classification 2020 data

## Source and version

The bundled occupation records are derived from the Office for National
Statistics (ONS), [SOC 2020 Volume 1: structure and descriptions of unit
groups](https://www.ons.gov.uk/methodology/classificationsandstandards/standardoccupationalclassificationsoc/soc2020/soc2020volume1structureanddescriptionsofunitgroups).
The ONS page identifies the structure and unit-group descriptions as SOC 2020
and provides them for download. The source archive used here is
[`soc2020volume1structureanddescriptionofunitgroupszip20260827.zip`](https://www.ons.gov.uk/file?uri=/methodology/classificationsandstandards/standardoccupationalclassificationsoc/soc2020/soc2020volume1structureanddescriptionsofunitgroups/soc2020volume1structureanddescriptionofunitgroupszip20260827.zip),
retrieved from ONS on 28 December 2026. The `20260827` suffix is the source
filename's date marker, not a separately asserted ONS version number.

The archive contains `SOC2020_volume1_descriptionofunitgroups.csv` and
`SOC2020_framework.csv`. The first file is the source for this data. Its
SHA-256 is
`49e11e54bc15cd6a1bdb2491cee144d4f4d7f890b373b195cc61dc5b30f75682`;
the enclosing archive's SHA-256 is
`2be0052413d9224690d4ab080cf8a5c4202e4e787620b644211222a418443cc5`.

## Transformation

The source CSV is decoded as Windows-1252. Keep only rows whose `SOC2020 Unit
Group` value is exactly four digits; this yields 412 unique unit groups.
`code` is copied from that field, `title` from `SOC2020\nGroup Title`, and
`description` from `Group Description`. Those title and description values are
copied as supplied, with surrounding whitespace trimmed; descriptions are not
generated or paraphrased. `group` is derived from the first digit of the four-
digit code, the SOC 2020 major-group number. Major-group names in
`uk_soc.py` are copied from the major-group rows' `SOC2020\nGroup Title`.

The selected fields are written as UTF-8 CSV with columns `code,title,group,
description`. The resulting file SHA-256 is
`de9004e3bf8ce35112e1ae6697ae4eee94a54753a2b58de954089859ee1e1039`.
The same normalized data is present at:

- `backend/data/taxonomy/uk_soc_2020.csv` for the data-directory loader.
- `backend/src/ats_checker/taxonomy/uk_soc_2020.csv` for the default
  `UKSOCIndex` fallback and packaged installations.

The two files are intended to remain byte-identical. The in-memory index uses
the packaged copy; the CSV loader continues to accept a caller-provided data
directory.

This provenance covers the SOC classification records only; it does not
validate any SOC-to-ESCO crosswalk mappings.

## Licence and attribution

ONS [website terms](https://www.ons.gov.uk/help/termsandconditions) state that
most ONS website content is Crown copyright and published under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/),
subject to listed exemptions. The source page links the archive as an ONS SOC
2020 download, and the archive contains no separate licence file. No
dataset-specific third-party notice was identified on the source page.
Preserve attribution when redistributing:

> Source: Office for National Statistics, *Standard Occupational
> Classification 2020, Volume 1: structure and descriptions of unit groups*.
> Licensed under the Open Government Licence v3.0.

This provenance record documents the source and conversion, not legal advice
or a determination about uses beyond the cited ONS terms.
