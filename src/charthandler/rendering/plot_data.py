"""Helpers shared by the rendering backends so they read a ChartSpec the same way."""

from __future__ import annotations

from ..spec import ChartSpec


def categories(spec: ChartSpec) -> list[str]:
    """Category (x-axis) labels: explicit spec categories, else the first series' point
    labels, else 1-based indices."""
    if spec.categories:
        return list(spec.categories)
    return [
        point.label if point.label is not None else str(i + 1)
        for i, point in enumerate(spec.series[0].points)
    ]


def max_value(spec: ChartSpec) -> float:
    """Largest value across every series (never below 0; the value axis starts at 0)."""
    result = 0.0
    for series in spec.series:
        for point in series.points:
            result = max(result, point.value)
    return result
