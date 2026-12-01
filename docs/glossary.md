# Glossary

Terms, abbreviations and Swedish sources used in this documentation.

## Catalogue terms

| Term | Meaning |
| --- | --- |
| Archetype | A representative building for one building type and construction era. It is not a survey of a real building. |
| Era (SE.01–SE.07) | A construction period, chosen by construction year. See [construction eras](catalogue.md#construction-eras). |
| State | The fabric of an archetype: *existing* (original construction), *standard* (a typical renovation) or *advanced* (a deep renovation). SE.07 has one state. |
| Climate zone (SE.Zone1–3) | The three climate zones of BBR 19, from north (1) to south (3). See [climate zones](climate-zones.md). |
| LoD2 | Level of detail 2: building geometry with roof shapes. The catalogue provides constructions for LoD2 building models. |
| Configuration | One physical set of constructions (type × era × state). The climate zones reuse the same configurations. |
| Core | `epsm_core`, the EPSM package that builds geometry and simulation inputs from an archetype. |

## Building physics

| Term | Meaning |
| --- | --- |
| U-value | Heat loss through a construction, in W/(m² K). Lower is better insulated. |
| Uw | U-value of a whole window, including frame. |
| SHGC | Solar heat gain coefficient: the share of solar energy a window lets in. |
| VT | Visible transmittance: the share of daylight a window lets in. |
| ACH | Air changes per hour. |
| Atemp | Heated floor area in Swedish energy rules: floor area heated above 10 °C, measured to the inside of external walls. Energy use per m² in Sweden is per m² Atemp. |
| DHW | Domestic hot water. |
| COP | Coefficient of performance of a heat pump: heat delivered per unit of electricity. |
| SCOP, SPF | Seasonal COP (rated over a standard year) and seasonal performance factor (measured in the field over a year). |

## Ventilation systems

Swedish shorthand, as used in energy performance certificates.

| Code | Meaning |
| --- | --- |
| S | Natural (self-draught) ventilation, no fans. |
| F | Mechanical exhaust only. |
| FT | Mechanical supply and exhaust, no heat recovery. |
| FTX | Mechanical supply and exhaust with heat recovery. Called MVHR in English. |

## Swedish sources and rules

| Name | What it is |
| --- | --- |
| Boverket | The Swedish National Board of Housing, Building and Planning. Publishes the building code and the climate database used for carbon factors. |
| BBR | Boverket's building regulations (*Boverkets byggregler*), the building code. |
| BFS | Boverket's statute book (*Boverkets författningssamling*); BFS numbers identify regulations. |
| BEN | Boverket's rules for normal use in energy calculations (*Boverkets föreskrifter om fastställande av byggnadens energianvändning vid normalt brukande*), BFS 2016:12. |
| EPC | Energy performance certificate (*energideklaration*). Gives a building's measured energy use. |
| Fgeo | The geographic adjustment factor in BBR, which scales energy limits by municipality. |
| BETSI | Boverket's survey of the technical condition and energy use of Swedish buildings (report 2010), with measured indoor temperatures and air change. |
| Energimyndigheten | The Swedish Energy Agency. Its ER reports include STIL2 and heat-pump tests. |
| STIL2 | Energimyndigheten's survey of energy use in non-residential buildings, with on-site inspections. ER 2007:11 covers schools; ER 2007:34 covers offices. STIL3 is the later survey. |
| Sveby | An industry programme that publishes standard user inputs (*brukarindata*) for energy calculations in homes, offices and schools. |
| TABULA | A European project that defined typical residential buildings per country and era, with U-values and renovation measures. |
| SCB | Statistics Sweden. Source of the open municipal boundaries used for the climate-zone lookup. |
| TemaNord | Reports published by the Nordic Council of Ministers. |

## Carbon and cost

| Term | Meaning |
| --- | --- |
| EPD | Environmental product declaration: a verified life-cycle report for one product. |
| A1–A3, A4, A5, B4 | Life-cycle modules (EN 15978): product stage, transport to site, construction, and replacement during use. |
| Wikells | A Swedish construction price book (*Sektionsdata*). Its prices are licensed, so they are not shipped; see [renovation catalogue](renovation-catalogue.md#cost-attribute). |
