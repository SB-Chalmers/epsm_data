# Material and carbon sources

*Abbreviations are explained in the [glossary](glossary.md).*

Every catalogue material points to a thermal record and, where one exists, an
embodied-carbon record. These records are kept in a pinned local copy, the
**source cache**, in `src/epsm_data/datasets/sources/`. Loading and checking it
needs no network. The code is in `epsm_data/sources/cache.py` and
`epsm_data/sources/records.py`.

## What is cached

| Namespace | Pinned release | Contents |
| --- | --- | --- |
| `boverket` | 02.07.000 | Boverket's climate database: the full response, 230 resources and metadata |
| `epsm-custom` | 0.9.0 | 57 EPSM-authored thermal records |
| `epd-ies-0013025` | 003 | One external carbon record (an EPD); values entered on your machine, see below |
| `co2data-7000000360`, `co2data-7000000186` | 1.01.009, 1.01.002 | Two open CO2data carbon records for sand fill and coke-ash fill, see [Historic materials](#historic-materials) |
| `oekobaudat-c91aa879`, `oekobaudat-bcf5c14e` | 20.26.070, 00.00.010 | Two open ÖKOBAUDAT carbon records for historic materials, see [Historic materials](#historic-materials) |

`manifest.json` records each source's kind, release, file path, format and
SHA-256 checksum. The catalogue's `source_versions` pins each namespace to one
release. Upstream files are kept complete and unchanged, including records the
catalogue does not use.

## Thermal records

Every material uses one of the 57 `epsm-custom` thermal records. Each record
states where its values come from in `user_data.provenance`:

```json
{"tier": "product", "basis": "Matches PAROC eXtra batt.",
 "sources": [{"reference": "EPD NEPD-4340-3565-EN", "url": "https://paroc.com/...",
              "values": {"conductivity": 0.036, "density": 29.5}}]}
```

The tier says what kind of source it is, in order of preference:

| Tier | Source |
| --- | --- |
| `product` | A declared Swedish product (EPD or manufacturer declaration) |
| `tabula` | A TABULA measure |
| `derived` | A documented derivation, such as whole-window optics from glazing values |
| `standard` | A design table (Träguiden, Isolerguiden, Sandin, BR 443) |
| `historical` | Period evidence |
| `assumption` | An assumption; always shown as a review in the [sanity report](sanity.md) |

`evidence/swedish_product_inventory.json` lists the reviewed Swedish products.

Source locators in the catalogue that start with `evidence/` name files in the
[repository](https://github.com/SB-Chalmers/epsm_data/tree/main/evidence), at the tag of
the release you installed. The folder is not part of the installed package.

Window optics come from the glazing g-value and light transmittance with a frame
fraction of 0.30. Records use the EnergyPlus field layout (`EnergyMaterial`,
`EnergyWindowMaterialSimpleGlazSys`) so they can be exported to EnergyPlus-based
tools.

## Carbon records

Materials link to a Boverket resource or to an external EPD record through
`carbon_ref`. External factors keep their source, method, declared unit and any
proxy description, converted to a per-unit material basis. For example, a value
given per 1000 kg of product is divided by 1000 to give kg CO₂e per kg.

- An unknown factor is `None`; zero is a known zero.
- Undeclared life-cycle modules stay `null`. A5.1 (installation waste) is only
  part of A5.
- The retained sand fill and the coke-ash fill use CO2data records without A4 and
  A5, so those modules stay unknown.

### EPD values are entered on your machine

EPD International's terms do not allow EPD data to be redistributed, so the
package ships only each EPD's identifier, link and the place in the EPD to read
(the `read` field). Until you enter the values, these factors are unknown
(`None`) and the sanity report lists them for review. They are not counted as
catalogue gaps, so they do not make archetypes incomplete.

List them, with links and where to read:

```bash
epsm-catalogue --epd
```

Fetch them from EPD International's public EPD data. Each EPD is published as an
ILCD+EPD dataset on EPD International's data node (`data.environdec.com`, also listed
on the ECO Platform portal). The command finds the dataset by registration number,
reads the GWP-GHG result per module, converts it to the reference's unit and saves it
on your machine; nothing is uploaded:

```bash
epsm-catalogue --epd-fetch all
epsm-catalogue --epd-fetch EPD-IES-0013025:003 --dataset <UUID>
```

Some datasets write `0` for a module the EPD does not declare. ILCD+EPD has no field
that lists the declared modules, so the fetch counts a module as declared only when at
least one result or exchange in the dataset gives it a value other than zero. A `0` in
any other module is saved as unknown (`null`), never as zero.

When an EPD has more than one public dataset, the command lists them and you pick the
one for the product with `--dataset`. Check the saved value against the EPD's PDF,
whose page and row the `--epd` listing names.

Or enter a value yourself, exactly as printed in the EPD, per its declared unit. The command
divides by the listed `per_declared_unit` (for example 2 for a declared unit that
contains 2 kg) and saves the result:

```bash
epsm-catalogue --epd-set EPD-IES-0013025:003 A1A3=<value from the EPD>
```

Values are saved as one small JSON file per EPD in `~/.cache/epsm_data/epd`
(`%LOCALAPPDATA%\epsm_data\epd` on Windows), or in the folder named by the
`EPSM_DATA_EPD_DIR` environment variable. `Catalogue.load()` and
`RenovationCatalogue.load()` then fill the factors from these files, and the
source cache identity changes so results stay traceable.
`Catalogue.unresolved_epds` names any that are still missing.

#### Indicators beyond climate

A fetched EPD also keeps every EN 15804+A2 indicator the dataset names without doubt,
beside the climate values: GWP-total, GWP-fossil, GWP-biogenic, GWP-luluc, ODP, AP,
EP-freshwater, EP-marine, EP-terrestrial, POCP, ADPE, ADPF and WDP from its LCIA
results, and PERE, PERM, PERT, PENRE, PENRM, PENRT, SM, RSF, NRSF and FW from its
exchanges. `epsm_data.sources.epd.INDICATORS` lists each code with its name and unit.
An indicator is read only when exactly one result or exchange names its code; one
that is named twice, or has no module values, is left out and listed under
`indicators_skipped` in the saved file. The values are converted to the reference's
material unit like the climate values, and
`epsm_data.sources.epd.load_resolved_indicators(identifier)` reads them back.
`save_resolved(..., indicators={"AP": {"A1A3": ...}})` saves values you enter by hand.

Boverket's climate database gives climate values only, so these indicators exist only
for materials that use an EPD. epsm_lca reports the other materials as missing for
those indicators rather than counting them as zero.

Two EPD-based references have a public fallback, so results are complete before any
fetch. The reference's name, method and first note say "fallback" while it is in use,
and the EPD values replace it once saved:

| Reference | Fallback | Source |
|---|---|---|
| Loose glass wool (EPD-IES-0013025:003) | A1–A3 1.13, A4 0.045, A5.1 0.0117 kg CO₂e/kg | Boverket, glass wool blown onto an attic floor (6000000005), conservative |
| Low-flow mixer set | A1–A3 0.26 kg CO₂e per m² | CO2data's generic faucets; Boverket has no faucet or brass record |

The low-flow mixer set in the renovation catalogue combines two EPDs
(S-P-07034 and EPD-IES-0014428). Enter each one per kg of product and the set's
factor per m² is worked out from the masses in the catalogue.
The set's fallback uses CO2data's conservative values for a kitchen, a bathroom and a
shower faucet at the same masses.

### Historic materials

Four materials in the existing stock have no Boverket record, so they use other open
sources:

| Material | Carbon factor | Source |
|---|---|---|
| Soft wood-fibre board | A1–A3 0.722 kg CO₂e/kg; A4 and A5 unknown | ÖKOBAUDAT generic dataset *Holzfaserdämmplatte (Nassverfahren)*, Sphera, 2023 |
| Wood shavings | A1–A3 0.211, A4 0.027 kg CO₂e/kg; A5 unknown | Baufritz HOIZ planer-shavings insulation EPD on ÖKOBAUDAT (BAU-EPD-Baufritz-2025-1-GaBi-Hoiz) |
| Dry sand fill | A1–A3 0.0032 kg CO₂e/kg; A4 and A5 unknown | CO2data (Syke), natural gravel and sand, record 7000000360, conservative |
| Historic coke-ash fill | A1–A3 0.0003 kg CO₂e/kg; A4 and A5 unknown | CO2data (Syke), incinerator bottom ash aggregate, record 7000000186, conservative |

The two ÖKOBAUDAT factors are GWP-fossil plus GWP-luluc from the EN 15804+A2 datasets, which is the
GWP-GHG basis Boverket uses (biogenic uptake and release left out). All four are modern
products standing in for historic ones, and each record says so in `proxy_for`. The
EPD Norge softboard candidate in `evidence/mf_se01_existing_stock_carbon.json` is not
used, because EPD Norge figures are not shipped. ÖKOBAUDAT's coal fly ash
(*Steinkohleflugasche*) is a fine power-station by-product, not a granular fill, so it
is not used for coke ash. Incinerator bottom ash is the closest open record: like coke
ash, it is a granular residue of burning, and the emissions of the burning are assigned
to the energy, not to the ash. It is a stand-in, not an equivalent product.

Unchanged historic stock with no suitable factor can declare
`carbon_assessment.status = "retained_existing_unmapped"` with a reason. This
only covers fabric that stays in place; any new installation, removal or
whole-life assessment still needs a real factor. See [sanity](sanity.md#carbon).

To add an external factor: store its declared record as a versioned cache
source, add its checksum to the manifest, and select it with the material's
`carbon_ref`.

## Licensed data

Some sources are licensed and may not be passed on. epsm_data handles all of them the
same way:

- **Public releases ship no licensed values.** The repository and the installed
  package hold only public or openly licensed values, each with its source.
- **EPD figures are not copied.** For EPDs from EPD International, EPD Norge and EPD
  Danmark, the repository keeps each EPD's number, link and where to read the value,
  but not the figures. Where the catalogue uses an EPD International value,
  `epsm-catalogue --epd-fetch` reads it from the public data node and saves it on your
  machine (see
  [EPD values are entered on your machine](#epd-values-are-entered-on-your-machine)).
- **Wikells Sektionsdata stays with the licence holder.** Only the rounded per-work-type
  calibration factors `k_work` are public, each resting on at least three items
  ([costs](renovation-catalogue.md#cost-centre-model)). Prices of your own go in a
  private overlay file
  ([Using your own prices](renovation-catalogue.md#using-your-own-prices)), and
  edited service lives or carrier scenarios are loaded by path
  ([lifecycle inputs](lifecycle-inputs.md)).
- **A missing value means incomplete, never zero.** A licensed value that is not on
  your machine is unknown (`None`), a `0` in an undeclared EPD module is unknown, and
  results built on unknown values report themselves as incomplete. A public fallback is
  used only where one is listed above, and its name says so.

## Load and inspect

```python
from epsm_data import Catalogue
from epsm_data.sources import SourceCache

cache = SourceCache.load()        # the packaged cache, checksums verified
catalogue = Catalogue.load(source_cache=cache)
print(cache.manifest)
print(cache.identity)             # checksum of the verified manifest
records = cache.records("boverket")
```

`cache.records(source_id)` returns a detached index of one namespace. Boverket is
indexed by its `ResourceId`; other sources by their record identifier.

A project can use its own cache:

```python
cache = SourceCache.load("project-sources/manifest.json")
catalogue = Catalogue.load("project-catalogue.json", source_cache=cache)
```

An unknown reference, a checksum mismatch or a conflicting release pin stops
loading. Loading never downloads files or switches release.

## Check for newer releases

```python
local = catalogue.check_sources()
upstream = catalogue.check_sources(online=True, timeout=3)  # timeout per request, seconds
```

The local check reports each pin as verified, with remote status `not_checked`.
The online check asks Boverket's version page and reports `current`,
`update_available`, `different_release` or `error`. Sources with no upstream
check, the EPSM records and EPDs, report `not_configured`. Checks never change
files.

```sh
epsm-catalogue --check-sources
epsm-catalogue --check-sources --online --timeout 3
epsm-catalogue --source-cache project-sources --check-sources
```

To update a source, review the new records, checksums, release pins and the
affected sanity results together. Layer thicknesses are never adjusted to make a
new source version pass.
