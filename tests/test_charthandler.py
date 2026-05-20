from __future__ import annotations

import pytest

from charthandler import (
    Axis,
    Chart,
    ChartType,
    Format,
    LegendPosition,
    RenderedChart,
    Series,
)
from charthandler.exceptions import InvalidChartDataError, UnsupportedFormatError
from charthandler.rendering import RendererRegistry, SvgRenderer

try:
    import PIL  # noqa: F401

    HAS_PIL = True
except ImportError:
    HAS_PIL = False

needs_pil = pytest.mark.skipif(not HAS_PIL, reason="Pillow not installed")


# --- Format / RenderedChart -------------------------------------------------


def test_format_helpers() -> None:
    assert Format.PNG.mime_type == "image/png"
    assert Format.JPEG.extension == "jpg"
    assert Format.SVG.is_vector and Format.PNG.is_raster
    assert Format.from_extension(".JPG") is Format.JPEG
    assert Format.from_extension("image/svg+xml") is Format.SVG
    with pytest.raises(UnsupportedFormatError):
        Format.from_extension("bmp")


def test_rendered_chart_outputs() -> None:
    chart = RenderedChart(b"PNGDATA", Format.PNG)
    assert chart.to_bytes() == b"PNGDATA"
    assert chart.to_data_uri().startswith("data:image/png;base64,")
    html = chart.to_html_img(alt='a "b"', width=600)
    assert html.startswith('<img src="data:image/png;base64,')
    assert "alt=\"a &quot;b&quot;\"" in html
    assert 'width="600"' in html


# --- spec -------------------------------------------------------------------


def test_series_from_values_and_points() -> None:
    s = Series.from_values("Sales", {"Q1": 10, "Q2": 25})
    assert s.values() == [10.0, 25.0]
    assert s.points[0].label == "Q1"

    scatter = Series.from_points("A", [(1, 5), (2, 9)])
    assert scatter.points[0].x == 1.0 and scatter.points[0].value == 5.0


def test_empty_and_mismatched_data_rejected() -> None:
    with pytest.raises(InvalidChartDataError):
        Chart.pie([]).to_spec()
    with pytest.raises(InvalidChartDataError):
        Chart.bar([1, 2]).categories(["a", "b", "c"]).to_spec()


# --- SVG rendering ----------------------------------------------------------


def test_svg_pie_has_one_path_per_slice() -> None:
    svg = Chart.pie({"Chrome": 60, "Firefox": 25, "Safari": 15}).title("Share").to_svg()
    assert svg.startswith("<svg")
    assert svg.count("<path") == 3
    assert ">Share</text>" in svg


def test_svg_bar_and_line_and_scatter() -> None:
    bar = Chart.bar([10, 20, 30]).categories(["a", "b", "c"]).to_svg()
    assert bar.count("<rect") >= 4  # 3 bars + background

    line = Chart.line([Series.from_values("x", [1, 2, 3])]).to_svg()
    assert line.count("<polyline") == 1

    scatter = Chart.scatter([(1, 5), (2, 9), (4, 3), (6, 7)]).to_svg()
    assert scatter.count("<circle") == 4


def test_svg_stacked_and_combo() -> None:
    stacked = Chart.stacked_bar(
        [Series.from_values("A", [10, 20, 30]), Series.from_values("B", [5, 15, 25])]
    ).categories(["Q1", "Q2", "Q3"]).to_svg()
    assert stacked.count("<rect") >= 6  # 2 series x 3 categories

    combo = (
        Chart.combo()
        .add_bar("Revenue", [10, 20, 30, 40])
        .add_line("Conv %", [1, 2, 3, 4], axis=Axis.RIGHT)
        .categories(["Q1", "Q2", "Q3", "Q4"])
        .to_svg()
    )
    assert combo.count("<polyline") == 1
    assert combo.count('text-anchor="start"') >= 5  # secondary (right) axis labels


def test_svg_label_is_escaped() -> None:
    svg = Chart.pie({"<script>": 1, "ok": 1}).to_svg()
    assert "<script>" not in svg
    assert "&lt;script&gt;" in svg


def test_svg_renderer_supports_every_type() -> None:
    renderer = SvgRenderer()
    for chart_type in ChartType:
        assert renderer.can_render(chart_type)
    assert not renderer.supports(Format.PNG)


def test_facade_to_spec_reflects_config() -> None:
    spec = (
        Chart.bar([1, 2, 3])
        .title("T")
        .categories(["a", "b", "c"])
        .size(800, 300)
        .legend(LegendPosition.NONE)
        .palette(["#111111"])
        .to_spec()
    )
    assert spec.type is ChartType.BAR
    assert spec.theme.width == 800 and spec.theme.height == 300
    assert spec.theme.legend is LegendPosition.NONE
    assert spec.theme.color_at(0) == "#111111"


# --- Pillow raster ----------------------------------------------------------


@needs_pil
@pytest.mark.parametrize("fmt", [Format.PNG, Format.JPEG, Format.GIF, Format.WEBP])
def test_pillow_raster_formats(fmt: Format) -> None:
    chart = Chart.pie({"Chrome": 60, "Firefox": 25, "Safari": 15}).title("Share")
    data = chart.render(fmt).to_bytes()
    assert len(data) > 0
    signatures = {
        Format.PNG: b"\x89PNG",
        Format.JPEG: b"\xff\xd8\xff",
        Format.GIF: b"GIF8",
    }
    if fmt in signatures:
        assert data.startswith(signatures[fmt])


@needs_pil
def test_pillow_png_dimensions() -> None:
    import io

    from PIL import Image

    png = Chart.combo().add_bar("R", [10, 20, 30]).add_line(
        "M", [1, 2, 3], axis=Axis.RIGHT
    ).categories(["a", "b", "c"]).to_png()
    with Image.open(io.BytesIO(png)) as img:
        assert img.size == (600, 400)


@needs_pil
def test_email_img_is_png_data_uri() -> None:
    html = Chart.bar([3, 6, 9]).categories(["a", "b", "c"]).to_email_img(alt="chart")
    assert html.startswith('<img src="data:image/png;base64,')


# --- registry ---------------------------------------------------------------


def test_registry_routes_svg_to_svg_renderer() -> None:
    assert isinstance(RendererRegistry().renderer_for(Format.SVG), SvgRenderer)
