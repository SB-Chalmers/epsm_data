EPSM Data API reference
========================

Start with the `README <https://github.com/SB-Chalmers/epsm_data#readme>`_ and the
`catalogue guide <https://github.com/SB-Chalmers/epsm_data/blob/main/docs/catalogue.md>`_.
Use this reference when you need the details of an input, result or operation.

Catalogue
---------

.. autoclass:: epsm_data.Catalogue
   :members:

.. autoclass:: epsm_data.catalogue.ArchetypeKey

.. autoclass:: epsm_data.catalogue.ArchetypeSlot

.. autofunction:: epsm_data.sanity.check_catalogue

.. autofunction:: epsm_data.sanity.load_sanity_fixture

.. autoclass:: epsm_data.sources.SourceCache

.. autofunction:: epsm_data.catalogue.reference_construction_set

.. autofunction:: epsm_data.catalogue.reference_hvac_template

.. autofunction:: epsm_data.catalogue.export_nominal_constructions

.. autofunction:: epsm_data.catalogue.validate_nominal_handover

Archetypes and constructions
----------------------------

.. autoclass:: epsm_data.Archetype

.. autoclass:: epsm_data.domain.BuildingArchetype

.. autoclass:: epsm_data.ConstructionSet

.. autoclass:: epsm_data.Element

.. autoclass:: epsm_data.domain.WindowElement

.. autoclass:: epsm_data.Component

.. autoclass:: epsm_data.domain.LayerSlot

.. autoclass:: epsm_data.Layer

.. autoclass:: epsm_data.domain.LayerMaterial

.. autoclass:: epsm_data.Material

.. autoclass:: epsm_data.domain.OpaqueMaterial

.. autoclass:: epsm_data.domain.WindowMaterial

.. autoclass:: epsm_data.EnvironmentalFactor

.. autoclass:: epsm_data.domain.CarbonReference

.. autoclass:: epsm_data.domain.EmbodiedCarbon

.. autoclass:: epsm_data.domain.EnvelopePerformance

.. autoclass:: epsm_data.domain.BuildingElement

.. autoclass:: epsm_data.domain.Roughness

.. autoclass:: epsm_data.domain.ShearingLayer

.. autoclass:: epsm_data.domain.RenovationEvent

.. autofunction:: epsm_data.domain.build_construction_set

.. autofunction:: epsm_data.catalogue.build_archetype

.. autofunction:: epsm_data.catalogue.archetype_from_dict

.. autofunction:: epsm_data.catalogue.archetype_to_dict

.. autofunction:: epsm_data.catalogue.construction_set_from_dict

.. autofunction:: epsm_data.catalogue.construction_set_to_dict

Renovation catalogue
--------------------

.. autoclass:: epsm_data.RenovationCatalogue
   :members:

.. autoclass:: epsm_data.RenovationMeasure

.. autoclass:: epsm_data.renovation.RenovationCandidate

.. autoclass:: epsm_data.renovation.ParameterDefinition

.. autoclass:: epsm_data.renovation.Product

.. autoclass:: epsm_data.renovation.CostEstimate

.. autoclass:: epsm_data.renovation.CostItem

.. autoclass:: epsm_data.renovation.VentilationLayout

.. autoclass:: epsm_data.renovation.Payload

.. autoclass:: epsm_data.renovation.LayerAddition

.. autoclass:: epsm_data.renovation.WindowSwap

.. autoclass:: epsm_data.renovation.SystemSwap

.. autoclass:: epsm_data.renovation.HeatingSwap

.. autoclass:: epsm_data.renovation.DHWReduction

.. autoclass:: epsm_data.renovation.Airtightness

.. autoclass:: epsm_data.renovation.PVArray

.. autoclass:: epsm_data.renovation.ConstructionOperation

.. autoclass:: epsm_data.renovation.SystemOperation

.. autoclass:: epsm_data.renovation.AirtightnessOperation

.. autoclass:: epsm_data.renovation.DHWOperation

.. autoclass:: epsm_data.renovation.PVOperation

Operation and systems
---------------------

.. autoclass:: epsm_data.OperatingProfile

.. autoclass:: epsm_data.HVACTemplate

.. autofunction:: epsm_data.profiles.available_operating_profiles

.. autofunction:: epsm_data.profiles.load_operating_profile

.. autofunction:: epsm_data.profiles.select_operating_profile

.. autofunction:: epsm_data.swedish_calendar.school_days

.. autofunction:: epsm_data.swedish_calendar.swedish_active_dates

.. autofunction:: epsm_data.swedish_calendar.swedish_holidays

.. autofunction:: epsm_data.profiles.select_dhw_profile

.. autofunction:: epsm_data.profiles.select_epc_comparison_terms

.. autofunction:: epsm_data.profiles.energy_performance_number

.. autofunction:: epsm_data.profiles.energy_class

.. autoclass:: epsm_data.profiles.EnergyClass

.. autofunction:: epsm_data.profiles.load_standard_record

.. autofunction:: epsm_data.profiles.load_generic_other_template

.. autofunction:: epsm_data.templates.facade_assumptions

.. autofunction:: epsm_data.templates.heating_delivery_template

.. autofunction:: epsm_data.templates.ventilation_template_id

.. autofunction:: epsm_data.templates.ventilation_templates

.. autofunction:: epsm_data.templates.ventilation_fan_power

Energy carriers and end uses
----------------------------

.. autoclass:: epsm_data.contract.Carrier

.. autoclass:: epsm_data.contract.EndUse

.. autoclass:: epsm_data.contract.QuantityDriver

.. autofunction:: epsm_data.contract.boundary_name

Climate zones
-------------

.. autofunction:: epsm_data.climate_zones.climate_zone_for_point

.. autofunction:: epsm_data.climate_zones.climate_zone_for_county

.. autofunction:: epsm_data.climate_zones.climate_zone_for_building

.. autofunction:: epsm_data.climate_zones.build_climate_zone_boundaries

.. autoclass:: epsm_data.climate_zones.AmbiguousClimateZoneError

Municipalities
--------------

.. autofunction:: epsm_data.municipalities.municipality_for_point

.. autoclass:: epsm_data.municipalities.Municipality

.. autofunction:: epsm_data.municipalities.wgs84_to_sweref99tm

.. autofunction:: epsm_data.municipalities.build_municipality_boundaries
