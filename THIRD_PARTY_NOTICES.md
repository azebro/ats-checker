# Third-party materials and open review items

The project declares **AGPL-3.0-only** in its root licence. This inventory
records repository evidence and upstream-published licence information; it is
not legal advice, a complete software bill of materials, or a conclusion that
the project or any deployment is cleared for redistribution. Do not treat
package metadata alone as verification of every file in a package.

## Python runtime dependencies

Versions below are those resolved in `backend/uv.lock` (including environment-
specific CPU PyTorch wheels). Licence labels are upstream declarations on the
linked exact-release pages or official repositories, except where noted.
Preserve the applicable upstream copyright and licence notices when
redistributing those components.

| Upstream-declared licence | Locked direct packages |
| --- | --- |
| MIT | [alembic 1.18.4](https://pypi.org/project/alembic/1.18.4/), [azure-identity 1.25.3](https://pypi.org/project/azure-identity/1.25.3/), [azure-keyvault-secrets 4.10.0](https://pypi.org/project/azure-keyvault-secrets/4.10.0/), [azure-monitor-opentelemetry 1.8.7](https://pypi.org/project/azure-monitor-opentelemetry/1.8.7/), [azure-servicebus 7.14.3](https://pypi.org/project/azure-servicebus/7.14.3/), [azure-storage-blob 12.28.0](https://pypi.org/project/azure-storage-blob/12.28.0/), [charset-normalizer 3.4.7](https://pypi.org/project/charset-normalizer/3.4.7/), [docling 2.86.0](https://pypi.org/project/docling/2.86.0/), [fastapi 0.135.3](https://pypi.org/project/fastapi/0.135.3/), [langdetect 1.0.9](https://pypi.org/project/langdetect/1.0.9/), [pydantic 2.12.5](https://pypi.org/project/pydantic/2.12.5/), [pydantic-settings 2.13.1](https://pypi.org/project/pydantic-settings/2.13.1/), [pyodbc 5.3.0](https://pypi.org/project/pyodbc/5.3.0/), [python-magic 0.4.27](https://pypi.org/project/python-magic/0.4.27/), [rapidfuzz 3.14.5](https://pypi.org/project/rapidfuzz/3.14.5/), [SQLAlchemy 2.0.49](https://pypi.org/project/SQLAlchemy/2.0.49/) |
| Apache-2.0 | [openai 2.31.0](https://pypi.org/project/openai/2.31.0/), [opentelemetry-api 1.40.0](https://pypi.org/project/opentelemetry-api/1.40.0/), [opentelemetry-sdk 1.40.0](https://pypi.org/project/opentelemetry-sdk/1.40.0/), [python-multipart 0.0.26](https://pypi.org/project/python-multipart/0.0.26/), [sentence-transformers 5.4.0](https://pypi.org/project/sentence-transformers/5.4.0/) |
| BSD-3-Clause / BSD | [Click 8.3.2](https://pypi.org/project/click/8.3.2/), [torch 2.11.0 / 2.11.0+cpu](https://github.com/pytorch/pytorch), [torchvision 0.26.0 / 0.26.0+cpu](https://github.com/pytorch/vision), [Uvicorn 0.44.0](https://pypi.org/project/uvicorn/0.44.0/) |
| AGPL-3.0 or Artifex commercial licence | [PyMuPDF 1.27.2.2](https://pypi.org/project/PyMuPDF/1.27.2.2/) and [PyMuPDF4LLM 1.27.2.2](https://pypi.org/project/pymupdf4llm/1.27.2.2/); see [PyMuPDF licensing](https://pymupdf.io/licensing) |

The Azure SDK's official [Python repository](https://github.com/Azure/azure-sdk-for-python)
uses MIT licensing; PyPI metadata for `azure-identity` and `azure-servicebus`
does not itself state a licence expression. Confirm the exact release notices
from the artifacts used in any distribution. The PyMuPDF packages' published
dual-licence option does not establish which terms apply to a particular use.
The project's AGPL selection is recorded above, not re-evaluated here; resolve
any dependency, combination, network-use, and redistribution questions before
shipping.

`surya-ocr 0.17.1` is an **optional** dependency in the `gpu` extra, not part of
the backend Dockerfile's `uv sync --no-dev` install. Its [exact PyPI release
metadata](https://pypi.org/project/surya-ocr/0.17.1/) declares the code
GPL-3.0-or-later. The same release description says its model weights use a
modified AI Pubs Open Rail-M licence, free for research, personal use, and
startups below its stated $2 million funding/revenue thresholds, and that
weights download automatically when used. See the [upstream project](https://github.com/VikParuchuri/surya).
That is a separate, conditional model-weights term; the exact downloaded
checkpoint and any applicable commercial permission are not pinned or verified
here. Installing the optional feature or redistributing those weights needs a
separate review.

For the locked Docling 2.86.0 release, the PDF pipeline can download
the [Heron layout model](https://huggingface.co/docling-project/docling-layout-heron)
at revision `8f39ad3c0b4c58e9c2d2c84a38465abf757272d8`, pinned by this
project, and
[TableFormer artifacts](https://huggingface.co/docling-project/docling-models)
from the `v2.3.0` tag. The respective model cards declare Apache-2.0 and
Apache-2.0/CDLA-Permissive-2.0. Depending on the selected OCR backend,
[RapidOCR assets](https://modelscope.cn/models/RapidAI/RapidOCR) may also be
downloaded from the `v3.5.0` tag. The
[RapidOCR model licence notice](https://github.com/RapidAI/RapidOCR/blob/main/python/MODEL_LICENSES.md)
declares models in its current registry Apache-2.0, including PP-OCRv4 and the
legacy classification model, but explicitly excludes fonts and dictionaries.
The current registry uses different artifact names and versions. A SHA-256
comparison (checked 28 December 2026) used ModelScope's file-listing metadata
for tag `v3.5.0` ([det](https://www.modelscope.cn/api/v1/models/RapidAI/RapidOCR/repo/files?Revision=v3.5.0&Root=onnx/PP-OCRv4/det),
[cls](https://www.modelscope.cn/api/v1/models/RapidAI/RapidOCR/repo/files?Revision=v3.5.0&Root=onnx/PP-OCRv4/cls), [rec](https://www.modelscope.cn/api/v1/models/RapidAI/RapidOCR/repo/files?Revision=v3.5.0&Root=onnx/PP-OCRv4/rec),
[dictionary](https://www.modelscope.cn/api/v1/models/RapidAI/RapidOCR/repo/files?Revision=v3.5.0&Root=paddle/PP-OCRv4/rec/ch_PP-OCRv4_rec_infer),
[font](https://www.modelscope.cn/api/v1/models/RapidAI/RapidOCR/repo/files?Revision=v3.5.0&Root=resources/fonts)) against RapidOCR commit `7273a2a8f96ec140036b21888f7256e4d035078f`:
[`default_models.yaml`](https://github.com/RapidAI/RapidOCR/blob/7273a2a8f96ec140036b21888f7256e4d035078f/python/rapidocr/default_models.yaml)
and [`MODEL_LICENSES.md`](https://github.com/RapidAI/RapidOCR/blob/7273a2a8f96ec140036b21888f7256e4d035078f/python/MODEL_LICENSES.md).
The three Docling ONNX hashes appear in that registry, under differently named
`v3.10.0` entries: `ch_PP-OCRv4_det_infer.onnx` (`d2a7720d…9da9`),
`ch_PP-OCRv4_rec_infer.onnx` (`48fc40f2…683b`) and
`ch_ppocr_mobile_v2.0_cls_infer.onnx` (`e47acedf…215c`). That is evidence the
files are byte-identical to artifacts the upstream notice declares Apache-2.0;
whether that declaration is accurate or sufficient is not independently
verified. The `v3.5.0` `FZYTK.TTF` (`4065a23d…cc33f`, 3,241,748 bytes) matches
the registry's font entry, but the notice excludes fonts and dictionaries as
"not covered", so no licence for the font was found; ModelScope's
repository-level "Apache License 2.0" label and the RapidOCR code licence are
not evidence of the font's terms. At that point, the font's origin and the licence of
`ppocr_keys_v1.txt` (`28b2362a…c7f7`, no matching registry hash found) also
remain unverified. The RapidOCR notice at that commit states that `dict_url`
and `fonts` entries are "not covered" by its Apache-2.0 declaration and "remain
subject to their own applicable terms", without naming those terms. A further
check (28 December 2026) found that PaddleOCR's `main` branch has a
[`ppocr/utils/ppocr_keys_v1.txt`](https://github.com/PaddlePaddle/PaddleOCR/blob/main/ppocr/utils/ppocr_keys_v1.txt)
whose SHA-256 (`a1c84d9b…6492`) differs from the downloaded file's, and that its
[`doc/fonts` directory](https://github.com/PaddlePaddle/PaddleOCR/tree/main/doc/fonts)
has no `FZYTK.TTF`;
so `main` does not match either file. A further bounded check (28 December
2026) found:

- **`ppocr_keys_v1.txt` (provenance resolved; file-specific terms still
  unstated).** The file served at the
  [ModelScope `v3.5.0` path](https://www.modelscope.cn/models/RapidAI/RapidOCR/resolve/v3.5.0/paddle/PP-OCRv4/rec/ch_PP-OCRv4_rec_infer/ppocr_keys_v1.txt)
  (all `ch_PP-OCRv4` `dict_url` entries) hashes to `28b2362a…c7f7`. The same
  SHA-256 was reproduced for PaddleOCR's `ppocr/utils/ppocr_keys_v1.txt` at tags
  `v2.0.0`, `v2.1.0`, `v2.5.0`, `v2.6.0`, `v2.7.0` and `v2.7.5` (branches
  `release/2.0`–`release/2.7`), e.g.
  [`v2.0.0`](https://github.com/PaddlePaddle/PaddleOCR/blob/v2.0.0/ppocr/utils/ppocr_keys_v1.txt),
  and it first appeared in the initial commit
  [`338ba3ee`](https://github.com/PaddlePaddle/PaddleOCR/commit/338ba3ee4a0208cee354cd3b7d2c93b320e0ea54)
  (10 May 2020). `v2.8.0` and later differ (`a1c84d9b…`), and `v2.6.1` differs
  (`d5558cd4…`), so only the tags above match. The repository's
  [`LICENSE` at `v2.0.0`](https://github.com/PaddlePaddle/PaddleOCR/blob/v2.0.0/LICENSE)
  is Apache-2.0, but the text file carries no per-file licence statement or
  authorship note, and the RapidOCR notice excludes it. The Apache-2.0 repository
  licence is therefore recorded as the licence of the matched upstream source
  distribution, not as a verified file-specific grant; the dictionary's upstream
  authorship was not established.
- **`FZYTK.TTF` (unresolved).** ModelScope's
  [file listing for `v3.5.0` `resources/fonts`](https://www.modelscope.cn/api/v1/models/RapidAI/RapidOCR/repo/files?Revision=v3.5.0&Root=resources/fonts)
  confirms the SHA-256 and 3,241,748 bytes, added by commit `3aaf630c` ("feat:
  update font files", 18 February 2025, committer SWHL), with no source URL or
  licence. The font's embedded name table (read from the downloaded bytes)
  gives family `FZYaoTi` / `方正姚体`, copyright "Copyright(c) Founder
  Corporation.1998", vendor "By Founder Corporation. 北大方正", and OS/2
  `fsType` 8 (editable embedding only; a technical flag, not a redistribution
  licence). The metadata identifies Founder as the copyright holder. No public
  licence permitting redistribution or bundling was found in the bounded check.
  PaddleOCR tags were not searched for the font. Do not rely on the Apache-2.0
  labels for it.

PaddleOCR's repository-wide Apache-2.0 licence is not treated as
evidence for the font. The torch `.pth` variants, fetched depending on the
selected backend, were not compared. Treat the font as unresolved and the
dictionary's file-specific terms as unstated: avoid redistributing them, or
disable the RapidOCR downloads, until resolved.
The metadata links are live API responses, not immutable archives.
These defaults come from Docling's
[layout model specifications](https://github.com/docling-project/docling/blob/v2.86.0/docling/datamodel/layout_model_specs.py),
[table model](https://github.com/docling-project/docling/blob/v2.86.0/docling/models/stages/table_structure/table_structure_model.py)
and [OCR implementation](https://github.com/docling-project/docling/blob/v2.86.0/docling/models/stages/ocr/rapid_ocr_model.py).
DOCX uses Docling's simple pipeline rather than the default PDF model pipeline.
Actual downloads depend on the input, platform, available backends and cache.

The semantic matcher names
[`sentence-transformers/all-MiniLM-L6-v2`](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2),
whose model card declares Apache-2.0. The default matcher pins Hub revision
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`; custom model names remain
unpinned. Docling's code is MIT, but its upstream project says individual
model assets have their own licences. The layout pin does not pin every asset
that [`DocumentConverter`](https://github.com/docling-project/docling) may
download. No model weight files were found in the repository.

## Frontend direct runtime dependencies

`frontend/package-lock.json` pins [Next.js 16.5.3](https://www.npmjs.com/package/next/v/16.5.3),
[React 19.3.1](https://www.npmjs.com/package/react/v/19.3.1), and
[React DOM 19.3.1](https://www.npmjs.com/package/react-dom/v/19.3.1), each
declared MIT in npm package metadata. The npm lock also records resolved versions,
integrity hashes, and licence labels for its dependency tree, but those
transitive package notices have not been independently reviewed or assembled
here.

## Taxonomy data and experimental crosswalk

Repository inspection found these CSVs under `backend/data/taxonomy/`:

| File | Rows | Evidence and unresolved origin |
| --- | ---: | --- |
| `esco_skills.csv` | 13,939 | Adapted from European Commission ESCO v1.2.1 API records. Source, transformation, hash, attribution and licence caveats are documented in [ESCO provenance](backend/src/ats_checker/taxonomy/ESCO_PROVENANCE.md). |
| `uk_soc_2020.csv` | 412 | Derived from the ONS SOC 2020 Volume 1 unit-group descriptions. Source archive, hashes, transformation, attribution and licence information are recorded in [SOC provenance](backend/src/ats_checker/taxonomy/SOC_2020_PROVENANCE.md). |
| `crosswalk.csv` | 1,251 | It labels 1,202 rows `llm-generated`/`pending` and 49 `seed`/`approved`; no generation record or reviewer evidence is included. `approved` is a file label, not evidence of who reviewed or approved a mapping. |

Official references: [ESCO download](https://esco.ec.europa.eu/en/use-esco/download),
[ESCO v1.2.1 announcement](https://esco.ec.europa.eu/en/news/esco-v121-live),
and [ESCO copyright notice](https://esco.ec.europa.eu/en/copyright-notice-esco-skills-competences);
[ESCO URI guidance](https://esco.ec.europa.eu/en/about-esco/escopedia/escopedia/uniform-resource-identifier-uri);
[ONS SOC 2020](https://www.ons.gov.uk/methodology/classificationsandstandards/standardoccupationalclassificationsoc/soc2020)
and the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
The ESCO copyright notice (checked 28 December 2026) says EU-owned Europa
content is CC BY 4.0 unless otherwise indicated and says the ESCO skill hierarchy is partially based on elements of O*NET
(CC BY 4.0) and the Government of Canada Skills and Knowledge Checklist/glossary
(no licence stated there). Separately, it says the transversal-skills hierarchy
is based on a literature review including Bertelsmann Stiftung cards (CC BY-SA
4.0), Ziegler/ROC Institute, OECD papers, the German BA Kompetenzenkatalog and
Austria AMS taxonomy (no terms stated there). It does not state which ESCO
skill records, labels or descriptions, if any, copy or incorporate that
material rather than merely being informed by it, so applicability to this
extract remains unresolved, as do the terms of the sources with no stated
licence. The SOC
provenance records the relevant ONS attribution. Both packaged CSVs and their
data-directory counterparts are byte-identical.

The embedded `crosswalk.py` contains 49 legacy mappings. Neither those
mappings nor the larger crosswalk CSV have source-generation or review
evidence. Their slug-style ESCO identifiers do not resolve against the
bundled ESCO snapshot, so they cannot currently enrich results with that
snapshot. The crosswalk has not been reconciled with official SOC codes:
for example, SOC 2020 code `2136` denotes IT quality and testing
professionals, whereas the embedded crosswalk groups some of its mappings
under software developers. The crosswalk is experimental, not official.

The backend Dockerfile copies the packaged ESCO and SOC snapshots from `src/`;
`TAXONOMY_DATA_DIR` can supply separate CSVs.

## Outstanding distribution considerations

- The [CycloneDX dependency inventory](DEPENDENCY_INVENTORY.cdx.json) covers the
  Python and npm lockfiles and includes installed and exact-version registry
  licence metadata from the checked-in snapshot. All listed components have
  metadata declarations, but those declarations are unverified; unresolved
  optional dependencies are recorded separately. It is not legal clearance or
  an image SBOM.
  Regenerate it after dependency changes with
  `python scripts/generate_dependency_inventory.py --uv PATH_TO_UV --python-venv PATH_TO_BACKEND_VENV`;
  installed frontend metadata is included when `frontend/node_modules` is present.
  To refresh missing declarations from public registries explicitly, add
  `--refresh-registry-metadata`.
  This document does not audit all transitive Python packages,
  development dependencies, build backend, OS packages, or notices shipped by
  the final images.
- The direct Python development group resolves to `aiosqlite 0.22.1`,
  `httpx 0.28.1`, `mypy 1.20.0`, `pytest 9.0.3`,
  `pytest-asyncio 1.3.0`, `pytest-cov 7.1.0`, and `ruff 0.15.10`;
  the inspected aiosqlite package declares an MIT classifier but no licence
  expression. The configured
  build backend `uv_build>=0.10.9,<0.11.0` has no resolved version in the lock.
  These are not installed by the production backend Docker sync, but their
  exact notices remain unverified for source/development distributions.
- The backend image installs Microsoft's `msodbcsql18` and sets
  `ACCEPT_EULA=Y` ([Microsoft installation and EULA guidance](https://learn.microsoft.com/en-us/sql/connect/odbc/linux-mac/installing-the-microsoft-odbc-driver-for-sql-server)).
  It also installs `unixodbc`. The selected driver and unixODBC package
  versions and redistribution terms have not been inventoried. The Dockerfiles
  also use moving base-image tags (and the backend uses `uv:latest`), so exact
  image contents need digest-level SBOMs.
- Review third-party terms applicable to the ESCO extract; document the
  crosswalk's generation inputs and actual review evidence, and reconcile its
  SOC codes and skill identifiers against the versioned source data.
- Pin the remaining model revisions and hashes, enumerate Docling's downloaded models, and
  establish permissions for every model artifact used or redistributed,
  especially optional Surya weights.
- Produce a version-specific software and image SBOM, verify and include all
  required upstream licence/NOTICE text, and complete the unresolved licence
  compatibility and redistribution review. This inventory does not provide
  legal clearance.
