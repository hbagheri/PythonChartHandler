"""Exception hierarchy. Every error this library raises derives from
:class:`ChartHandlerError`, so callers can catch them all at once."""

from __future__ import annotations


class ChartHandlerError(Exception):
    """Base class for every ChartHandler error."""


class InvalidChartDataError(ChartHandlerError, ValueError):
    """The chart data is missing or inconsistent (e.g. empty, or series/categories
    lengths do not match)."""


class UnsupportedFormatError(ChartHandlerError, ValueError):
    """A renderer was asked for an output format it does not support."""


class UnsupportedChartTypeError(ChartHandlerError, ValueError):
    """A renderer was asked to draw a chart type it does not support."""


class MissingDependencyError(ChartHandlerError, RuntimeError):
    """An optional dependency required by a backend is not installed
    (e.g. Pillow for raster output)."""
