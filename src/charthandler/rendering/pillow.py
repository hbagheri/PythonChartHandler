"""Raster backend built on Pillow (optional dependency). Emits PNG/JPEG/GIF/WebP, which
is what makes charts render in HTML email clients that don't support inline SVG."""

from __future__ import annotations

import io

from PIL import Image, ImageDraw, ImageFont

from ..output import Format, RenderedChart
from ..spec import Axis, ChartSpec, ChartType, Series, SeriesType
from . import plot_data
from .base import Renderer
from .scale import LinearScale

_FONT = ImageFont.load_default()
_SAVE_FORMAT = {Format.PNG: "PNG", Format.JPEG: "JPEG", Format.GIF: "GIF", Format.WEBP: "WEBP"}

Color = tuple[int, int, int] | tuple[int, int, int, int]


def _rgb(hex_color: str) -> tuple[int, int, int]:
    value = hex_color.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    if len(value) < 6:
        return (0, 0, 0)
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def _lighten(hex_color: str, amount: float = 0.8) -> tuple[int, int, int]:
    r, g, b = _rgb(hex_color)
    return (
        int(r + (255 - r) * amount),
        int(g + (255 - g) * amount),
        int(b + (255 - b) * amount),
    )


def _num(value: float) -> str:
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return text or "0"


class _Plot:
    __slots__ = ("x", "y", "w", "h")

    def __init__(self, x: float, y: float, w: float, h: float) -> None:
        self.x, self.y, self.w, self.h = x, y, w, h


class PillowRenderer(Renderer):
    def supported_formats(self) -> frozenset[Format]:
        return frozenset({Format.PNG, Format.JPEG, Format.GIF, Format.WEBP})

    def supported_types(self) -> frozenset[ChartType]:
        return frozenset(ChartType)

    def _render(self, spec: ChartSpec, fmt: Format) -> RenderedChart:
        theme = spec.theme
        if theme.background is None and fmt is not Format.JPEG:
            background: Color = (0, 0, 0, 0)
        else:
            background = _rgb(theme.background or "#ffffff")
        image = Image.new("RGBA", (theme.width, theme.height), background)
        draw = ImageDraw.Draw(image)

        if spec.type is ChartType.PIE:
            self._draw_pie(draw, spec, donut=False)
        elif spec.type is ChartType.DONUT:
            self._draw_pie(draw, spec, donut=True)
        elif spec.type is ChartType.BAR:
            self._draw_bars(draw, spec)
        elif spec.type is ChartType.STACKED_BAR:
            self._draw_stacked(draw, spec)
        elif spec.type is ChartType.LINE:
            self._draw_lines(draw, spec, area=False)
        elif spec.type is ChartType.AREA:
            self._draw_lines(draw, spec, area=True)
        elif spec.type is ChartType.SCATTER:
            self._draw_scatter(draw, spec)
        elif spec.type is ChartType.COMBO:
            self._draw_combo(draw, spec)

        if spec.title:
            self._text(draw, theme.width / 2, 6, spec.title, (51, 51, 51), halign="center")

        out = image.convert("RGB") if fmt is Format.JPEG else image
        buffer = io.BytesIO()
        out.save(buffer, format=_SAVE_FORMAT[fmt])
        return RenderedChart(buffer.getvalue(), fmt)

    # --- text helper --------------------------------------------------------

    def _text(
        self,
        draw: ImageDraw.ImageDraw,
        x: float,
        y: float,
        text: str,
        fill: Color,
        halign: str = "left",
        valign: str = "top",
    ) -> None:
        left, top, right, bottom = draw.textbbox((0, 0), text, font=_FONT)
        w, h = right - left, bottom - top
        if halign == "center":
            x -= w / 2
        elif halign == "right":
            x -= w
        if valign == "middle":
            y -= h / 2
        elif valign == "bottom":
            y -= h
        draw.text((x, y), text, fill=fill, font=_FONT)

    # --- pie / donut --------------------------------------------------------

    def _draw_pie(self, draw: ImageDraw.ImageDraw, spec: ChartSpec, *, donut: bool) -> None:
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
        box = [cx - radius, cy - radius, cx + radius, cy + radius]

        legend_items: list[tuple[str, str]] = []
        cursor = -90.0
        for i, p in enumerate(points):
            color = p.color or theme.color_at(i)
            sweep = abs(p.value) / total * 360.0
            draw.pieslice(box, cursor, cursor + sweep, fill=_rgb(color), outline=(255, 255, 255))
            cursor += sweep
            legend_items.append((p.label or f"Item {i + 1}", color))

        if donut:
            inner = radius * 0.55
            hole = _rgb(theme.background) if theme.background else (255, 255, 255)
            draw.ellipse([cx - inner, cy - inner, cx + inner, cy + inner], fill=hole)
        if legend_visible:
            self._draw_legend(draw, legend_items, theme.width - legend_w + 12.0, top + 12.0)

    def _draw_legend(
        self, draw: ImageDraw.ImageDraw, items: list[tuple[str, str]], x: float, y: float
    ) -> None:
        for i, (label, color) in enumerate(items):
            iy = y + i * 20.0
            draw.rectangle([x, iy, x + 12, iy + 12], fill=_rgb(color))
            self._text(draw, x + 18.0, iy, label, (51, 51, 51))

    # --- axis charts --------------------------------------------------------

    def _draw_bars(self, draw: ImageDraw.ImageDraw, spec: ChartSpec) -> None:
        categories = plot_data.categories(spec)
        if not categories:
            return
        n = len(categories)
        scale = LinearScale(plot_data.max_value(spec))
        plot = self._begin_plot(spec)
        self._draw_axes(draw, plot, scale)

        series_count = max(1, len(spec.series))
        group_w = plot.w / n
        band_w = group_w * 0.8
        bar_w = band_w / series_count
        baseline = plot.y + plot.h

        for si, series in enumerate(spec.series):
            color = _rgb(series.color or spec.theme.color_at(si))
            for ci, point in enumerate(series.points):
                if ci >= n:
                    break
                height = scale.length_of(max(0.0, point.value), plot.h)
                bx = plot.x + ci * group_w + (group_w - band_w) / 2 + si * bar_w
                top = baseline - height
                if baseline > top:
                    draw.rectangle([bx, top, bx + max(1.0, bar_w - 1.0), baseline], fill=color)

        self._draw_category_labels(draw, categories, plot, group_w)
        self._maybe_series_legend(draw, spec, plot)

    def _draw_stacked(self, draw: ImageDraw.ImageDraw, spec: ChartSpec) -> None:
        categories = plot_data.categories(spec)
        if not categories:
            return
        n = len(categories)
        scale = LinearScale(self._stacked_max(spec, n))
        plot = self._begin_plot(spec)
        self._draw_axes(draw, plot, scale)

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
                if y_bottom > y_top:
                    draw.rectangle(
                        [bx, y_top, bx + bar_w, y_bottom],
                        fill=_rgb(series.color or spec.theme.color_at(si)),
                    )
                cumulative += value

        self._draw_category_labels(draw, categories, plot, group_w)
        self._maybe_series_legend(draw, spec, plot)

    def _draw_lines(self, draw: ImageDraw.ImageDraw, spec: ChartSpec, *, area: bool) -> None:
        categories = plot_data.categories(spec)
        if not categories:
            return
        n = len(categories)
        scale = LinearScale(plot_data.max_value(spec))
        plot = self._begin_plot(spec)
        self._draw_axes(draw, plot, scale)
        group_w = plot.w / n
        baseline = plot.y + plot.h

        for si, series in enumerate(spec.series):
            hex_color = series.color or spec.theme.color_at(si)
            pts = self._line_points(series, n, plot, scale, group_w, baseline)
            if pts:
                self._emit_line(draw, pts, hex_color, baseline, area=area)

        self._draw_category_labels(draw, categories, plot, group_w)
        self._maybe_series_legend(draw, spec, plot)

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
        draw: ImageDraw.ImageDraw,
        pts: list[tuple[float, float]],
        hex_color: str,
        baseline: float,
        *,
        area: bool,
    ) -> None:
        if area and len(pts) >= 2:
            polygon = [(pts[0][0], baseline), *pts, (pts[-1][0], baseline)]
            draw.polygon(polygon, fill=_lighten(hex_color))
        color = _rgb(hex_color)
        if len(pts) >= 2:
            draw.line(pts, fill=color, width=2)
        for x, y in pts:
            draw.ellipse([x - 3, y - 3, x + 3, y + 3], fill=color)

    def _draw_scatter(self, draw: ImageDraw.ImageDraw, spec: ChartSpec) -> None:
        x_scale = LinearScale(self._scatter_max_x(spec))
        y_scale = LinearScale(plot_data.max_value(spec))
        plot = self._begin_plot(spec)
        self._draw_scatter_axes(draw, plot, x_scale, y_scale)
        baseline = plot.y + plot.h

        for si, series in enumerate(spec.series):
            color = _rgb(series.color or spec.theme.color_at(si))
            for idx, point in enumerate(series.points):
                x = point.x if point.x is not None else float(idx)
                px = plot.x + x_scale.length_of(x, plot.w)
                py = baseline - y_scale.length_of(max(0.0, point.value), plot.h)
                draw.ellipse([px - 3.5, py - 3.5, px + 3.5, py + 3.5], fill=color)

        self._maybe_series_legend(draw, spec, plot)

    def _draw_combo(self, draw: ImageDraw.ImageDraw, spec: ChartSpec) -> None:
        categories = plot_data.categories(spec)
        if not categories:
            return
        n = len(categories)
        left_scale, right_scale = self._combo_scales(spec)
        plot = self._begin_plot(spec, secondary_axis=right_scale is not None)
        self._draw_combo_axes(draw, plot, left_scale, right_scale)

        baseline = plot.y + plot.h
        group_w = plot.w / n
        bar_count = sum(1 for s in spec.series if (s.type or SeriesType.LINE) is SeriesType.BAR)
        band_w = group_w * 0.8
        bar_w = band_w / max(1, bar_count)

        bar_slot = 0
        for si, series in enumerate(spec.series):
            stype = series.type or SeriesType.LINE
            scale = (
                right_scale
                if (series.axis is Axis.RIGHT and right_scale is not None)
                else left_scale
            )
            hex_color = series.color or spec.theme.color_at(si)

            if stype is SeriesType.BAR:
                color = _rgb(hex_color)
                for ci, point in enumerate(series.points):
                    if ci >= n:
                        break
                    height = scale.length_of(max(0.0, point.value), plot.h)
                    bx = plot.x + ci * group_w + (group_w - band_w) / 2 + bar_slot * bar_w
                    top = baseline - height
                    if baseline > top:
                        draw.rectangle([bx, top, bx + max(1.0, bar_w - 1.0), baseline], fill=color)
                bar_slot += 1
                continue

            pts = self._line_points(series, n, plot, scale, group_w, baseline)
            if pts:
                self._emit_line(draw, pts, hex_color, baseline, area=stype is SeriesType.AREA)

        self._draw_category_labels(draw, categories, plot, group_w)
        self._maybe_series_legend(draw, spec, plot)

    # --- axes & helpers -----------------------------------------------------

    def _begin_plot(self, spec: ChartSpec, *, secondary_axis: bool = False) -> _Plot:
        theme = spec.theme
        top = 30.0 if spec.title else 12.0
        if spec.is_multi_series and theme.legend.is_visible:
            top += 18.0
        margin_left, margin_right, margin_bottom = 48.0, (52.0 if secondary_axis else 16.0), 42.0
        return _Plot(
            margin_left,
            top,
            max(1.0, theme.width - margin_left - margin_right),
            max(1.0, theme.height - top - margin_bottom),
        )

    def _draw_axes(self, draw: ImageDraw.ImageDraw, plot: _Plot, scale: LinearScale) -> None:
        baseline = plot.y + plot.h
        for tick in scale.ticks(4):
            ty = baseline - scale.length_of(tick, plot.h)
            draw.line([(plot.x, ty), (plot.x + plot.w, ty)], fill=(229, 229, 229))
            self._text(draw, plot.x - 6.0, ty, _num(tick), (102, 102, 102), "right", "middle")
        draw.line([(plot.x, plot.y), (plot.x, baseline)], fill=(153, 153, 153))
        draw.line([(plot.x, baseline), (plot.x + plot.w, baseline)], fill=(153, 153, 153))

    def _draw_category_labels(
        self, draw: ImageDraw.ImageDraw, categories: list[str], plot: _Plot, group_w: float
    ) -> None:
        y = plot.y + plot.h + 6.0
        for i, label in enumerate(categories):
            self._text(draw, plot.x + i * group_w + group_w / 2, y, label, (102, 102, 102), "center")

    def _maybe_series_legend(self, draw: ImageDraw.ImageDraw, spec: ChartSpec, plot: _Plot) -> None:
        if not spec.is_multi_series or not spec.theme.legend.is_visible:
            return
        cursor = plot.x
        y = plot.y - 16.0
        for si, series in enumerate(spec.series):
            draw.rectangle(
                [cursor, y, cursor + 12, y + 12], fill=_rgb(series.color or spec.theme.color_at(si))
            )
            self._text(draw, cursor + 16.0, y, series.name, (51, 51, 51))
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
        self, draw: ImageDraw.ImageDraw, plot: _Plot, left: LinearScale, right: LinearScale | None
    ) -> None:
        baseline = plot.y + plot.h
        for i in range(5):
            fraction = i / 4
            y = baseline - fraction * plot.h
            draw.line([(plot.x, y), (plot.x + plot.w, y)], fill=(229, 229, 229))
            self._text(draw, plot.x - 6.0, y, _num(left.max * fraction), (102, 102, 102), "right", "middle")
            if right is not None:
                self._text(
                    draw, plot.x + plot.w + 6.0, y, _num(right.max * fraction),
                    (102, 102, 102), "left", "middle",
                )
        draw.line([(plot.x, plot.y), (plot.x, baseline)], fill=(153, 153, 153))
        draw.line([(plot.x, baseline), (plot.x + plot.w, baseline)], fill=(153, 153, 153))
        if right is not None:
            draw.line([(plot.x + plot.w, plot.y), (plot.x + plot.w, baseline)], fill=(153, 153, 153))

    def _draw_scatter_axes(
        self, draw: ImageDraw.ImageDraw, plot: _Plot, x_scale: LinearScale, y_scale: LinearScale
    ) -> None:
        baseline = plot.y + plot.h
        for i in range(5):
            fraction = i / 4
            y = baseline - fraction * plot.h
            draw.line([(plot.x, y), (plot.x + plot.w, y)], fill=(229, 229, 229))
            self._text(draw, plot.x - 6.0, y, _num(y_scale.max * fraction), (102, 102, 102), "right", "middle")
            x = plot.x + fraction * plot.w
            self._text(draw, x, baseline + 6.0, _num(x_scale.max * fraction), (102, 102, 102), "center")
        draw.line([(plot.x, plot.y), (plot.x, baseline)], fill=(153, 153, 153))
        draw.line([(plot.x, baseline), (plot.x + plot.w, baseline)], fill=(153, 153, 153))

    def _stacked_max(self, spec: ChartSpec, count: int) -> float:
        result = 0.0
        for ci in range(count):
            total = sum(max(0.0, s.points[ci].value) for s in spec.series if ci < s.count)
            result = max(result, total)
        return result

    def _scatter_max_x(self, spec: ChartSpec) -> float:
        result = 0.0
        for series in spec.series:
            for idx, point in enumerate(series.points):
                result = max(result, point.x if point.x is not None else float(idx))
        return result
