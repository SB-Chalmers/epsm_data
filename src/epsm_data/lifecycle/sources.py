"""Provenance records shared by the lifecycle datasets."""

from __future__ import annotations

from dataclasses import dataclass

STATUSES = ("sourced", "assumed", "missing")


def _text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be non-empty text")
    return value


@dataclass(frozen=True)
class Source:
    """One published source that dataset values come from.

    Parameters
    ----------
    source_id : str
        Key that dataset entries use to name this source.
    title, publisher, version : str
        What the source is and which edition was used.
    year : int
        Publication year of that edition.
    url : str
        Where the source can be found.
    licence : str
        Reuse terms as stated by the publisher, or what is still unknown.
    note : str, optional
        Which part of the source is used and how it was converted.
    """

    source_id: str
    title: str
    publisher: str
    version: str
    year: int
    url: str
    licence: str
    note: str = ""

    def __post_init__(self):
        for name in ("source_id", "title", "publisher", "version", "url", "licence"):
            _text(getattr(self, name), name)
        if isinstance(self.year, bool) or not isinstance(self.year, int):
            raise ValueError("year must be an integer")

    def to_dict(self):
        """Return a JSON-compatible mapping without the ID."""
        return {"title": self.title, "publisher": self.publisher, "version": self.version,
                "year": self.year, "url": self.url, "licence": self.licence, "note": self.note}


def load_sources(data):
    """Build ``Source`` records from a dataset's ``sources`` mapping."""
    if not isinstance(data, dict) or not data:
        raise ValueError("A lifecycle dataset needs a non-empty sources mapping")
    return {key: Source(source_id=key, **value) for key, value in data.items()}


def check_status(status, value_present, label):
    """Raise if ``status`` is unknown or disagrees with whether a value is given."""
    if status not in STATUSES:
        raise ValueError(f"{label}: status must be one of {STATUSES}")
    if (status == "missing") == value_present:
        raise ValueError(f"{label}: status 'missing' means no value, and only then")
