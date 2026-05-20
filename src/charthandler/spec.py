"""Backend-agnostic chart description: enums and (immutable) value objects.

Chart-type builders produce a :class:`ChartSpec`; renderers consume one. Nothing here
knows about SVG, Pillow, or any output format.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import Enum, auto

from .exceptions import InvalidChartDataError

DEFAULT_PALETTE: tuple[str, ...] = (
    "#4e79a7", "#f28e2b", "#e15759", "#76b7b2", "#59a14f",
    "#edc948", "#b07aa1", "#ff9da7", "#9c755f", "#bab0ac",
)

Number = int | float


class ChartType(Enum):
    PIE = "pie"
    DONUT = "donut"
    BAR = "bar"
    STACKED_BAR = "stacked_bar"
    LINE = "line"
    AREA = "area"
    SCATTER = "scatter"
    COMBO = "combo"

    @property
    def is_axis_based(self) -> bool:
        return self not in (ChartType.PIE, ChartType.DONUT)


class Axis(Enum):
    """Which value axis a series is plotted against (combo charts can mix both)."""

    LEFT = auto()
    RIGHT = auto()


class SeriesType(Enum):
    """How an individual series is drawn within a combo chart."""

    BAR = auto()
    LINE = auto()
    AREA = auto()


class LegendPosition(Enum):
    NONE = auto()
    TOP = auto()
    RIGHT = auto()
    BOTTOM = auto()
    LEFT = auto()

    @property
    def is_visible(self) -> bool:
        return self is not LegendPosition.NONE


@dataclass(frozen=True)
class DataPoint:
    """A single value in a series. ``x`` holds the numeric x-coordinate for scatter
    charts; it is ``None`` for category-based chart types."""

    value: float
    label: str | None = None
    color: str | None = None
    x: float | None = None


@dataclass(frozen=True)
class Series:
    """A named set of data points (one line, one bar group, or the slices of a pie)."""

    name: str
    points: tuple[DataPoint, ...]
    color: str | None = None
    type: SeriesType | None = None
    axis: Axis = Axis.LEFT

    def __post_init__(self) -> None:
        if not self.points:
            raise InvalidChartDataError(
                f'Series "{self.name}" must contain at least one data point.'
            )
        object.__setattr__(self, "points", tuple(self.points))

    @classmethod
    def from_values(
        cls,
        name: str,
        values: Mapping[str, Number] | Sequence[Number],
        color: str | None = None,
    ) -> "Series":
        """Build a series from plain values. Mapping keys become point labels."""
        if not values:
            raise InvalidChartDataError(f'Series "{name}" must contain at least one value.')
        if isinstance(values, Mapping):
            points = tuple(DataPoint(value=float(v), label=str(k)) for k, v in values.items())
        else:
            points = tuple(DataPoint(value=float(v)) for v in values)
        return cls(name=name, points=points, color=color)

    @classmethod
    def from_points(
        cls,
        name: str,
        points: Sequence[tuple[Number, Number]],
        color: str | None = None,
    ) -> "Series":
        """Build a series of (x, y) points for a scatter chart."""
        if not points:
            raise InvalidChartDataError(f'Series "{name}" must contain at least one point.')
        data = tuple(DataPoint(value=float(y), x=float(x)) for x, y in points)
        return cls(name=name, points=data, color=color)

    def with_type(self, series_type: SeriesType | None) -> "Series":
        return replace(self, type=series_type)

    def with_axis(self, axis: Axis) -> "Series":
        return replace(self, axis=axis)

    @property
    def count(self) -> int:
        return len(self.points)

    def values(self) -> list[float]:
        return [p.value for p in self.points]


@dataclass(frozen=True)
class Theme:
    """Backend-agnostic presentation options."""

    width: int = 600
    height: int = 400
    palette: tuple[str, ...] = DEFAULT_PALETTE
    background: str | None = "#ffffff"
    font_family: str = "sans-serif"
    legend: LegendPosition = LegendPosition.RIGHT

    def color_at(self, index: int) -> str:
        palette = self.palette or DEFAULT_PALETTE
        return palette[index % len(palette)]

    def with_size(self, width: int, height: int) -> "Theme":
        return replace(self, width=width, height=height)

    def with_legend(self, legend: LegendPosition) -> "Theme":
        return replace(self, legend=legend)

    def with_palette(self, palette: Sequence[str]) -> "Theme":
        return replace(self, palette=tuple(palette))

    def with_background(self, background: str | None) -> "Theme":
        return replace(self, background=background)


@dataclass(frozen=True)
class ChartSpec:
    """A complete, backend-agnostic description of a chart."""

    type: ChartType
    series: tuple[Series, ...]
    title: str = ""
    categories: tuple[str, ...] = ()
    theme: Theme = field(default_factory=Theme)

    def __post_init__(self) -> None:
        if not self.series:
            raise InvalidChartDataError("A chart must contain at least one data series.")
        object.__setattr__(self, "series", tuple(self.series))
        object.__setattr__(self, "categories", tuple(self.categories))

        if self.categories:
            expected = len(self.categories)
            for series in self.series:
                if series.count != expected:
                    raise InvalidChartDataError(
                        f'Series "{series.name}" has {series.count} point(s) but the chart '
                        f"declares {expected} category label(s)."
                    )

    @property
    def is_multi_series(self) -> bool:
        return len(self.series) > 1
