"""Fluent entry point.

    Chart.pie({"Chrome": 63, "Firefox": 19}).title("Share").to_email_img()
    Chart.bar([12, 19, 7]).categories(["Jan", "Feb", "Mar"]).to_png()
    Chart.combo().add_bar("Revenue", [120, 190]).add_line("Conv %", [3.2, 4.1], axis=Axis.RIGHT)
    Chart.scatter([(1, 5), (2, 9)]).to_svg()
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from .output import Format, RenderedChart
from .rendering.registry import RendererRegistry
from .spec import (
    Axis,
    ChartSpec,
    ChartType,
    LegendPosition,
    Number,
    Series,
    SeriesType,
    Theme,
)

_Values = Mapping[str, Number] | Sequence[Number]
_Data = Series | _Values | Sequence[Series]


class Chart:
    def __init__(
        self,
        chart_type: ChartType,
        series: list[Series],
        registry: RendererRegistry | None = None,
    ) -> None:
        self._type = chart_type
        self._series = series
        self._title = ""
        self._categories: tuple[str, ...] = ()
        self._theme = Theme()
        self._registry = registry or RendererRegistry()

    # --- factories ----------------------------------------------------------

    @classmethod
    def pie(cls, data: _Data) -> "Chart":
        return cls(ChartType.PIE, _normalize(data, "Data"))

    @classmethod
    def donut(cls, data: _Data) -> "Chart":
        return cls(ChartType.DONUT, _normalize(data, "Data"))

    @classmethod
    def bar(cls, data: _Data) -> "Chart":
        return cls(ChartType.BAR, _normalize(data, "Series"))

    @classmethod
    def stacked_bar(cls, data: _Data) -> "Chart":
        return cls(ChartType.STACKED_BAR, _normalize(data, "Series"))

    @classmethod
    def line(cls, data: _Data) -> "Chart":
        return cls(ChartType.LINE, _normalize(data, "Series"))

    @classmethod
    def area(cls, data: _Data) -> "Chart":
        return cls(ChartType.AREA, _normalize(data, "Series"))

    @classmethod
    def scatter(cls, points: Series | Sequence[tuple[Number, Number]], name: str = "Points") -> "Chart":
        series = points if isinstance(points, Series) else Series.from_points(name, points)
        return cls(ChartType.SCATTER, [series])

    @classmethod
    def combo(cls) -> "Chart":
        return cls(ChartType.COMBO, [])

    # --- fluent configuration ----------------------------------------------

    def title(self, title: str) -> "Chart":
        self._title = title
        return self

    def categories(self, categories: Sequence[str]) -> "Chart":
        self._categories = tuple(categories)
        return self

    def add_series(self, data: _Data, name: str = "Series") -> "Chart":
        self._series.extend(_normalize(data, name))
        return self

    def add_bar(self, name: str, data: _Values | Series, axis: Axis = Axis.LEFT) -> "Chart":
        self._series.append(_combo_series(name, data, SeriesType.BAR, axis))
        return self

    def add_line(self, name: str, data: _Values | Series, axis: Axis = Axis.LEFT) -> "Chart":
        self._series.append(_combo_series(name, data, SeriesType.LINE, axis))
        return self

    def add_area(self, name: str, data: _Values | Series, axis: Axis = Axis.LEFT) -> "Chart":
        self._series.append(_combo_series(name, data, SeriesType.AREA, axis))
        return self

    def add_points(self, name: str, points: Sequence[tuple[Number, Number]]) -> "Chart":
        self._series.append(Series.from_points(name, points))
        return self

    def size(self, width: int, height: int) -> "Chart":
        self._theme = self._theme.with_size(width, height)
        return self

    def legend(self, position: LegendPosition) -> "Chart":
        self._theme = self._theme.with_legend(position)
        return self

    def palette(self, palette: Sequence[str]) -> "Chart":
        self._theme = self._theme.with_palette(palette)
        return self

    def background(self, color: str | None) -> "Chart":
        self._theme = self._theme.with_background(color)
        return self

    def theme(self, theme: Theme) -> "Chart":
        self._theme = theme
        return self

    # --- output -------------------------------------------------------------

    def to_spec(self) -> ChartSpec:
        return ChartSpec(
            type=self._type,
            series=tuple(self._series),
            title=self._title,
            categories=self._categories,
            theme=self._theme,
        )

    def render(self, fmt: Format) -> RenderedChart:
        return self._registry.renderer_for(fmt).render(self.to_spec(), fmt)

    def to_svg(self) -> str:
        return self.render(Format.SVG).to_text()

    def to_png(self) -> bytes:
        return self.render(Format.PNG).to_bytes()

    def to_jpeg(self) -> bytes:
        return self.render(Format.JPEG).to_bytes()

    def to_data_uri(self, fmt: Format = Format.PNG) -> str:
        return self.render(fmt).to_data_uri()

    def to_html_img(self, fmt: Format = Format.PNG, **attributes: str | int) -> str:
        return self.render(fmt).to_html_img(**attributes)

    def to_email_img(self, **attributes: str | int) -> str:
        """A self-contained PNG ``<img>`` for HTML email (renders in all clients)."""
        return self.render(Format.PNG).to_html_img(**attributes)

    def save(self, path: str | Path) -> None:
        """Save to a file; the format is inferred from the path extension."""
        fmt = Format.from_extension(Path(path).suffix)
        self.render(fmt).save(path)


def _normalize(data: _Data, name: str) -> list[Series]:
    if isinstance(data, Series):
        return [data]
    if isinstance(data, Mapping):
        return [Series.from_values(name, data)]
    items = list(data)
    if not items:
        from .exceptions import InvalidChartDataError

        raise InvalidChartDataError("A chart must contain at least one data series.")
    if isinstance(items[0], Series):
        if not all(isinstance(s, Series) for s in items):
            raise TypeError("Cannot mix Series objects with plain values.")
        return [s for s in items if isinstance(s, Series)]
    return [Series.from_values(name, items)]  # type: ignore[arg-type]


def _combo_series(name: str, data: _Values | Series, stype: SeriesType, axis: Axis) -> Series:
    series = data if isinstance(data, Series) else Series.from_values(name, data)
    return series.with_type(stype).with_axis(axis)
