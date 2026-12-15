# Lifecycle source extracts (carrier scenarios and prices)

Raw extracts behind the carrier scenarios and energy prices that `epsm_data.lifecycle`
will hold once the sources in #92 are chosen (#94). Nothing here is loaded at run time.
Retrieved 14 December 2026 and converted to tidy CSV without changing any value (floats are
rounded to four decimals).

## Energimyndigheten, Långsiktiga scenarier 2025

- Source file: *Figurunderlag långsiktiga scenarier 2025* (xlsx), from
  <https://www.energimyndigheten.se/energisystem-och-analys/framtidens-energisystem/langsiktiga-scenarier/>,
  SHA-256 `27e115afb27f4a32b257cf8be6c0dd0c20449705b78c21864ca385f0f3a13ade`. This edition replaces the 2023 scenarios.
- Scenarios: Lokal miljöhänsyn, Globalt miljöperspektiv, Regional försörjning,
  Internationell tillväxt, every five years 2020–2060. `Statistik` rows are historical.
- Licence: public authority publication; cite Energimyndigheten.

| File | Figure | Content |
|---|---|---|
| `energimyndigheten_ls2025_electricity_price.csv` | 25 | Swedish electricity price, equivalent to spot, öre/kWh, fixed 2021 prices. The 2020 value is a normal-year model result. |
| `energimyndigheten_ls2025_district_heating_marginal_cost.csv` | 61 | Annual mean marginal cost of district heating production, output-weighted. The sheet states no unit; the magnitude matches SEK/MWh. 2020–2025 are typical normal-year results. |
| `energimyndigheten_ls2025_electricity_generation.csv` | 17 | Net electricity generation by technology, net import, and use, TWh. |
| `energimyndigheten_ls2025_district_heating_supply.csv` | 39 | District heating deliveries and energy supplied by fuel or technology, TWh. Biofuels include the biogenic share of waste. |

The scenarios publish no climate factor per kWh. A yearly trajectory would have to be
derived from the generation and district heating mixes with per-technology factors, which
is a method choice still open in #92.

## SCB, EN0301 electricity prices

- Source: SCB Statistikdatabasen, PxWeb API `https://api.scb.se/OV0104/v1/doris/en/ssd/EN/EN0301/EN0301A/`,
  tables `SSDHalvarElHus`, `SSDHalvarElIckehus`, `SSDArElnatspris`.
- Licence: SCB open data, CC0 1.0; cite SCB.

| File | Content |
|---|---|
| `scb_en0301_household_electricity_prices_halfyear.csv` | Household prices by annual consumption band, öre/kWh: energy, grid, tax, VAT, total. 2014H2–2026H1. |
| `scb_en0301_household_electricity_prices_annual.csv` | Mean of the two halves for each complete year (2015–2025), derived from the file above. |
| `scb_en0301_nonhousehold_electricity_prices_halfyear.csv` | Non-household prices by consumption band, öre/kWh, excluding VAT. |
| `scb_en0301_grid_prices_annual.csv` | Grid prices as of 1 January by customer type, öre/kWh excluding taxes, 1996–2026. |

District heating prices for households aren't in SCB.

`scb_pr0502_construction_cost_index_annual.csv` is SCB table PR0502A/FPIBOAr, fetched
2026-12-15 from `api.scb.se`: the construction cost index for dwellings (BKI) excluding
wage drift and VAT, 1968=100, by building type and cost type, 1975–2025.
`scb_pr0502_construction_cost_index_monthly_2025_2026.csv` is the monthly table
PR0502A/FPIBOM2015 (2015=100) for 2025M01–2026M11, used to add a provisional 2026.
`tools/build_cost_indices.py` turns them into `cost_indices.json`.

## Nils Holgersson survey, district heating price

- Source: *Fastigheten Nils Holgerssons underbara resa genom Sverige 2025*, final report with
  appendices 1–4, <https://nilsholgersson.nu/wp-content/uploads/2025/11/NH2025_Slutrapport-med-Bilaga1-4.pdf>.
- Value used: national average 1 225 kr/MWh including VAT (p. 16) for the reference
  multi-family building with 193 MWh/year heat demand; 236.4 kr/m² per year (216.4 in 2024).
- Licence: published survey; cite the Nils Holgersson group.

## Danish Energy Agency, Technology Data – Heating installations

- Source file: *Technology Data – Heating installations*, data sheets, version 0007 (April 2026),
  Danish Energy Agency and Energinet, <https://ens.dk/media/8518/download>; catalogue text at
  <https://ens.dk/media/8516/download>. Retrieved 15 December 2026 and stored unchanged as
  `dea_technology_data_heating_installations_0007.xlsx`, SHA-256
  `569ad466425116a2a3d7833d22a1fe88f5585eaf1e170e34d7b3eeafaff4f3a0`.
- Content: one sheet per technology and variant (existing or new, single-family or apartment
  building) for oil, gas and biomass boilers, district heating substations (direct and
  indirect), heat pumps (air-to-water, ground-to-water, air-to-air, ventilation), electric
  boilers, solar heating and electric heating. `alldata_flat` holds every value in long form,
  including *Technical economic lifetime [years]*. Candidate source for the building-services
  service lives in #125; PV is not covered.
- Licence: CC BY 4.0, as stated on the workbook's `Index` sheet; cite the Danish Energy Agency
  and Energinet.
