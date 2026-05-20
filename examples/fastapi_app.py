"""FastAPI demo for ChartHandler. Run it with uvicorn:

    pip install "pythoncharthandler[raster,demo]"
    uvicorn examples.fastapi_app:app --reload

Then open http://127.0.0.1:8000/ for the gallery, or fetch a single chart at
/charts/<name>.png or /charts/<name>.svg (names: pie, bar, combo, scatter).
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, Response

from charthandler import Axis, Chart, Format

app = FastAPI(title="ChartHandler demo")


def _charts() -> dict[str, Chart]:
    return {
        "pie": Chart.pie({"Chrome": 63, "Firefox": 19, "Safari": 12, "Edge": 6}).title(
            "Browser share"
        ),
        "bar": Chart.bar([12, 19, 7, 22, 15])
        .title("Monthly revenue")
        .categories(["Jan", "Feb", "Mar", "Apr", "May"]),
        "combo": Chart.combo()
        .add_bar("EU", [20, 24, 28, 30])
        .add_bar("US", [26, 22, 31, 29])
        .add_line("Growth %", [3.2, 4.1, 3.8, 5.0], axis=Axis.RIGHT)
        .title("Sales + growth (dual axis)")
        .categories(["Q1", "Q2", "Q3", "Q4"]),
        "scatter": Chart.scatter([(1, 5), (2, 9), (4, 3), (6, 7), (8, 6)], "A")
        .add_points("B", [(1, 2), (3, 6), (5, 4), (7, 8)])
        .title("Scatter"),
    }


def _get(name: str) -> Chart:
    chart = _charts().get(name)
    if chart is None:
        raise HTTPException(status_code=404, detail=f"unknown chart '{name}'")
    return chart


@app.get("/charts/{name}.png")
def chart_png(name: str) -> Response:
    return Response(content=_get(name).to_png(), media_type="image/png")


@app.get("/charts/{name}.svg")
def chart_svg(name: str) -> Response:
    return Response(content=_get(name).to_svg(), media_type="image/svg+xml")


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    cards = "".join(
        f"<figure><figcaption>{name}</figcaption>"
        f"{chart.to_html_img(Format.PNG, alt=name, width=360)}</figure>"
        for name, chart in _charts().items()
    )
    return (
        "<!doctype html><html><head><meta charset='utf-8'><title>ChartHandler demo</title>"
        "<style>body{font-family:sans-serif;margin:2rem}"
        ".grid{display:flex;flex-wrap:wrap;gap:1rem}figure{margin:0}"
        "img{border:1px solid #eee;border-radius:8px}</style></head><body>"
        "<h1>ChartHandler &mdash; FastAPI demo</h1>"
        "<p>Each chart is an inline base64 PNG (no external request).</p>"
        f"<div class='grid'>{cards}</div></body></html>"
    )
