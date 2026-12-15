EPSM Data API reference
========================

Start with the `README <https://github.com/SB-Chalmers/epsm_data#readme>`_ and the
`catalogue guide <https://github.com/SB-Chalmers/epsm_data/blob/main/docs/catalogue.md>`_.
Use this reference when you need the details of an input, result or operation.

Catalogue
---------

.. autoclass:: epsm_data.Catalogue
   :members:

.. autoclass:: epsm_data.ArchetypeKey

.. autoclass:: epsm_data.ArchetypeSlot

.. autofunction:: epsm_data.check_catalogue

.. autofunction:: epsm_data.load_sanity_fixture

.. autoclass:: epsm_data.SourceCache

.. autofunction:: epsm_data.reference_construction_set

.. autofunction:: epsm_data.reference_hvac_template

.. autofunction:: epsm_data.export_nominal_constructions

.. autofunction:: epsm_data.validate_nominal_handover

Archetypes and constructions
----------------------------

.. autoclass:: epsm_data.Archetype

.. autoclass:: epsm_data.BuildingArchetype

.. autoclass:: epsm_data.ConstructionSet

.. autoclass:: epsm_data.Element

.. autoclass:: epsm_data.WindowElement

.. autoclass:: epsm_data.Component

.. autoclass:: epsm_data.LayerSlot

.. autoclass:: epsm_data.Layer

.. autoclass:: epsm_data.LayerMaterial

.. autoclass:: epsm_data.Material

.. autoclass:: epsm_data.OpaqueMaterial

.. autoclass:: epsm_data.WindowMaterial

.. autoclass:: epsm_data.EnvironmentalFactor

.. autoclass:: epsm_data.CarbonReference

.. autoclass:: epsm_data.EmbodiedCarbon

.. autoclass:: epsm_data.EnvelopePerformance

.. autoclass:: epsm_data.BuildingElement

.. autoclass:: epsm_data.Roughness

.. autoclass:: epsm_data.ShearingLayer

.. autoclass:: epsm_data.RenovationEvent

.. autofunction:: epsm_data.build_construction_set

.. autofunction:: epsm_data.build_archetype

.. autofunction:: epsm_data.archetype_from_dict

.. autofunction:: epsm_data.archetype_to_dict

.. autofunction:: epsm_data.construction_set_from_dict

.. autofunction:: epsm_data.construction_set_to_dict

Renovation catalogue
--------------------

.. autoclass:: epsm_data.RenovationCatalogue
   :members:

.. autoclass:: epsm_data.RenovationMeasure

.. autoclass:: epsm_data.RenovationCandidate

.. autoclass:: epsm_data.ParameterDefinition

.. autoclass:: epsm_data.Product

.. autoclass:: epsm_data.CostEstimate

.. autoclass:: epsm_data.CostItem

.. autoclass:: epsm_data.VentilationLayout

.. autoclass:: epsm_data.Payload

.. autoclass:: epsm_data.LayerAddition

.. autoclass:: epsm_data.WindowSwap

.. autoclass:: epsm_data.SystemSwap

.. autoclass:: epsm_data.HeatingSwap

.. autoclass:: epsm_data.DHWReduction

.. autoclass:: epsm_data.Airtightness

.. autoclass:: epsm_data.PVArray

.. autoclass:: epsm_data.ConstructionOperation

.. autoclass:: epsm_data.SystemOperation

.. autoclass:: epsm_data.AirtightnessOperation

.. autoclass:: epsm_data.DHWOperation

.. autoclass:: epsm_data.PVOperation

Operation and systems
---------------------

.. autoclass:: epsm_data.OperatingProfile

.. autoclass:: epsm_data.HVACTemplate

.. autofunction:: epsm_data.available_operating_profiles

.. autofunction:: epsm_data.load_operating_profile

.. autofunction:: epsm_data.select_operating_profile

.. autofunction:: epsm_data.select_dhw_profile

.. autofunction:: epsm_data.select_epc_comparison_terms

.. autofunction:: epsm_data.load_standard_record

.. autofunction:: epsm_data.load_generic_other_template

.. autofunction:: epsm_data.facade_assumptions

.. autofunction:: epsm_data.heating_delivery_template

.. autofunction:: epsm_data.ventilation_template_id

.. autofunction:: epsm_data.ventilation_templates

.. autofunction:: epsm_data.ventilation_fan_power

Energy carriers and end uses
----------------------------

.. autoclass:: epsm_data.Carrier

.. autoclass:: epsm_data.EndUse

.. autoclass:: epsm_data.QuantityDriver

.. autofunction:: epsm_data.boundary_name

Climate zones
-------------

.. autofunction:: epsm_data.climate_zone_for_point

.. autofunction:: epsm_data.climate_zone_for_county

.. autofunction:: epsm_data.climate_zone_for_building

.. autofunction:: epsm_data.build_climate_zone_boundaries

.. autoclass:: epsm_data.AmbiguousClimateZoneError
