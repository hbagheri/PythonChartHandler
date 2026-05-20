"""Output format enum and the rendered-chart value object."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from enum import Enum
from html import escape
from pathlib import Path

from .exceptions import UnsupportedFormatError


class Format(Enum):
    """Output formats a renderer can produce."""

    PNG = "png"
    JPEG = "jpeg"
    GIF = "gif"
    WEBP = "webp"
    SVG = "svg"

    @property
    def mime_type(self) -> str:
        return {
            Format.PNG: "image/png",
            Format.JPEG: "image/jpeg",
            Format.GIF: "image/gif",
            Format.WEBP: "image/webp",
            Format.SVG: "image/svg+xml",
        }[self]

    @property
    def extension(self) -> str:
        return "jpg" if self is Format.JPEG else self.value

    @property
    def is_vector(self) -> bool:
        return self is Format.SVG

    @property
    def is_raster(self) -> bool:
        return not self.is_vector

    @classmethod
    def from_extension(cls, value: str) -> "Format":
        """Resolve a Format from a file extension or mime type (case-insensitive)."""
        normalized = value.strip().lstrip(".").lower()
        mapping = {
            "png": cls.PNG, "image/png": cls.PNG,
            "jpg": cls.JPEG, "jpeg": cls.JPEG, "image/jpeg": cls.JPEG,
            "gif": cls.GIF, "image/gif": cls.GIF,
            "webp": cls.WEBP, "image/webp": cls.WEBP,
            "svg": cls.SVG, "svg+xml": cls.SVG, "image/svg+xml": cls.SVG,
        }
        try:
            return mapping[normalized]
        except KeyError:
            raise UnsupportedFormatError(f'Unknown image format "{value}".') from None


@dataclass(frozen=True)
class RenderedChart:
    """The result of rendering a chart: the output bytes plus their format.

    Provides a uniform set of output targets regardless of the backend, including the
    base64 / data-URI helpers used to embed charts inline in offline HTML emails.
    """

    data: bytes
    format: Format

    @property
    def mime_type(self) -> str:
        return self.format.mime_type

    def to_bytes(self) -> bytes:
        return self.data

    def to_text(self) -> str:
        """The output decoded as UTF-8 text (useful for SVG)."""
        return self.data.decode("utf-8")

    def to_base64(self) -> str:
        return base64.b64encode(self.data).decode("ascii")

    def to_data_uri(self) -> str:
        """A ``data:`` URI for an ``<img src="...">`` with no external request."""
        return f"data:{self.mime_type};base64,{self.to_base64()}"

    def to_html_img(self, **attributes: str | int) -> str:
        """A complete, self-contained ``<img>`` tag using the data-URI as its source."""
        attrs = {"src": self.to_data_uri(), **attributes}
        rendered = " ".join(
            f'{name}="{escape(str(value), quote=True)}"' for name, value in attrs.items()
        )
        return f"<img {rendered} />"

    def save(self, path: str | Path) -> None:
        Path(path).write_bytes(self.data)

    @property
    def size(self) -> int:
        return len(self.data)

    def __len__(self) -> int:
        return len(self.data)

    def __bytes__(self) -> bytes:
        return self.data
