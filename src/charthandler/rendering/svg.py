"""Pure-Python SVG backend. No external dependencies; SVG embeds directly as a base64
data-URI for offline HTML email. Supports every chart type."""

from __future__ import annotations

import math
from dataclasses import dataclass
from xml.sax.saxutils import escape as _xml_escape

from ..output import Format, RenderedChart
from ..spec import Axis, ChartSpec, ChartType, Series, SeriesType
from . import plot_data
from .base import Renderer
from .scale import LinearScale


def _num(value: float) -> str:
    if not math.isfinite(value):
        value = 0.0
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return text or "0"


def _esc(value: str) -> str:
    return _xml_escape(value, {'"': "&quot;", "'": "&apos;"})


@dataclass
class _Plot:
    x: float
    y: float
    w: float
    h: float


class _Canvas:
    def __init__(self, width: int, height: int, background: str | None, font_family: str) -> None:
        self.width = width
        self.height = height
        self.background = background
        self.font_family = font_family
        self._elements: list[str] = []

    def add(self, fragment: str) -> None:
        self._elements.append(fragment)

    def rect(self, x: float, y: float, w: float, h: float, fill: str, extra: str = "") -> None:
        self.add(
            f'<rect x="{_num(x)}" y="{_num(y)}" width="{_num(w)}" height="{_num(h)}" '
            f'fill="{_esc(fill)}"{(" " + extra) if extra else ""} />'
        )

    def circle(self, cx: float, cy: float, r: float, fill: str, extra: str = "") -> None:
        self.add(
            f'<circle cx="{_num(cx)}" cy="{_num(cy)}" r="{_num(r)}" '
            f'fill="{_esc(fill)}"{(" " + extra) if extra else ""} />'
        )

    def line(self, x1: float, y1: float, x2: float, y2: float, stroke: str, width: float = 1.0) -> None:
        self.add(
            f'<line x1="{_num(x1)}" y1="{_num(y1)}" x2="{_num(x2)}" y2="{_num(y2)}" '
            f'stroke="{_esc(stroke)}" stroke-width="{_num(width)}" />'
        )

    def text(self, x: float, y: float, content: str, attrs: dict[str, str]) -> None:
        rendered = "".join(f' {k}="{_esc(v)}"' for k, v in attrs.items())
        self.add(f'<text x="{_num(x)}" y="{_num(y)}"{rendered}>{_esc(content)}</text>')

    def render(self, title: str = "") -> str:
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" '
            f'height="{self.height}" viewBox="0 0 {self.width} {self.height}" '
            f'font-family="{_esc(self.font_family)}">'
        )
        if title:
            svg += f"<title>{_esc(title)}</title>"
        if self.background is not None:
            svg += (
                f'<rect x="0" y="0" width="{self.width}" height="{self.height}" '
                f'fill="{_esc(self.background)}" />'
            )
        return svg + "".join(self._elements) + "</svg>"


class SvgRenderer(Renderer):
    def supported_formats(self) -> frozenset[Format]:
        return frozenset({Format.SVG})

    def supported_types(self) -> frozenset[ChartType]:
        return frozenset(ChartType)

    def _render(self, spec: ChartSpec, fmt: Format) -> RenderedChart:
        theme = spec.theme
        canvas = _Canvas(theme.width, theme.height, theme.background, theme.font_family)

        if spec.type is ChartType.PIE:
            self._draw_pie(canvas, spec, donut=False)
        elif spec.type is ChartType.DONUT:
            self._draw_pie(canvas, spec, donut=True)
        elif spec.type is ChartType.BAR:
            self._draw_bars(canvas, spec)
        elif spec.type is ChartType.STACKED_BAR:
            self._draw_stacked(canvas, spec)
        elif spec.type is ChartType.LINE:
            self._draw_lines(canvas, spec, area=False)
        elif spec.type is ChartType.AREA:
            self._draw_lines(canvas, spec, area=True)
        elif spec.type is ChartType.SCATTER:
            self._draw_scatter(canvas, spec)
        elif spec.type is ChartType.COMBO:
            self._draw_combo(canvas, spec)

        if spec.title:
            canvas.text(
                theme.width / 2, 20, spec.title,
                {"text-anchor": "middle", "font-size": "16", "font-weight": "bold", "fill": "#333"},
            )
        return RenderedChart(canvas.render(spec.title).encode("utf-8"), Format.SVG)

    # --- Non-axis: pie & donut ----------------------------------------------

    def _draw_pie(self, canvas: _Canvas, spec: ChartSpec, *, donut: bool) -> None:
        theme = spec.theme
        points = spec.series[0].points
        total = sum(abs(p.value) for p in points)
        if total <= 0.0:
            return

        top = 28.0 if spec.title else 8.0
        legend_visible = theme.legend.is_visible
        legend_w = 150.0 if legend_visible else 0.0
        area_w = theme.width - legend_w
        area_h = theme.height - top
        radius = max(10.0, min(area_w, area_h) / 2 - 16.0)
        cx, cy = area_w / 2, top + area_h / 2

        legend_items: list[tuple[str, str]] = []
        cursor = -90.0
        for i, p in enumerate(points):
            color = p.color or theme.color_at(i)
            sweep = abs(p.value) / total * 360.0
            if sweep >= 359.999:
                canvas.circle(cx, cy, radius, color, 'stroke="#ffffff" stroke-width="1"')
            else:
                canvas.add(self._slice_path(cx, cy, radius, cursor, cursor + sweep, color))
            cursor += sweep
            legend_items.append((p.label or f"Item {i + 1}", color))

        if donut:
            canvas.circle(cx, cy, radius * 0.55, theme.background or "#ffffff")
        if legend_visible:
            self._draw_legend(canvas, legend_items, theme.width - legend_w + 12.0, top + 12.0)

    @staticmethod
    def _slice_path(cx: float, cy: float, r: float, a0: float, a1: float, fill: str) -> str:
        x1, y1 = cx + r * math.cos(math.radians(a0)), cy + r * math.sin(math.radians(a0))
        x2, y2 = cx + r * math.cos(math.radians(a1)), cy + r * math.sin(math.radians(a1))
        large = 1 if (a1 - a0) > 180.0 else 0
        return (
            f'<path d="M {_num(cx)} {_num(cy)} L {_num(x1)} {_num(y1)} '
            f'A {_num(r)} {_num(r)} 0 {large} 1 {_num(x2)} {_num(y2)} Z" '
            f'fill="{_esc(fill)}" stroke="#ffffff" stroke-width="1" />'
        )

    def _draw_legend(
        self, canvas: _Canvas, items: list[tuple[str, str]], x: float, y: float
    ) -> None:
        for i, (label, color) in enumerate(items):
            iy = y + i * 20.0
            canvas.rect(x, iy, 12.0, 12.0, color)
            canvas.text(x + 18.0, iy + 10.0, label, {"font-size": "12", "fill": "#333"})

    # --- Axis charts --------------------------------------------------------

    def _draw_bars(self, canvas: _Canvas, spec: ChartSpec) -> None:
        categories = plot_data.categories(spec)
        if not categories:
            return
        scale = LinearScale(plot_data.max_value(spec))
        plot = self._begin_plot(spec)
        self._draw_axes(canvas, plot, scale)

        n = len(categories)
        series_count = max(1, len(spec.series))
        group_w = plot.w / n
        band_w = group_w * 0.8
        bar_w = band_w / series_count
        baseline = plot.y + plot.h

        for si, series in enumerate(spec.series):
            color = series.color or spec.theme.color_at(si)
            for ci, point in enumerate(series.points):
                if ci >= n:
                    break
                height = scale.length_of(max(0.0, point.value), plot.h)
                bx = plot.x + ci * group_w + (group_w - band_w) / 2 + si * bar_w
                canvas.rect(bx, baseline - height, max(0.0, bar_w - 1.0), height, color)

        self._draw_category_labels(canvas, categories, plot, group_w)
        self._maybe_series_legend(canvas, spec, plot)

    def _draw_stacked(self, canvas: _Canvas, spec: ChartSpec) -> None:
        categories = plot_data.categories(spec)
        if not categories:
            return
        n = len(categories)
        scale = LinearScale(self._stacked_max(spec, n))
        plot = self._begin_plot(spec)
        self._draw_axes(canvas, plot, scale)

        group_w = plot.w / n
        bar_w = group_w * 0.6
        baseline = plot.y + plot.h

        for ci in range(n):
            cumulative = 0.0
            bx = plot.x + ci * group_w + (group_w - bar_w) / 2
            for si, series in enumerate(spec.series):
                if ci >= series.count:
                    continue
                value = max(0.0, series.points[ci].value)
                y_bottom = baseline - scale.length_of(cumulative, plot.h)
                y_top = baseline - scale.length_of(cumulative + value, plot.h)
                color = series.color or spec.theme.color_at(si)
                canvas.rect(bx, y_top, bar_w, max(0.0, y_bottom - y_top), color)
                cumulative += value

        self._draw_category_labels(canvas, categories, plot, group_w)
        self._maybe_series_legend(canvas, spec, plot)

    def _draw_lines(self, canvas: _Canvas, spec: ChartSpec, *, area: bool) -> None:
        categories = plot_data.categories(spec)
        if not categories:
            return
        n = len(categories)
        scale = LinearScale(plot_data.max_value(spec))
        plot = self._begin_plot(spec)
        self._draw_axes(canvas, plot, scale)

        group_w = plot.w / n
        baseline = plot.y + plot.h

        for si, series in enumerate(spec.series):
            color = series.color or spec.theme.color_at(si)
            pts = self._line_points(series, n, plot, scale, group_w, baseline)
            if not pts:
                continue
            self._emit_line(canvas, pts, color, baseline, area=area)

        self._draw_category_labels(canvas, categories, plot, group_w)
        self._maybe_series_legend(canvas, spec, plot)

    @staticmethod
    def _line_points(
        series: Series, n: int, plot: _Plot, scale: LinearScale, group_w: float, baseline: float
    ) -> list[tuple[float, float]]:
        pts: list[tuple[float, float]] = []
        for ci, point in enumerate(series.points):
            if ci >= n:
                break
            x = plot.x + ci * group_w + group_w / 2
            y = baseline - scale.length_of(max(0.0, point.value), plot.h)
            pts.append((x, y))
        return pts

    def _emit_line(
        self,
        canvas: _Canvas,
        pts: list[tuple[float, float]],
        color: str,
        baseline: float,
        *,
        area: bool,
    ) -> None:
        polyline = " ".join(f"{_num(x)},{_num(y)}" for x, y in pts)
        if area:
            polygon = (
                f"{_num(pts[0][0])},{_num(baseline)} {polyline} "
                f"{_num(pts[-1][0])},{_num(baseline)}"
            )
            canvas.add(
                f'<polygon points="{polygon}" fill="{_esc(color)}" '
                f'fill-opacity="0.2" stroke="none" />'
            )
        canvas.add(
            f'<polyline points="{polyline}" fill="none" stroke="{_esc(color)}" stroke-width="2" />'
        )
        for x, y in pts:
            canvas.circle(x, y, 3.0, color)

    def _draw_scatter(self, canvas: _Canvas, spec: ChartSpec) -> None:
        x_scale = LinearScale(self._scatter_max_x(spec))
        y_scale = LinearScale(plot_data.max_value(spec))
        plot = self._begin_plot(spec)
        self._draw_scatter_axes(canvas, plot, x_scale, y_scale)
        baseline = plot.y + plot.h

        for si, series in enumerate(spec.series):
            color = series.color or spec.theme.color_at(si)
            for idx, point in enumerate(series.points):
                x = point.x if point.x is not None else float(idx)
                px = plot.x + x_scale.length_of(x, plot.w)
                py = baseline - y_scale.length_of(max(0.0, point.value), plot.h)
                canvas.circle(px, py, 4.0, color)

        self._maybe_series_legend(canvas, spec, plot)

    def _draw_combo(self, canvas: _Canvas, spec: ChartSpec) -> None:
        categories = plot_data.categories(spec)
        if not categories:
            return
        n = len(categories)
        left_scale, right_scale = self._combo_scales(spec)
        plot = self._begin_plot(spec, secondary_axis=right_scale is not None)
        self._draw_combo_axes(canvas, plot, left_scale, right_scale)

        baseline = plot.y + plot.h
        group_w = plot.w / n
        bar_count = sum(1 for s in spec.series if (s.type or SeriesType.LINE) is SeriesType.BAR)
        band_w = group_w * 0.8
        bar_w = band_w / max(1, bar_count)

        bar_slot = 0
        for si, series in enumerate(spec.series):
            stype = series.type or SeriesType.LINE
            scale = right_scale if (series.axis is Axis.RIGHT and right_scale is not None) else left_scale
            color = series.color or spec.theme.color_at(si)

            if stype is SeriesType.BAR:
                for ci, point in enumerate(series.points):
                    if ci >= n:
                        break
                    height = scale.length_of(max(0.0, point.value), plot.h)
                    bx = plot.x + ci * group_w + (group_w - band_w) / 2 + bar_slot * bar_w
                    canvas.rect(bx, baseline - height, max(0.0, bar_w - 1.0), height, color)
                bar_slot += 1
                continue

            pts = self._line_points(series, n, plot, scale, group_w, baseline)
            if pts:
                self._emit_line(canvas, pts, color, baseline, area=stype is SeriesType.AREA)

        self._draw_category_labels(canvas, categories, plot, group_w)
        self._maybe_series_legend(canvas, spec, plot)

    # --- Axes & shared helpers ----------------------------------------------

    def _begin_plot(self, spec: ChartSpec, *, secondary_axis: bool = False) -> _Plot:
        theme = spec.theme
        top = 30.0 if spec.title else 12.0
        if spec.is_multi_series and theme.legend.is_visible:
            top += 18.0
        margin_left, margin_right, margin_bottom = 48.0, (52.0 if secondary_axis else 16.0), 42.0
        return _Plot(
            x=margin_left,
            y=top,
            w=max(1.0, theme.width - margin_left - margin_right),
            h=max(1.0, theme.height - top - margin_bottom),
        )

    def _draw_axes(self, canvas: _Canvas, plot: _Plot, scale: LinearScale) -> None:
        baseline = plot.y + plot.h
        for tick in scale.ticks(4):
            ty = baseline - scale.length_of(tick, plot.h)
            canvas.line(plot.x, ty, plot.x + plot.w, ty, "#e5e5e5")
            canvas.text(
                plot.x - 6.0, ty + 4.0, _num(tick),
                {"font-size": "11", "fill": "#666", "text-anchor": "end"},
            )
        canvas.line(plot.x, plot.y, plot.x, baseline, "#999999")
        canvas.line(plot.x, baseline, plot.x + plot.w, baseline, "#999999")

    def _draw_category_labels(
        self, canvas: _Canvas, categories: list[str], plot: _Plot, group_w: float
    ) -> None:
        y = plot.y + plot.h + 16.0
        for i, label in enumerate(categories):
            canvas.text(
                plot.x + i * group_w + group_w / 2, y, label,
                {"font-size": "11", "fill": "#666", "text-anchor": "middle"},
            )

    def _maybe_series_legend(self, canvas: _Canvas, spec: ChartSpec, plot: _Plot) -> None:
        if not spec.is_multi_series or not spec.theme.legend.is_visible:
            return
        cursor = plot.x
        y = plot.y - 16.0
        for si, series in enumerate(spec.series):
            color = series.color or spec.theme.color_at(si)
            canvas.rect(cursor, y, 12.0, 12.0, color)
            canvas.text(cursor + 16.0, y + 10.0, series.name, {"font-size": "12", "fill": "#333"})
            cursor += 28.0 + len(series.name) * 7.0 + 12.0

    def _combo_scales(self, spec: ChartSpec) -> tuple[LinearScale, LinearScale | None]:
        left_max = right_max = 0.0
        has_right = False
        for series in spec.series:
            for point in series.points:
                if series.axis is Axis.RIGHT:
                    right_max = max(right_max, point.value)
                    has_right = True
                else:
                    left_max = max(left_max, point.value)
        return LinearScale(left_max), (LinearScale(right_max) if has_right else None)

    def _draw_combo_axes(
        self, canvas: _Canvas, plot: _Plot, left: LinearScale, right: LinearScale | None
    ) -> None:
        baseline = plot.y + plot.h
        for i in range(5):
            fraction = i / 4
            y = baseline - fraction * plot.h
            canvas.line(plot.x, y, plot.x + plot.w, y, "#e5e5e5")
            canvas.text(
                plot.x - 6.0, y + 4.0, _num(left.max * fraction),
                {"font-size": "11", "fill": "#666", "text-anchor": "end"},
            )
            if right is not None:
                canvas.text(
                    plot.x + plot.w + 6.0, y + 4.0, _num(right.max * fraction),
                    {"font-size": "11", "fill": "#666", "text-anchor": "start"},
                )
        canvas.line(plot.x, plot.y, plot.x, baseline, "#999999")
        canvas.line(plot.x, baseline, plot.x + plot.w, baseline, "#999999")
        if right is not None:
            canvas.line(plot.x + plot.w, plot.y, plot.x + plot.w, baseline, "#999999")

    def _draw_scatter_axes(
        self, canvas: _Canvas, plot: _Plot, x_scale: LinearScale, y_scale: LinearScale
    ) -> None:
        baseline = plot.y + plot.h
        for i in range(5):
            fraction = i / 4
            y = baseline - fraction * plot.h
            canvas.line(plot.x, y, plot.x + plot.w, y, "#e5e5e5")
            canvas.text(
                plot.x - 6.0, y + 4.0, _num(y_scale.max * fraction),
                {"font-size": "11", "fill": "#666", "text-anchor": "end"},
            )
            x = plot.x + fraction * plot.w
            canvas.text(
                x, baseline + 16.0, _num(x_scale.max * fraction),
                {"font-size": "11", "fill": "#666", "text-anchor": "middle"},
            )
        canvas.line(plot.x, plot.y, plot.x, baseline, "#999999")
        canvas.line(plot.x, baseline, plot.x + plot.w, baseline, "#999999")

    def _stacked_max(self, spec: ChartSpec, count: int) -> float:
        result = 0.0
        for ci in range(count):
            total = sum(
                max(0.0, s.points[ci].value) for s in spec.series if ci < s.count
            )
            result = max(result, total)
        return result

    def _scatter_max_x(self, spec: ChartSpec) -> float:
        result = 0.0
        for series in spec.series:
            for idx, point in enumerate(series.points):
                result = max(result, point.x if point.x is not None else float(idx))
        return result
