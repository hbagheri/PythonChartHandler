"""ChartHandler — pure-Python charting with pluggable backends and base64/data-URI output.

    from charthandler import Chart, Axis
    Chart.pie({"Chrome": 63, "Firefox": 19}).title("Share").to_email_img()
"""

from __future__ import annotations

from .chart import Chart
from .exceptions import (
    ChartHandlerError,
    InvalidChartDataError,
    MissingDependencyError,
    UnsupportedChartTypeError,
    UnsupportedFormatError,
)
from .output import Format, RenderedChart
from .rendering import RendererRegistry, SvgRenderer
from .spec import (
    Axis,
    ChartSpec,
    ChartType,
    DataPoint,
    LegendPosition,
    Series,
    SeriesType,
    Theme,
)

__version__ = "0.1.0"

__all__ = [
    "Chart",
    "ChartSpec",
    "ChartType",
    "Series",
    "DataPoint",
    "Theme",
    "Axis",
    "SeriesType",
    "LegendPosition",
    "Format",
    "RenderedChart",
    "SvgRenderer",
    "RendererRegistry",
    "ChartHandlerError",
    "InvalidChartDataError",
    "UnsupportedFormatError",
    "UnsupportedChartTypeError",
    "MissingDependencyError",
    "__version__",
]
