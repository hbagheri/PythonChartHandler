"""The renderer contract and capability guard."""

from __future__ import annotations

from abc import ABC, abstractmethod

from ..exceptions import UnsupportedChartTypeError, UnsupportedFormatError
from ..output import Format, RenderedChart
from ..spec import ChartSpec, ChartType


class Renderer(ABC):
    """A rendering backend: turns a backend-agnostic ChartSpec into output bytes of the
    requested Format. Subclasses declare their capabilities and implement ``_render``."""

    @abstractmethod
    def supported_formats(self) -> frozenset[Format]: ...

    @abstractmethod
    def supported_types(self) -> frozenset[ChartType]: ...

    def supports(self, fmt: Format) -> bool:
        return fmt in self.supported_formats()

    def can_render(self, chart_type: ChartType) -> bool:
        return chart_type in self.supported_types()

    def render(self, spec: ChartSpec, fmt: Format) -> RenderedChart:
        if not self.supports(fmt):
            raise UnsupportedFormatError(
                f"{type(self).__name__} cannot produce {fmt.value.upper()} output."
            )
        if not self.can_render(spec.type):
            raise UnsupportedChartTypeError(
                f'{type(self).__name__} does not support the "{spec.type.value}" chart type.'
            )
        return self._render(spec, fmt)

    @abstractmethod
    def _render(self, spec: ChartSpec, fmt: Format) -> RenderedChart:
        """Draw the chart. Reached only after format/type have been validated."""
