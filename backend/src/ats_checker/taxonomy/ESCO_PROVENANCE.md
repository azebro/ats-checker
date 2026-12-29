# ESCO skills snapshot

The bundled CSV is an English-language adaptation of the European Commission's
[ESCO v1.2.1](https://esco.ec.europa.eu/en/news/esco-v121-live), retrieved on
28 December 2026 from the [ESCO Web Services API](https://ec.europa.eu/esco/api/doc/esco_api_doc.html).
It contains 13,939 skills, the total returned by the versioned API's
`type=skill` search and reported on the [ESCO skills page](https://esco.ec.europa.eu/uk/node/557).

`backend/scripts/import_esco.py` requests `selectedVersion=v1.2.1`, English,
and non-obsolete records. It enumerates skill URIs from search and joins them
to the skills-scheme resource listing, checking totals, duplicates and the
complete URI set. The resource listing also includes entries not returned by
the skill search; those are excluded. API page failures may be retried using
smaller pages; completed pages can be cached locally. Rebuilding requires
network access and may produce a different hash if the upstream API changes.

For each selected record, the importer retains its URI, English preferred
label, English alternative labels, skill-type title and English description.
It collapses whitespace in labels and descriptions, encodes alternative labels as JSON arrays,
sorts by URI, and writes UTF-8 CSV. The `category` field represents the broad
ESCO skill type, not a subject area or a relationship between concepts.

The packaged CSV and `backend/data/taxonomy/esco_skills.csv` are identical;
their SHA-256 is
`3a925562813b8d545b45b6e08a5c542255880ebcab9a967e5e38e4d693b732ad`.
The original API responses are not bundled. Caller-provided CSVs may use
legacy pipe-separated alternative labels instead.

Source: European Commission, *European Skills, Competences, Qualifications
and Occupations (ESCO), v1.2.1*, adapted as described above.
The [ESCO copyright notice](https://esco.ec.europa.eu/en/copyright-notice-esco-skills-competences)
states that EU-owned Europa content is generally licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) unless otherwise
indicated, and identifies other sources and terms, including O*NET and
CC BY-SA material. Per the page checked on 28 December 2026, it says the skill
hierarchy is partially based on O*NET OnLine (USDOL/ETA, CC BY 4.0) and the
Government of Canada Skills and Knowledge Checklist/glossary (no licence stated
there), and that the transversal-skills hierarchy is based on a literature
review including Bertelsmann Stiftung's Kompetenz- und Berufekarten (CC BY-SA
4.0), Ziegler/ROC Institute, OECD publications, the German BA Kompetenzenkatalog
and Austria's AMS taxonomy (no terms stated there). It does not say whether any
skill record, label or description in this extract copies or incorporates that
material rather than being informed by it. That applicability is unresolved and
may require clarification from ESCO or counsel for redistribution; this notice
is not legal clearance.
