"""Linear axis scaling with human-friendly bounds."""

from __future__ import annotations

import math


class LinearScale:
    """Maps values from ``[0 .. nice_max]`` onto pixel lengths, choosing a friendly
    upper bound (1/2/5 x 10^n) so gridline labels read cleanly."""

    def __init__(self, data_max: float) -> None:
        self.max = self.nice_max(data_max)

    @staticmethod
    def nice_max(data_max: float) -> float:
        if data_max <= 0.0:
            return 1.0
        exponent = math.floor(math.log10(data_max))
        magnitude = 10.0**exponent
        fraction = data_max / magnitude
        if fraction <= 1.0:
            nice = 1.0
        elif fraction <= 2.0:
            nice = 2.0
        elif fraction <= 5.0:
            nice = 5.0
        else:
            nice = 10.0
        return nice * magnitude

    def length_of(self, value: float, pixel_span: float) -> float:
        """Pixel length (from the baseline) representing ``value`` across ``pixel_span``."""
        return (value / self.max) * pixel_span

    def ticks(self, count: int = 4) -> list[float]:
        count = max(1, count)
        return [self.max * i / count for i in range(count + 1)]
