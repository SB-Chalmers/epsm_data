"""Reusable Core-neutral operating and HVAC input templates.

Data owns named inputs and their sources. Consumers construct physics objects,
expand calendars, and validate the requirements of a particular simulation.
"""

import json
import logging
import math
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from .domain.editing import Editable
from .io import read_dataset_json

logger = logging.getLogger(__name__)


def _representation(record, identity):
    label = repr(identity)
    if len(label) > 80:
        label = repr(identity[:8] + "…")
    if len(label) > 80:
        label = "'…'"
    return f"{type(record).__name__}(id={label}, inputs={len(record.values)}, sources={len(record.source_references)})"


def _freeze(value):
    if isinstance(value, Mapping):
        return MappingProxyType({k: _freeze(v) for k, v in value.items()})
    if isinstance(value, (tuple, list)):
        return tuple(_freeze(v) for v in value)
    return value


def _plain(value):
    if isinstance(value, Mapping):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(v) for v in value]
    return value


def _validate_template(record, identity):
    if not isinstance(identity, str) or not identity.strip():
        raise ValueError("Template identity must be nonempty")
    if not isinstance(record.values, Mapping):
        raise ValueError("Template values must be a mapping")
    try:
        json.dumps(_plain(record.values), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError("Template inputs must be finite JSON-compatible data") from exc
    for field in ("source_references", "notes"):
        value = tuple(getattr(record, field))
        if any(not isinstance(item, str) or not item.strip() for item in value):
            raise ValueError(f"{field} must contain nonempty text")
        object.__setattr__(record, field, value)
    object.__setattr__(record, "values", _freeze(record.values))


@dataclass(frozen=True, repr=False)
class OperatingProfile(Editable):
    """Portable operating assumptions, with their sources and completion notes.

    Values are finite JSON-compatible inputs, frozen defensively on construction.
    Standard records retain their source schema. Custom profiles may supply a
    ``building_assumptions`` mapping; Core owns its physical validation and
    conversion. Construction and inspection perform no I/O.
    """

    profile_id: str
    values: Mapping
    source_references: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    def __post_init__(self):
        _validate_template(self, self.profile_id)

    def __deepcopy__(self, memo):
        # All JSON containers and text sequences are frozen on construction.
        return self

    def to_dict(self):
        """Return a detached JSON-compatible record, without writing files."""
        return {
            "profile_id": self.profile_id,
            "values": _plain(self.values),
            "source_references": list(self.source_references),
            "notes": list(self.notes),
        }

    @classmethod
    def from_dict(cls, data):
        """Restore a portable profile without loading a standard or catalogue."""
        return cls(**data)

    def __repr__(self):
        return _representation(self, self.profile_id)

    __str__ = __repr__

    def summary(self):
        """Inspect complete loaded inputs and requirements as detached data."""
        return self.to_dict()


@dataclass(frozen=True, repr=False)
class HVACTemplate(Editable):
    """Portable, immutable system inputs; Core owns installed-system validation."""

    template_id: str
    values: Mapping
    source_references: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    def __post_init__(self):
        _validate_template(self, self.template_id)

    def __reduce__(self):
        # The read-only values cannot be pickled; parallel runs need that.
        return type(self).from_dict, (self.to_dict(),)

    def __deepcopy__(self, memo):
        # All JSON containers and text sequences are frozen on construction.
        return self

    def to_dict(self):
        """Return a JSON-compatible mapping."""
        return {
            "template_id": self.template_id,
            "values": _plain(self.values),
            "source_references": list(self.source_references),
            "notes": list(self.notes),
        }

    @classmethod
    def from_dict(cls, data):
        """Rebuild a template from ``to_dict`` output."""
        return cls(**data)

    def __repr__(self):
        return _representation(self, self.template_id)

    __str__ = __repr__

    def summary(self):
        """Inspect complete loaded system inputs without I/O."""
        return self.to_dict()


STANDARD_PROFILES = (
    "sveby_residential_v2",
    "sveby_office_v1",
    "sveby_school_v1",
    "sveby_preschool_v1",
    "dhw_epc_normal_use_v1",
    "generic_other",
    "measured_use_v1",
    "school_day_v1",
    "epc_comparison_v1",
    "fgeo_bfs_2026_9",
    "energy_class_bfs_2026_10",
)
# Selected explicitly, or read through a selector; none is a complete operating profile.
_PARTIAL_PROFILES = (
    "dhw_epc_normal_use_v1",
    "measured_use_v1",
    "school_day_v1",
    "epc_comparison_v1",
    "fgeo_bfs_2026_9",
    "energy_class_bfs_2026_10",
)

_IDENTITIES = dict(
    zip(
        STANDARD_PROFILES,
        (
            "sveby.residential.v2.0.2024-11-11",
            "sveby.office.v1.0.2012-10-10",
            "sveby.school.v1.0.2016-05-16",
            "sveby.preschool.v1.0.2016-05-16",
            "ben.dhw.normal_use.v1",
            "epsm.generic_other.v1",
            "epsm.measured_use.v1",
            "epsm.school_day.v1",
            "epsm.epc_comparison.v1",
            "boverket.fgeo.bfs_2026_9",
            "boverket.energy_class.bfs_2026_10",
        ),
    )
)


def load_standard_record(name):
    """Read one bundled JSON record, validating source identity and structure.

    Reads packaged files only, never the source URI. Returns detached plain data.
    Unknown names or malformed records raise ValueError; absent package files
    raise FileNotFoundError. Source editions are provenance, not release chains.
    """
    if name not in STANDARD_PROFILES:
        raise ValueError(f"Unknown named profile: {name}")
    record = read_dataset_json("profiles", f"{name}.json")
    if (
        not isinstance(record, dict)
        or record.get("profile_id") != _IDENTITIES[name]
        or not isinstance(record.get("source_uri"), str)
        or not record["source_uri"]
    ):
        raise ValueError(f"Bundled profile {name!r} has an unexpected source identity")
    if name.startswith("sveby_") and (
        record.get("schema_version") != 1
        or not isinstance(record.get("use"), dict)
        or not isinstance(record.get("applicability"), dict)
        or not isinstance(record.get("requirements"), list)
    ):
        raise ValueError(f"Bundled profile {name!r} has an unsupported structure")
    # Use the same finite/portable boundary as custom definitions.
    OperatingProfile(record["profile_id"], record)
    logger.debug("Loaded operating definition %s", record["profile_id"])
    return record


def load_operating_profile(name):
    """Read a named immutable definition from packaged data, with no Core import.

    The explicit ``generic_other`` record is a labelled screening assumption.
    BEN's aggregate record is inspectable here; use ``select_dhw_profile`` for
    a type-specific coefficient and source locator.
    """
    values = load_standard_record(name)
    return OperatingProfile(
        values["profile_id"], values, (values["source_uri"],), tuple(values.get("notes", ()))
    )


def load_generic_other_template():
    """Plain inputs consumed by Core's calendar and UseSpec factory."""
    return load_standard_record("generic_other")


def available_operating_profiles():
    """Read the immutable operating-profile index and applicability metadata.

    Keys are names accepted by :func:`load_operating_profile`. Each value is a
    portable definition whose ``values`` includes applicability and requirements.
    BEN DHW, measured use and the school day are separate explicit
    selections, not complete operating profiles. This reads five packaged records; no catalogue, network
    or Core is needed.
    """
    return MappingProxyType(
        {
            name: load_operating_profile(name)
            for name in STANDARD_PROFILES
            if name not in _PARTIAL_PROFILES
        }
    )


def select_operating_profile(building_type, *, standard="sveby", version=None, era=None,
                             internal_gains="sveby", night_setpoint_c=None,
                             closed_setpoint_c=None):
    """Read a supported operating definition for an explicitly selected use.

    Supports single_family/multi_family (residential 2), office (1), school (1)
    and preschool (1). Version accepts the source major edition, e.g. ``"2"`` or ``"2.0"``.
    A small-house selection records Sveby's permitted residential fallback.
    Unsupported uses, standards and versions raise ValueError; no generic
    fallback, installed HVAC, project calendar or reference area is inferred.

    ``standard="measured"`` returns the same Sveby record with the measured
    Swedish stock-operation values of ``measured_use_v1`` substituted, for
    simulating existing buildings against measured energy use. Inputs that vary
    with construction era require ``era`` (``"SE.01"`` to ``"SE.07"``); today that is
    the multifamily heating setpoint, so multifamily needs ``era`` and office does not. A use
    with no adopted measured value returns its Sveby record with a note saying
    so. The record keeps the Sveby schema, so Core resolves it unchanged.

    ``internal_gains="measured"`` is a separate opt-in that replaces the
    business electricity, which sets equipment gains, with a measured stock
    value where one is adopted: office 57.1 kWh/m2 Atemp per year from
    Energimyndigheten's STIL survey, against Sveby's 50. It is not tested against
    the validation cohort. Other uses keep their Sveby value with a note. It works
    with either ``standard``.

    For a school or preschool, ``standard="measured"`` keeps Sveby's yearly
    electricity, body heat and hot water, and describes when the building is used: a
    day that builds up and tapers off, some electricity at night, and any number of
    days in use, such as :func:`epsm_data.swedish_calendar.school_days` gives. These are
    EPSM assumptions, explained in ``load_standard_record("school_day_v1")``.

    The heating of a school or preschool stays on all year unless you lower it, with
    either ``standard``: ``night_setpoint_c`` is the setpoint at night, every day, and
    ``closed_setpoint_c`` the one on weekends and other closed days. 18 °C is a
    reasonable value for a school that lowers its heating.

    Examples
    --------
    >>> profile = select_operating_profile("multi_family")
    >>> profile.values["use"]["dhw_kwh_m2_year"]
    21.0
    >>> school = select_operating_profile("school", closed_setpoint_c=18)
    >>> school.values["use"]["closed_setpoint_c"]
    18.0
    """
    names = {
        "single_family": ("sveby_residential_v2", "2"),
        "multi_family": ("sveby_residential_v2", "2"),
        "office": ("sveby_office_v1", "1"),
        "school": ("sveby_school_v1", "1"),
        "preschool": ("sveby_preschool_v1", "1"),
    }
    if standard not in ("sveby", "measured") or building_type not in names:
        raise ValueError(f"Unsupported operating profile selection: {standard}/{building_type}")
    if internal_gains not in ("sveby", "measured"):
        raise ValueError(f"internal_gains must be 'sveby' or 'measured', not {internal_gains!r}")
    if era is not None and standard != "measured":
        raise ValueError("era selects measured-use values; Sveby normal use does not vary with era")
    name, edition = names[building_type]
    if version not in (None, edition, f"{edition}.0"):
        raise ValueError(f"Unsupported {building_type} operating profile version: {version!r}")
    profile = load_operating_profile(name)
    if building_type == "single_family":
        profile = profile.with_changes(
            notes=profile.notes
            + (
                "Explicit single-family fallback permitted by Sveby residential 2.0; primary scope is multi-family.",
            )
        )
    if standard == "measured":
        profile = _measured_use(profile, building_type, era)
    if internal_gains == "measured":
        profile = _measured_internal_gains(profile, building_type)
    if standard == "measured" and building_type in ("school", "preschool"):
        profile = _school_day(profile, building_type)
    if night_setpoint_c is not None or closed_setpoint_c is not None:
        profile = _lower_setpoint(profile, building_type, night_setpoint_c, closed_setpoint_c)
    return profile


def _school_day(profile, building_type):
    """Describe when a school is used, keeping Sveby's yearly totals."""
    record = load_standard_record("school_day_v1")
    values = _plain(profile.values)
    values["completion_inputs"].update(
        ventilation_start_hour=record["ventilation"]["start_hour"],
        ventilation_hours=record["ventilation"]["hours"],
        day_shapes=record["day_shapes"][building_type],
    )
    identity = f"{profile.profile_id}.school_day"
    values["profile_id"] = identity
    values["school_day"] = {
        "profile_id": record["profile_id"],
        "base_profile_id": profile.profile_id,
        "selection_note": record["selection_note"],
    }
    return OperatingProfile(
        identity,
        values,
        profile.source_references,
        profile.notes
        + (
            "The day builds up and tapers off, with some electricity at night and on closed "
            "days: EPSM assumptions that keep Sveby's yearly electricity, body heat and hot water.",
        ),
    )


def _lower_setpoint(profile, building_type, night_c, closed_c):
    """Lower the heating setpoint of a school at night, on closed days, or both."""
    record = load_standard_record("school_day_v1")
    if building_type not in record["applies_to"]:
        raise ValueError(
            "night_setpoint_c and closed_setpoint_c are for "
            f"{' and '.join(record['applies_to'])} buildings, not {building_type}"
        )
    normal = profile.values["use"]["heating_setpoint_c"]
    values = _plain(profile.values)
    hours = values["completion_inputs"]
    start = record["lower_setpoint"]["normal_setpoint_start_hour"]
    end = max(
        hours["operating_start_hour"] + hours["operating_hours"],
        hours.get("ventilation_start_hour", 0) + hours.get("ventilation_hours", 0),
    )
    hours.update(setpoint_start_hour=start, setpoint_hours=end - start)
    identity, said = profile.profile_id, []
    for name, value, when in (
        ("night", night_c, f"at night, {end:02d}:00 to {start:02d}:00"),
        ("closed", closed_c, "on weekends and other closed days"),
    ):
        if value is None:
            continue
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not 5 <= value <= normal
        ):
            raise ValueError(
                f"{name}_setpoint_c is a temperature from 5 to {normal:g} °C, "
                f"the setpoint when the building is in use; got {value!r}"
            )
        values["use"][f"{name}_setpoint_c"] = float(value)
        identity += f".{name}_{value:g}c"
        said.append(f"{value:g} °C {when}")
    values["profile_id"] = identity
    return OperatingProfile(
        identity,
        values,
        profile.source_references,
        profile.notes
        + (f"Heating setpoint {normal:g} °C in use and {' and '.join(said)}: given by the user.",),
    )


def _measured_internal_gains(profile, building_type):
    """Substitute the opt-in measured internal gains into a selected profile."""
    record = load_standard_record("measured_use_v1")["internal_gains"]
    overrides = record["types"].get(building_type)
    if overrides is None:
        return profile.with_changes(
            notes=profile.notes
            + (f"Measured internal gains: none adopted for {building_type}. "
               f"{record['not_adopted'][building_type]}",)
        )
    values = _plain(profile.values)
    changed = []
    for key, value in overrides["use"].items():
        values["use"][key] = value
        changed.append(f"use.{key}")
    identity = f"{profile.profile_id}.measured_gains"
    values["profile_id"] = identity
    values["measured_internal_gains"] = {
        "status": record["status"],
        "changed": changed,
        "source_locators": overrides["source_locators"],
        "selection_note": record["selection_note"],
    }
    return OperatingProfile(
        identity,
        values,
        profile.source_references + (overrides["source_uri"],),
        profile.notes + ("Measured internal gains replace " + ", ".join(changed)
                         + "; not tested against the validation cohort.",),
    )


def _measured_use(profile, building_type, era):
    """Substitute the adopted measured-use values into a selected Sveby profile."""
    record = load_standard_record("measured_use_v1")
    overrides = record["types"].get(building_type)
    if overrides is None:
        return profile.with_changes(
            notes=profile.notes
            + (f"Measured use: no value adopted for {building_type}. {record['not_adopted'][building_type]}",)
        )
    values = _plain(profile.values)
    changed = []
    for section in ("use", "operation_inputs"):
        for key, value in overrides.get(section, {}).items():
            if key.endswith("_by_era"):
                if era not in value:
                    raise ValueError(f"Measured {building_type} {key} requires an era in {sorted(value)}")
                key, value = key.removesuffix("_by_era"), value[era]
            values[section][key] = value
            changed.append(f"{section}.{key}")
    identity = f"{record['profile_id']}.{building_type}" + (f".{era}" if era else "")
    values["profile_id"] = identity
    values["measured_use"] = {
        "profile_id": record["profile_id"],
        "base_profile_id": profile.profile_id,
        "era": era,
        "changed": changed,
        "ventilation": overrides.get("ventilation", {}),
        "source_locators": overrides["source_locators"],
        "selection_note": record["selection_note"],
    }
    return OperatingProfile(
        identity,
        values,
        profile.source_references + (record["source_uri"],),
        profile.notes + ("Measured use replaces " + ", ".join(changed) + " with measured stock operation.",),
    )


def select_dhw_profile(building_type, *, purpose, version="1"):
    """Read an explicitly selected BEN normal-use useful DHW coefficient.

    ``purpose="epc_normal_use"`` is mandatory. Version ``"1"`` represents BEN
    BFS 2016:12 amended by BFS 2017:6, before production efficiency. Values use
    Atemp and exclude circulation/storage losses. This changes no operating
    profile and supplies no calendar. Unsupported selectors raise ValueError.
    """
    if purpose != "epc_normal_use" or version != "1":
        raise ValueError(f"Unsupported DHW selection: purpose={purpose!r}, version={version!r}")
    data = load_standard_record("dhw_epc_normal_use_v1")
    if building_type not in data["dhw_kwh_m2_year_by_type"]:
        raise ValueError(f"Unsupported DHW building type: {building_type!r}")
    values = {
        key: data[key]
        for key in (
            "schema_version",
            "purpose",
            "version",
            "area_basis",
            "source_uri",
            "standard_name",
            "energy_boundary",
            "excluded",
            "selection_note",
        )
    }
    values.update(
        profile_id=f"{data['profile_id']}.{building_type}",
        building_type=building_type,
        dhw_kwh_m2_year=data["dhw_kwh_m2_year_by_type"][building_type],
        source_locator=data["source_locator_by_type"][building_type],
    )
    return OperatingProfile(
        values["profile_id"], values, (data["source_uri"],), (data["selection_note"],)
    )


def select_epc_comparison_terms(building_type, *, municipality_code=None):
    """Read the heat a measured EPC figure includes and a simulation does not.

    Returns window airing and hot-water circulation in kWh/m2 Atemp per year,
    before the heating system's efficiency or seasonal COP. Housing airing is
    scaled by the municipality's Fgeo (BFS 2026:9), so ``municipality_code`` is
    required for it. Circulation is BEN's share of normal-use hot water, and is
    None where BEN defines no share. These are definitions: which types a
    comparison applies them to is its own decision. Unsupported selectors raise
    ValueError.

    Examples
    --------
    >>> terms = select_epc_comparison_terms("multi_family", municipality_code="1485")
    >>> round(terms.values["window_airing_kwh_m2_year"], 2)
    3.6
    """
    data = load_standard_record("epc_comparison_v1")
    if building_type not in data["window_airing"]:
        raise ValueError(f"Unsupported EPC comparison building type: {building_type!r}")
    airing = data["window_airing"][building_type]
    circulation = data["hot_water_circulation"]
    fgeo = None
    if airing["fgeo_scaled"]:
        table = load_standard_record("fgeo_bfs_2026_9")["fgeo_by_municipality"]
        if municipality_code not in table:
            raise ValueError(f"{building_type} airing requires a municipality code in BFS 2026:9, not {municipality_code!r}")
        fgeo = table[municipality_code]
    defined = building_type in circulation["applies_to"]
    hot_water = select_dhw_profile(building_type, purpose="epc_normal_use").values["dhw_kwh_m2_year"]
    values = {
        "schema_version": data["schema_version"],
        "purpose": data["purpose"],
        "profile_id": f"{data['profile_id']}.{building_type}",
        "building_type": building_type,
        "area_basis": data["area_basis"],
        "source_uri": data["source_uri"],
        "energy_boundary": data["energy_boundary"],
        "selection_note": data["selection_note"],
        "window_airing_kwh_m2_year": airing["kwh_m2_year"] * (1 if fgeo is None else fgeo),
        "fgeo": fgeo,
        "window_airing_source_locator": airing["source_locator"],
        "hot_water_circulation_kwh_m2_year": hot_water * (1 / circulation["delivered_hot_water_share"] - 1)
        if defined
        else None,
        "hot_water_circulation_source_locator": circulation["source_locator"]
        if defined
        else circulation["not_defined"][building_type],
    }
    return OperatingProfile(values["profile_id"], values, (data["source_uri"],), (data["selection_note"],))


def energy_performance_number(delivered_kwh, atemp_m2):
    """Weight a year's delivered energy per carrier and divide by Atemp (BFS 2026:9).

    ``delivered_kwh`` maps Boverket's carriers (``electricity``,
    ``district_heating``, ``district_cooling``, ``renewable_fuel``,
    ``fossil_fuel``) to the energy delivered in a normal year for heating,
    comfort cooling, hot tap water, ventilation and fixed lighting in common
    areas. On-site solar, wind and ambient heat are not delivered energy. Which
    uses the caller's figures cover is the caller's to report: this only
    weights them. Returns kWh/m² per year. Unknown carriers, negative or
    non-finite values and a non-positive area raise ValueError.

    Examples
    --------
    >>> energy_performance_number({"district_heating": 12000, "electricity": 2000}, 120)
    100.0
    """
    weights = load_standard_record("energy_class_bfs_2026_10")["energy_performance_number"]["weighting_factors"]
    if not (isinstance(atemp_m2, (int, float)) and math.isfinite(atemp_m2) and atemp_m2 > 0):
        raise ValueError(f"Atemp must be a positive number of m2, not {atemp_m2!r}")
    total = 0.0
    for carrier, kwh in dict(delivered_kwh).items():
        if carrier not in weights:
            raise ValueError(f"Unknown carrier {carrier!r}; use one of {', '.join(weights)}")
        if not (isinstance(kwh, (int, float)) and math.isfinite(kwh) and kwh >= 0):
            raise ValueError(f"Delivered {carrier} must be a finite nonnegative kWh value, not {kwh!r}")
        total += weights[carrier] * kwh
    return total / atemp_m2


@dataclass(frozen=True)
class EnergyClass:
    """A building's class on Boverket's A to G scale, with the limits it was read against.

    ``limits`` maps A to F to the highest Etal of that class in kWh/m² per
    year; G is anything above F.
    """

    letter: str
    etal_kwh_m2: float
    category: str
    fgeo: float
    limits: Mapping[str, float]
    source_uri: str
    source_locator: str


def energy_class(etal_kwh_m2, category, *, municipality_code, atemp_m2=None):
    """Read the energy class for an energy performance number (BFS 2026:10, bilaga 1).

    ``category`` is ``small_house``, ``multi_family``, ``office``,
    ``education``, ``hospital``, ``hotel_and_restaurant``, ``sports``,
    ``retail_and_culture`` or ``other``. Small houses take ``atemp_m2`` to pick
    their band (under 90, 90 to 130, from 130 m²). Fgeo is the municipality's
    value in BFS 2026:9. Class A0 is not decided by Etal and is never returned.
    Unsupported selectors raise ValueError.

    Examples
    --------
    >>> energy_class(100.0, "multi_family", municipality_code="1480").letter
    'D'
    >>> energy_class(85.0, "small_house", municipality_code="0180", atemp_m2=150).letter
    'B'
    """
    data = load_standard_record("energy_class_bfs_2026_10")
    tables = data["class_limits"]["by_category"]
    if category == "small_house":
        if not (isinstance(atemp_m2, (int, float)) and math.isfinite(atemp_m2) and atemp_m2 > 0):
            raise ValueError("A small house's class needs its Atemp in m2")
        low, high = data["class_limits"]["small_house_atemp_bands_m2"]
        key = "small_house_under_90" if atemp_m2 < low else "small_house_90_to_130" if atemp_m2 < high else "small_house_from_130"
    elif category in tables and not category.startswith("small_house"):
        key = category
    else:
        raise ValueError(f"Unsupported energy class category: {category!r}")
    if not (isinstance(etal_kwh_m2, (int, float)) and math.isfinite(etal_kwh_m2) and etal_kwh_m2 >= 0):
        raise ValueError(f"Etal must be a finite nonnegative kWh/m2 value, not {etal_kwh_m2!r}")
    fgeo_table = load_standard_record("fgeo_bfs_2026_9")["fgeo_by_municipality"]
    if municipality_code not in fgeo_table:
        raise ValueError(f"No Fgeo in BFS 2026:9 for municipality code {municipality_code!r}")
    fgeo = fgeo_table[municipality_code]
    limits = {letter: round(a + b * fgeo, 6) for letter, (a, b) in zip(data["classes"], tables[key]["a_b"])}
    letter = next((name for name, limit in limits.items() if etal_kwh_m2 <= limit), "G")
    return EnergyClass(
        letter=letter,
        etal_kwh_m2=float(etal_kwh_m2),
        category=key,
        fgeo=fgeo,
        limits=MappingProxyType(limits),
        source_uri=data["source_uri"],
        source_locator=data["class_limits"]["source_locator"],
    )
