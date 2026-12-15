# Evidence

This folder keeps the source extracts and review notes behind catalogue values. Nothing
here is loaded when the library runs, and it is not part of the installed package. Some
files are included in the source distribution because the tests or the sanity checks
cite them (marked *sdist* below).

## How to read a locator

Catalogue records name their source in a `source`, `source_locator` or `reference`
field. A locator that starts with `evidence/` points to a file in this folder at the
release tag, for example `evidence/sf_se01_source_review.json`. A part after `#` names
the section, period or record inside the file. Locators that start with `ARCHIVE/` name
the original location of a file in the project's working archive; `source-index.json`
maps those to the copies in `historical_sources/`.

## Files

### Construction recipes

| File | What it is | Cited by |
| --- | --- | --- |
| `constructions/single_family_layers.md` | Layer recipes by period for single-family houses | Thermal sources, tests (*sdist*) |
| `constructions/multi_family_layers.md` | Layer recipes by period for multi-family buildings | *sdist* |
| `constructions/office_layers.md` | Layer recipes by period for offices, all three states | Catalogue, sanity rules (*sdist*) |
| `constructions/school_layers.md` | Layer recipes by period for schools, all three states | Catalogue, sanity rules (*sdist*) |
| `nonresidential_current_recipe_contract.md` | How the office and school recipes become catalogue constructions, with the resulting U-values | Catalogue, `docs/catalogue.md` (*sdist*) |
| `school_window_period_profile.md` | School window U-values by era and window optics | Recipe note |
| `intermediate_floor_extraction_review.json` | Review of intermediate-floor data found in earlier source extracts; it changed no catalogue values | Catalogue |

### Source reviews for single archetypes

| File | What it is | Cited by |
| --- | --- | --- |
| `sf_se01_source_review.json` | Sources for the single-family SE.01 wall, slab and attic | Thermal sources, `docs/sanity.md` |
| `sf_se02_source_review.json` | Sources for single-family SE.02 | Thermal sources |
| `mf_se01_wall_material.json` | Choice of the multi-family SE.01 wall material | Catalogue, thermal sources (*sdist*) |
| `mf_se01_ground_boundaries.json` | Multi-family SE.01 basement and ground boundaries | `docs/sanity.md` (*sdist*) |
| `mf_se01_basement_floor_finish.json` | Multi-family SE.01 basement floor topping | Other SE.01 reviews |
| `mf_se01_tabula_renovations.json` | TABULA renovation measures for multi-family SE.01 | Thermal sources |
| `mf_se01_existing_stock_carbon.json` | Carbon treatment of retained old materials in multi-family SE.01 | Thermal sources |
| `layered/mfh_cmf_decades_workbook.json` | Transcription of a materials workbook for 1940s–1960s multi-family buildings; not an active recipe | Thermal sources |

### Case studies

| File | What it is | Cited by |
| --- | --- | --- |
| `poirazis_2008_office_building.md` | Poirazis (2008) office reference building | Thermal sources |
| `fridhemsskolan_2017_school.md` | Fridhemsskolan school case study (not adopted) | `docs/validation.md` |

### Survey and reference extracts

| File | What it is | Cited by |
| --- | --- | --- |
| `betsi_review/audit.json` | Extract and review of Boverket's BETSI survey | Sanity references, thermal sources, tests (*sdist*) |
| `sfh_tabula_measures.json` | TABULA single-family measures for Sweden | Sanity references (*sdist*) |
| `mfh_tabula_measures.json` | TABULA multi-family measures for Sweden | Sanity references (*sdist*) |
| `swedish_product_inventory.json` | Swedish product declarations reviewed for the custom thermal grades | `docs/sources.md` |
| `lifecycle_sources/` | Energimyndigheten long-term scenarios 2025 and SCB electricity price extracts for carrier scenarios (see its README) | #94, pending the #92 source decision |

### Archived copies

| File | What it is |
| --- | --- |
| `historical_sources/*_18-04-2026.json` | Copies of an earlier EPSM construction library export (18 April 2026), cited through `ARCHIVE/` locators. The file names keep the original export names so the locators stay valid. |
| `source-index.json` | Maps each `ARCHIVE/` locator to its copy here, with a SHA-256 checksum that the tests verify (*sdist*). |
