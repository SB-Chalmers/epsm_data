# Third-party data and sources

EPSM Data's own code, catalogue and documentation use the [MIT licence](LICENSE). Some
bundled data comes from other providers and keeps their terms. This file lists that data
and how to credit it.

## Data shipped in the package

| Data | Provider | Terms | Credit | Notice |
| --- | --- | --- | --- | --- |
| Boverket climate database, release 02.07.000 (`datasets/sources/boverket.json`) | Boverket | Open data, free to use; name Boverket as the source | Källa: Boverket, Boverkets klimatdatabas 02.07.000 | [LICENSE-boverket.txt](src/epsm_data/datasets/sources/LICENSE-boverket.txt) |
| County boundaries (`datasets/climate_zones/boundaries.json.gz`) | Statistics Sweden (SCB) | CC0 1.0 | Källa: SCB (recommended, not required) | [LICENSE-scb.txt](src/epsm_data/datasets/climate_zones/LICENSE-scb.txt) |
| TABULA U-values and renovation measures (`datasets/sanity/tabula_*.json`) | IWU, IEE projects TABULA and EPISCOPE | Non-exclusive use, with the projects named as the source; no formal licence | IEE Projects TABULA + EPISCOPE (www.episcope.eu) | [LICENSE-tabula.txt](src/epsm_data/datasets/sanity/LICENSE-tabula.txt) |

## EPD factors

A few carbon factors come from environmental product declarations (EPDs) published by EPD
International (the International EPD System): EPD-IES-0005222, EPD-IES-0013025,
EPD-IES-0014428 and S-P-07034. EPD International's
[general terms](https://environdec.com/general-terms) do not allow EPD data to be
redistributed, so the package does not ship these values. It ships only each EPD's
identifier, link and where in the EPD to read the value. You enter the values yourself
with `epsm-catalogue --epd-set`, and they stay on your machine (see `docs/sources.md`).
EPD data is EPD International AB data, sourced from the International EPD System®.

## Values cited from publications

Many catalogue values are single figures taken from publications and cited with a page or
table: for example Sveby user inputs, Boverket's BETSI survey, Energimyndigheten's STIL2
reports, BBR and BEN (BFS 2016:12), and product declarations for thermal properties. These
are cited as facts with their source; the publications themselves are not shipped. Each
value's source is in its `source_locator` or provenance record.

If you are a data provider and think something here is not credited or used correctly,
please open an issue.
