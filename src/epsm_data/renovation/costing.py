"""Cost-centre model: price a renovation candidate from public quantities and factors.

Per unit of one of Core's quantity drivers, a candidate's cost is built from cost
centres:

- **material**: quantities from the candidate's own layers (m³ of material per m² of
  element, from the layer thickness plus waste) and products (their unit per driver
  unit), each multiplied by a price factor in SEK per that unit;
- **labour**: hours per driver unit for the candidate's work type, times SEK per hour;
- **plant**: scaffolding, lifts and machines per driver unit for the work type;
- **transport**: a share of the material cost;
- **overhead**: a share of the direct cost (material, labour, plant and transport).

The sum is multiplied by the work type's calibration factor ``k_work``. The
factor calibrates price only, so labour hours are reported unscaled. Every
quantity and every price factor states its unit, and the model raises when they do
not match, so the result is always SEK per driver unit.

Examples
--------
>>> from epsm_data import Catalogue
>>> from epsm_data.renovation import RenovationCatalogue, load_cost_model
>>> renovations = RenovationCatalogue.load(Catalogue.load())
>>> model = load_cost_model()
>>> estimate = model.estimate(renovations.get("insulate_roof.attic_cellulose_300"))
>>> sorted({item.category for item in estimate.items})
['labour', 'material', 'overhead', 'plant', 'transport']
>>> [str(driver) for driver in estimate.drivers]
['element_area_m2']
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from math import isfinite

from ..contract import QuantityDriver
from ..io import read_dataset_json
from .candidates import CostEstimate, CostItem

#: Unit of one of each Core quantity driver.
DRIVER_UNITS = {
    QuantityDriver.ELEMENT_AREA_M2: "m2",
    QuantityDriver.WINDOW_AREA_M2: "m2",
    QuantityDriver.WINDOW_COUNT: "item",
    QuantityDriver.FLOOR_AREA_M2: "m2",
    QuantityDriver.AIRFLOW_L_S: "l/s",
    QuantityDriver.DUCT_LENGTH_M: "m",
    QuantityDriver.SUPPLY_TERMINAL_COUNT: "item",
    QuantityDriver.EXHAUST_TERMINAL_COUNT: "item",
    QuantityDriver.AHU_COUNT: "item",
    QuantityDriver.RISER_COUNT: "item",
    QuantityDriver.PV_AREA_M2: "m2",
    QuantityDriver.PV_CAPACITY_KWP: "kWp",
    QuantityDriver.HEATING_CAPACITY_KW: "kW",
    QuantityDriver.BUILDING: "building",
}
CENTRES = ("material", "labour", "plant")
STATUSES = ("sourced", "derived", "assumed")


def _number(value, name, *, zero=False):
    if (isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value)
            or value < 0 or (value == 0 and not zero)):
        raise ValueError(f"{name} must be a finite {'nonnegative' if zero else 'positive'} number")
    return float(value)


def _split(unit, name):
    """``"m3/m2"`` -> ("m3", "m2"); a unit without a slash is refused."""
    parts = unit.split("/") if isinstance(unit, str) else ()
    if len(parts) != 2 or not all(parts):
        raise ValueError(f"{name}: unit must read '<numerator>/<denominator>', got {unit!r}")
    return parts[0], parts[1]


@dataclass(frozen=True)
class PriceFactor:
    """Price of one unit of a cost centre's quantity, for example SEK per m³.

    Parameters
    ----------
    key : str
        Name that quantities refer to, such as ``"material.eps"``.
    centre : {"material", "labour", "plant"}
        Cost centre the factor prices.
    unit : str
        ``"SEK/<unit>"``, for example ``"SEK/m3"``, ``"SEK/h"`` or ``"SEK/item"``.
    value : float
        Price per unit in the model's currency and price year.
    status : {"sourced", "derived", "assumed"}
        How the value was obtained.
    source, note : str
        Key in the model's sources table, and what the value covers.
    """

    key: str
    centre: str
    unit: str
    value: float
    status: str
    source: str
    note: str = ""

    def __post_init__(self):
        if self.centre not in CENTRES:
            raise ValueError(f"{self.key}: unknown cost centre {self.centre!r}")
        if self.status not in STATUSES:
            raise ValueError(f"{self.key}: status must be one of {STATUSES}")
        object.__setattr__(self, "value", _number(self.value, f"{self.key} value"))
        _split(self.unit, self.key)

    @property
    def per(self):
        """The unit the price is given per, for example ``"m3"``."""
        return _split(self.unit, self.key)[1]


@dataclass(frozen=True)
class Quantity:
    """An amount of something per unit of a Core quantity driver."""

    driver: QuantityDriver
    factor: str
    quantity: float
    unit: str
    description: str = ""

    def __post_init__(self):
        object.__setattr__(self, "driver", QuantityDriver(self.driver))
        object.__setattr__(self, "quantity", _number(self.quantity, f"{self.factor} quantity",
                                                     zero=True))
        numerator, denominator = _split(self.unit, self.factor)
        if denominator != DRIVER_UNITS[self.driver]:
            raise ValueError(f"{self.factor}: quantity unit {self.unit!r} is not per "
                             f"{DRIVER_UNITS[self.driver]!r}, the unit of {self.driver.value}")

    def cost(self, factor):
        """SEK per driver unit; raises when the price factor is for another unit."""
        if factor.per != _split(self.unit, self.factor)[0]:
            raise ValueError(f"{self.factor}: quantity in {self.unit!r} cannot be priced with "
                             f"{factor.unit!r}")
        return self.quantity * factor.value


@dataclass(frozen=True)
class WorkType:
    """Labour hours and plant per driver unit for one kind of work."""

    work_type_id: str
    description: str
    labour: tuple[Quantity, ...]
    plant: tuple[Quantity, ...]
    status: str
    note: str = ""


@dataclass(frozen=True)
class ExistingEquipmentCost:
    """Replacement price and removal labour of equipment a building already has.

    Parameters
    ----------
    product_id : str
        Product from ``RenovationCatalogue.existing_equipment()`` or the catalogue,
        such as ``"heat_generator.boiler_oil"`` or ``"fan.exhaust_300"``.
    unit : {"kW", "item"}
        Unit of the product's quantity.
    replacement_per_item, replacement_per_unit : float
        All-in price of buying it again like for like, in the model's currency:
        per piece of equipment and per unit of its quantity. For ``unit="item"``
        the quantity is the number of pieces and only the per-unit price applies.
    removal_hours_per_item, removal_hours_per_unit : float
        Labour hours to take it out, per piece and per unit of its quantity.
    replacement_status, removal_status : {"sourced", "derived", "assumed"}
        How each value was obtained.
    source : str
        Key of the replacement price in the model's sources table.
    replacement_note, removal_note : str
        What each value covers and where it comes from.
    """

    product_id: str
    unit: str
    replacement_per_item: float
    replacement_per_unit: float
    removal_hours_per_item: float
    removal_hours_per_unit: float
    replacement_status: str
    removal_status: str
    source: str
    replacement_note: str = ""
    removal_note: str = ""

    def __post_init__(self):
        if self.unit not in ("kW", "item"):
            raise ValueError(f"{self.product_id}: unit must be 'kW' or 'item'")
        for name in ("replacement_per_item", "replacement_per_unit",
                     "removal_hours_per_item", "removal_hours_per_unit"):
            object.__setattr__(self, name, _number(
                getattr(self, name), f"{self.product_id} {name}", zero=True))
        for status in (self.replacement_status, self.removal_status):
            if status not in STATUSES:
                raise ValueError(f"{self.product_id}: status must be one of {STATUSES}")

    def _pieces(self, quantity):
        quantity = _number(quantity, f"{self.product_id} quantity")
        return (quantity if self.unit == "item" else 1.0), quantity


@dataclass(frozen=True)
class CostModel:
    """Quantities, price factors and calibration for pricing renovation candidates.

    Load the packaged model with :func:`load_cost_model`. A researcher can copy
    ``cost_model.json`` or ``cost_calibration.json``, change any row and load the copy.
    """

    currency: str
    price_year: int
    includes_vat: bool
    factors: dict
    shares: dict
    waste: float
    materials: dict
    products: dict
    work_types: dict
    measures: dict
    unpriced: dict
    k_work: dict
    sources: dict = field(default_factory=dict)
    calibration_basis: str = ""
    fitted_to: str | None = None
    fitted_work_types: frozenset | None = None
    existing_equipment: dict = field(default_factory=dict)
    removal_work_type: str | None = None

    def factor(self, key):
        try:
            return self.factors[key]
        except KeyError:
            raise KeyError(f"No price factor {key!r}") from None

    def quantities(self, candidate):
        """Material quantities per driver unit, from layers, products and extra rows."""
        spec = self._spec(candidate)
        rows = []
        payload = candidate.payload
        if payload.kind == "layer_addition":
            if not payload.components:
                raise ValueError(f"{candidate.candidate_id}: payload is not resolved")
            # Layers whose price is one of the measure's extra rows, such as a render
            # system priced per m² of facade.
            covered = set(spec.get("layers_in_extra_materials", ()))
            for component in payload.components:
                for slot in component.layers:
                    for share in slot.layer.materials:
                        name = share.material.name
                        if name in covered:
                            continue
                        # A measure can price a material with another factor, where the
                        # same material is used in a cheaper or dearer form of work.
                        factor = spec.get("material_factors", {}).get(name)
                        factor = factor or self.materials.get(name)
                        if factor is None:
                            raise KeyError(f"{candidate.candidate_id}: no price factor mapped "
                                           f"for material {name!r}")
                        volume = share.thickness * share.area_fraction * (1 + self.waste)
                        rows.append(Quantity(QuantityDriver.ELEMENT_AREA_M2,
                                             factor, volume, "m3/m2",
                                             f"{slot.layer.name}, plus {self.waste:.0%} waste"))
        for product in candidate.products:
            if product.product_id not in self.products:
                raise KeyError(f"{candidate.candidate_id}: no price factor mapped for product "
                               f"{product.product_id!r}")
            rows.append(Quantity(product.driver, self.products[product.product_id],
                                 product.quantity_per_driver,
                                 f"{product.unit}/{DRIVER_UNITS[product.driver]}",
                                 product.description))
        rows.extend(Quantity(**row) for row in spec["extra_materials"])
        return tuple(rows)

    def estimate(self, candidate, *, k_work=None):
        """Price ``candidate`` as a :class:`CostEstimate` with one item per centre and driver.

        Parameters
        ----------
        candidate : RenovationCandidate
            A candidate from a resolved :class:`RenovationCatalogue`.
        k_work : float, optional
            Overrides the calibration factor of the candidate's work type.

        Raises
        ------
        ValueError
            The candidate is listed as unpriced, or a quantity and its price factor
            have different units.
        """
        spec = self._spec(candidate)
        work = self.work_types[spec["work_type"]]
        k = self.k_work.get(work.work_type_id, 1.0) if k_work is None else k_work
        k = _number(k, "k_work")
        totals = defaultdict(float)
        hours = defaultdict(float)
        for row in self.quantities(candidate):
            totals[("material", row.driver)] += row.cost(self._centre(row.factor, "material"))
        labour = self._centre("labour.hour", "labour")
        for row in work.labour:
            totals[("labour", row.driver)] += row.cost(labour)
            hours[row.driver] += row.quantity
        for row in work.plant:
            totals[("plant", row.driver)] += row.cost(self._centre(row.factor, "plant"))
        drivers = list(dict.fromkeys(driver for _, driver in totals))
        transport = self.shares["transport"]["value"]
        overhead = self.shares["overhead"]["value"]
        items = []
        for driver in drivers:
            material = totals[("material", driver)]
            direct = {c: totals[(c, driver)] for c in CENTRES}
            direct["transport"] = material * transport
            direct["overhead"] = sum(direct.values()) * overhead
            for category, value in direct.items():
                if value == 0:
                    continue
                items.append(CostItem(
                    category=category, rate=round(k * value, 2), driver=driver.value,
                    description=f"{work.description} ({category})",
                    labour_hours=round(hours[driver], 4) if category == "labour" else None,
                    source=f"epsm cost model, work type {work.work_type_id}"))
        notes = [f"Modelled from cost centres; work type {work.work_type_id}, k_work {k:g}"
                 + ("" if self._is_fitted(work.work_type_id) else " (uncalibrated)") + "."]
        if spec.get("note"):
            notes.append(spec["note"])
        if work.note:
            notes.append(work.note)
        return CostEstimate(currency=self.currency, price_year=self.price_year,
                            items=tuple(items), includes_vat=self.includes_vat,
                            source_references=("epsm_data cost_model.json",),
                            notes=tuple(notes))

    def replacement_cost(self, product_id, quantity):
        """Price of buying existing equipment again, like for like.

        Parameters
        ----------
        product_id : str
            Existing-equipment product, such as ``"heat_generator.boiler_oil"``.
        quantity : float
            Size in the product's unit: rated kW of one heat generator, or the
            number of ventilation units.

        Returns
        -------
        float
            All-in price in the model's currency and price year, excluding VAT.
            It is not scaled by a calibration factor.

        Examples
        --------
        >>> model = load_cost_model()
        >>> model.replacement_cost("heat_generator.district_heating_substation", 12.0)
        41220.0
        """
        row = self._equipment(product_id)
        pieces, quantity = row._pieces(quantity)
        per_item = row.replacement_per_item if row.unit != "item" else 0.0
        return round(pieces * per_item + quantity * row.replacement_per_unit, 2)

    def removal_hours(self, product_id, quantity):
        """Labour hours to take out existing equipment of this size."""
        row = self._equipment(product_id)
        pieces, quantity = row._pieces(quantity)
        per_item = row.removal_hours_per_item if row.unit != "item" else 0.0
        return pieces * per_item + quantity * row.removal_hours_per_unit

    def removal_cost(self, product_id, quantity, *, k_work=None):
        """Price of taking out existing equipment when a measure replaces it.

        Labour hours at the labour rate plus the overhead share, times the
        calibration factor of the removal work type. It is a labour cost.

        Parameters
        ----------
        product_id : str
            Existing-equipment product, such as ``"fan.exhaust_300"``.
        quantity : float
            Size in the product's unit: rated kW of one heat generator, or the
            number of ventilation units.
        k_work : float, optional
            Overrides the calibration factor of the removal work type.

        Examples
        --------
        >>> model = load_cost_model()
        >>> model.removal_cost("fan.exhaust_300", 2.0)
        1863.0
        """
        if k_work is None:
            k_work = self.k_work.get(self.removal_work_type, 1.0)
        rate = self._centre("labour.hour", "labour").value
        overhead = self.shares["overhead"]["value"]
        hours = self.removal_hours(product_id, quantity)
        return round(_number(k_work, "k_work") * hours * rate * (1 + overhead), 2)

    def _equipment(self, product_id):
        try:
            return self.existing_equipment[product_id]
        except KeyError:
            raise KeyError(f"The cost model has no existing equipment {product_id!r}") from None

    def _is_fitted(self, work_type_id):
        """Whether the work type's factor was fitted; a file without a fit list fits all."""
        if not self.fitted_to:
            return False
        return self.fitted_work_types is None or work_type_id in self.fitted_work_types

    def priced(self):
        """Candidate ids the model prices."""
        return tuple(self.measures)

    def _spec(self, candidate):
        cid = candidate.candidate_id
        if cid in self.unpriced:
            raise ValueError(f"{cid} is not priced on its own: {self.unpriced[cid]}")
        try:
            return self.measures[cid]
        except KeyError:
            raise KeyError(f"The cost model has no entry for {cid}") from None

    def _centre(self, key, centre):
        factor = self.factor(key)
        if factor.centre != centre:
            raise ValueError(f"{key} is a {factor.centre} factor, not {centre}")
        return factor


def _quantities(rows):
    return tuple(Quantity(**row) for row in rows)


def load_cost_model(path=None, *, calibration=None):
    """Load the cost-centre model and its calibration factors.

    Parameters
    ----------
    path : str or Path, optional
        A copy of ``cost_model.json``; the packaged file by default.
    calibration : str or Path, optional
        A copy of ``cost_calibration.json``; the packaged file by default.

    Returns
    -------
    CostModel
    """
    data = read_dataset_json("renovation", "cost_model.json", path or None)
    cal = read_dataset_json("renovation", "cost_calibration.json", calibration or None)
    factors = {row["key"]: PriceFactor(**row) for row in data["price_factors"]}
    for row in factors.values():
        if row.source not in data["sources"]:
            raise ValueError(f"{row.key}: source {row.source!r} is not in the sources table")
    work_types = {}
    for row in data["work_types"]:
        work_types[row["id"]] = WorkType(
            row["id"], row["description"],
            _quantities({"factor": "labour.hour", **r} for r in row["labour"]),
            _quantities(row["plant"]), row["status"], row.get("note", ""))
    measures = {}
    for row in data["measures"]:
        if row["work_type"] not in work_types:
            raise ValueError(f"{row['candidate_id']}: unknown work type {row['work_type']!r}")
        for name, key in row.get("material_factors", {}).items():
            if key not in factors:
                raise ValueError(f"{row['candidate_id']}: unknown price factor {key!r} "
                                 f"for material {name!r}")
        measures[row["candidate_id"]] = row
    table = data.get("existing_equipment", {})
    equipment = {}
    for row in table.get("products", ()):
        buy, remove = row["replacement"], row["removal"]
        if buy["source"] not in data["sources"]:
            raise ValueError(f"{row['product_id']}: source {buy['source']!r} is not in the "
                             "sources table")
        equipment[row["product_id"]] = ExistingEquipmentCost(
            row["product_id"], row["unit"], buy["per_item"], buy["per_unit"],
            remove["hours_per_item"], remove["hours_per_unit"], buy["status"],
            remove["status"], buy["source"], buy.get("note", ""), remove.get("note", ""))
    removal_work_type = table.get("removal_work_type")
    if equipment and removal_work_type not in work_types:
        raise ValueError(f"Unknown removal work type {removal_work_type!r}")
    unknown = set(cal["k_work"]) - set(work_types)
    if unknown:
        raise ValueError(f"Calibration names unknown work types: {sorted(unknown)}")
    return CostModel(
        currency=data["currency"], price_year=data["price_year"],
        includes_vat=data["includes_vat"], factors=factors, shares=data["shares"],
        waste=_number(data["waste"]["default"], "waste", zero=True),
        materials=dict(data["materials"]), products=dict(data["products"]),
        work_types=work_types, measures=measures, unpriced=dict(data["unpriced"]),
        k_work={k: _number(v, f"k_work {k}") for k, v in cal["k_work"].items()},
        sources=dict(data["sources"]), calibration_basis=cal.get("basis", ""),
        fitted_to=cal.get("fitted_to"),
        fitted_work_types=frozenset(cal["fit"]) if "fit" in cal else None,
        existing_equipment=equipment,
        removal_work_type=removal_work_type)
