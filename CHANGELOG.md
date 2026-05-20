# Changelog

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-05-20

### Added
- Initial release — a Python port of the PHP ChartHandler.
- Fluent `Chart` facade: `pie/donut/bar/stacked_bar/line/area/scatter/combo` with
  `title/categories/size/legend/palette/background/add_series/add_bar/add_line/add_area/add_points`
  and outputs `to_svg/to_png/to_jpeg/to_data_uri/to_html_img/to_email_img/save/render`.
- Pure-Python `SvgRenderer` (zero dependencies) covering every chart type.
- Optional `PillowRenderer` (`[raster]` extra) for PNG/JPEG/GIF/WebP.
- Backend-agnostic spec model (`ChartSpec`, `ChartType`, `Series`, `DataPoint`, `Theme`,
  `Axis`, `SeriesType`, `LegendPosition`), `Format` enum, and `RenderedChart` output object.
- Typed exceptions under `ChartHandlerError`; `py.typed`; mypy-strict + ruff clean.
