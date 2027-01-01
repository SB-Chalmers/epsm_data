# EPSM Data

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo/epsm_data-dark.png">
  <img src="docs/assets/logo/epsm_data.png" width="160" height="160" alt="EPSM Data logo">
</picture>

Meet the materials and constructions behind an EPSM building. EPSM Data helps
you find, inspect and author reusable materials, layered constructions,
archetypes, operating profiles and renovation measures. Explore the catalogue
offline, without Core, a database or a simulation engine.

**[Explore the EPSM platform →](https://github.com/SB-Chalmers/epsm/blob/main/docs/platform.md)**

EPSM Data is a Python library and the catalogue of representative Swedish
buildings (LoD2 archetypes) for the EPSM platform. It serves researchers and
developers who need typical constructions, operating profiles and renovation
states for a Swedish building type and construction era. It has no runtime
dependencies and works offline. It owns:

- **Construction classes** shared with Core: Material → Layer → Component →
  Element / Window → ConstructionSet → Archetype.
- **The catalogue**: four building types, seven construction eras from SE.01 (up to
  1960) to SE.07 (2022 onwards; [all eras](docs/catalogue.md#construction-eras)), three renovation
  states and three climate zones (228 assignments of 76 configurations).
- **Operating profiles, system templates, renovation definitions**, pinned
  thermal and carbon **sources**, and **sanity checks** against TABULA.

Geometry, buildings and simulation belong to `epsm_core` and `epsm`; life-cycle
assessment to `epsm_lca`; stock records to `epsm_db`.

## Install

Requires Python 3.11 or newer. Install a release from its tag:

```sh
python -m pip install "epsm_data @ git+https://github.com/SB-Chalmers/epsm_data@v0.8.0"
```

Or install from a checkout:

```sh
python -m pip install -e .
```

Optional extras, for example `python -m pip install -e '.[honeybee]'`:

| Extra | Adds | Needed for |
| --- | --- | --- |
| `visualization` | matplotlib | section drawings (`Archetype.plot`, notebook 04) |
| `honeybee` | honeybee-energy | `epsm_data.honeybee.to_honeybee` |
| `geography` | geopandas | rebuilding climate-zone boundaries |

## Quick start

```python
from epsm_data import Catalogue
from epsm_data.climate_zones import climate_zone_for_point

catalogue = Catalogue.load()
archetype = catalogue.for_year("multi_family", 1970, state="existing")
print(archetype.envelope_u_values["EXT_WALL"])  # W/(m² K)
print(catalogue.completeness("mf_se02", state="existing"))
print(catalogue.sanity_report()["summary"])
print(climate_zone_for_point(674571.866, 6580743.008))  # SE.Zone3
```

## Documentation

- [Using Data in a study](docs/using-data-in-a-study.md): a researcher's tour of archetypes, packages, sources, costs, EPD values and opt-ins
- [Catalogue](docs/catalogue.md): types, eras, states, selection, composition, Core handover
- [Authoring](docs/authoring.md): write, edit and save archetypes; apply them to a building
- [Profiles](docs/profiles.md): operating profiles, ventilation templates, window-to-wall ratios
- [Renovation catalogue](docs/renovation-catalogue.md): renovation candidates, payloads, products, costs and the shared contract
- [How renovation costs are set up](docs/costing-guide.md): an illustrated guide to the cost model and its calibration
- [Sources](docs/sources.md): the pinned source cache, thermal and carbon records
- [Sanity checks](docs/sanity.md): the screens, the report and the `epsm-catalogue` command
- [Climate zones](docs/climate-zones.md): offline location-to-zone lookup
- [Validation](docs/validation.md): the measured-data validation contract
- [Reduced-order models](docs/reduced-order.md): catalogue values for an RC model, in place of era presets
- [Lifecycle inputs](docs/lifecycle-inputs.md): carrier climate factors and prices by year, component service lives
- [Glossary](docs/glossary.md): terms, abbreviations and Swedish sources

Notebooks: [01 Select an archetype](examples/01_select_an_archetype.ipynb),
[02 Operation and systems](examples/02_operation_and_systems.ipynb),
[03 Author and edit](examples/03_author_and_edit.ipynb) and
[04 Renovation states and sections](examples/04_renovation_states_and_sections.ipynb).

## Layout

```text
src/epsm_data/
├── domain/          shared construction classes, Material to Archetype
├── catalogue/       selection, keys, authoring, serialization, Core handover
├── profiles.py      operating profiles (Sveby, measured use, BEN hot water)
├── templates.py     ventilation templates and facade window ratios
├── renovation/      renovation measures and the operations they make
├── sanity/          read-only screens of the catalogue
├── sources/         the pinned source cache and its records
├── datasets/        bundled data: lod2, profiles, sources, sanity, climate_zones
├── contract.py      names shared with Core and LCA
├── honeybee.py      export to honeybee-energy (optional extra)
├── climate_zones.py location-to-zone lookup
├── carbon.py        retained-stock carbon scope
├── plotting.py      construction section drawings
└── cli.py           the epsm-catalogue command
```

`evidence/` holds source documents. It is not loaded at run time and is not part
of the installed package; source locators that start with `evidence/` refer to this
repository at the release tag.

## Development

To report a wrong value or propose a change, see [CONTRIBUTING.md](CONTRIBUTING.md).
Researchers outside the core team: see
[Contributing as an outside researcher](https://github.com/SB-Chalmers/epsm_development/blob/main/docs/contributing-for-researchers.md).

```sh
python -m pip install -e '.[dev]'
python -m pytest -q
python -m ruff check src tests examples tools
epsm-catalogue --sanity --check
python -m pip install -e '.[docs]'
python -m sphinx -b html -W --keep-going docs build/docs
```

Edit the catalogue in `src/epsm_data/datasets/lod2/catalogue.json` through a
pull request. Reuse IDs for identical compositions, keep units, layer order,
fractions and source locators, and check every construction that shares a changed
definition. After a deliberate physical change, refresh the regression snapshot
`tests/fixtures/lod2-physics.json` with `python tests/test_catalogue_physics.py`
and review both diffs together.

Pull requests run [ci.yml](.github/workflows/ci.yml) (Ruff, tests with the
`honeybee` extra, the example notebooks, wheel build, the API reference built with
`-W` and the docstring examples). Before a release, run the
manual [tests.yml](.github/workflows/tests.yml), which covers every extra on
Python 3.11 to 3.13. The library adds no logging handler.

## How to cite

If you use EPSM Data in research, please cite the version you used. GitHub's
"Cite this repository" button gives the reference from [CITATION.cff](CITATION.cff).

## License and attribution

EPSM-owned software and documentation use the [MIT license](LICENSE).
Third-party source data keeps its provider's terms and is not covered by the MIT
license. Cite the provider when you use it.

| Provider | Data in this package | Terms | Notice |
|---|---|---|---|
| Boverket | Climate database 02.07.000 (`datasets/sources/boverket.json`); climate factors in `datasets/lifecycle/` | Open data, free to use; name Boverket as the source | [LICENSE-boverket.txt](src/epsm_data/datasets/sources/LICENSE-boverket.txt) |
| EPD International | One EPD (`datasets/sources/epd-ies-0013025.json`) | Copyright of the EPD owner; the terms forbid redistribution, so only identifiers and links ship and values are fetched onto your machine ([Licensed data](docs/sources.md#licensed-data)) | [LICENSE-epd-international.txt](src/epsm_data/datasets/sources/LICENSE-epd-international.txt) |
| ÖKOBAUDAT (BBSR) | Carbon factors for soft wood-fibre board and wood shavings (`datasets/sources/oekobaudat-*.json`) | Free of charge for all users and uses; name ÖKOBAUDAT as the source | [LICENSE-oekobaudat.txt](src/epsm_data/datasets/sources/LICENSE-oekobaudat.txt) |
| CO2data (Finnish Environment Institute, Syke) | Carbon factors for sand fill and coke-ash fill (`datasets/sources/co2data-*.json`); end-of-life factors in `datasets/lifecycle/` | CC BY 4.0; name Syke, CO2data as the source | [LICENSE-co2data.txt](src/epsm_data/datasets/sources/LICENSE-co2data.txt) |
| Statistics Sweden (SCB) | County and municipality boundaries (`datasets/climate_zones/`, `datasets/municipalities/`); electricity prices | CC0 1.0 | `provenance.json`, `boundaries.json.gz` source block, `carrier_scenarios.json` |
| Danish Energy Agency and Energinet | Heating-equipment service lives | CC BY 4.0 | `service_lives.json` |
| Energimyndigheten | Electricity and district heating scenarios (LS2025) | Public authority report; no licence stated | `carrier_scenarios.json` |
| Energiföretagen Sverige | District heating climate factors 2010–2024 | Published statistics; no licence stated | `carrier_scenarios.json` |
| Nils Holgersson group | District heating price | Published survey; no licence stated | `carrier_scenarios.json` |
| BBSR | Envelope service lives | No licence stated | `service_lives.json` |
| IWU (TABULA), Sveby, Boverket (BBR, BETSI), Energimyndigheten (STIL2) | Individual values in the catalogue and profiles, each cited at the value | Published reports; individual figures are cited, not reproduced as datasets | provenance in each file |

Where no licence is stated, the values are cited with attribution only. Ask the
provider before reusing them beyond research. Every dataset file names its
sources, so a value can be replaced by a private copy (see
[lifecycle inputs](docs/lifecycle-inputs.md#replacing-a-source)).

Developed at Chalmers University of Technology for the EPSM research platform.
Funded by the Swedish Energy Agency, project P2024-04053. Partners: Lindholmen
Science Park AB, Sinom AB and Stiftelsen Chalmers Industriteknik.

Lead developer: Sanjay Somanath. Principal investigator: Alexander Hollberg.
Contributors: Djamila Mamedova and Johan Blomsterberg.
