"""Resolves the renderer that should handle a given output format."""

from __future__ import annotations

from ..exceptions import MissingDependencyError
from ..output import Format
from .base import Renderer
from .svg import SvgRenderer


class RendererRegistry:
    """SVG goes to the pure-Python SvgRenderer; raster formats go to the Pillow backend.

    The raster renderer is created lazily, so SVG-only usage works even when Pillow is
    not installed.
    """

    def __init__(self, svg: Renderer | None = None, raster: Renderer | None = None) -> None:
        self._svg = svg
        self._raster = raster

    def renderer_for(self, fmt: Format) -> Renderer:
        if fmt is Format.SVG:
            if self._svg is None:
                self._svg = SvgRenderer()
            return self._svg

        if self._raster is None:
            try:
                from .pillow import PillowRenderer
            except ImportError as exc:  # pragma: no cover - exercised when Pillow is absent
                raise MissingDependencyError(
                    "Raster output (PNG/JPEG/GIF/WebP) requires Pillow. "
                    'Install it with: pip install "pythoncharthandler[raster]"'
                ) from exc
            self._raster = PillowRenderer()
        return self._raster
