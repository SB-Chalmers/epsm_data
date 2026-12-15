"""Small immutable authoring helpers; no catalogue loading or I/O."""

from dataclasses import replace


class Editable:
    """Return a validated replacement; never modify a shared catalogue object."""

    def with_changes(self, **changes):
        """Return a copy with the given fields replaced; the original is unchanged."""
        return replace(self, **changes)


def short_repr(kind, hint, /, **fields):
    """Return a one-line printout of at most 160 characters that ends with a next step."""
    parts = []
    for key, value in fields.items():
        if isinstance(value, float):
            value = f"{value:.4g}"
        elif not isinstance(value, int):
            value = str(value)
            value = repr(value if len(value) <= 40 else value[:39] + "…")
        parts.append(f"{key}={value}")
    return f"{kind}({', '.join(parts)}; try {hint})"
