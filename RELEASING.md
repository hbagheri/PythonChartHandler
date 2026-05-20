# Releasing to PyPI

This repo publishes to PyPI automatically via **Trusted Publishing** (OIDC) — no API
tokens are stored. Pushing a `v*` tag triggers `.github/workflows/publish.yml`.

## One-time setup

1. **Create the GitHub environment** (repo → Settings → Environments → New environment)
   named exactly **`pypi`**.

2. **Register the pending publisher on PyPI** (this works before the project exists):
   - Log in at <https://pypi.org> → your account → **Publishing** →
     *Add a new pending publisher*.
   - Fill in:
     | Field | Value |
     |---|---|
     | PyPI Project Name | `pythoncharthandler` |
     | Owner | `hbagheri` |
     | Repository name | `PythonChartHandler` |
     | Workflow name | `publish.yml` |
     | Environment name | `pypi` |

   (For dry runs, do the same at <https://test.pypi.org> and point the publish action at
   TestPyPI with `with: { repository-url: https://test.pypi.org/legacy/ }`.)

## Cutting a release

```bash
# 1. bump the version in pyproject.toml and src/charthandler/__init__.py (__version__)
# 2. update CHANGELOG.md
# 3. commit, then tag and push:
git commit -am "Release v0.1.1"
git tag -a v0.1.1 -m "v0.1.1"
git push origin main
git push origin v0.1.1     # <- triggers the publish workflow
```

The workflow builds the sdist + wheel and publishes them to PyPI. After it succeeds:

```bash
pip install pythoncharthandler            # SVG only
pip install "pythoncharthandler[raster]"  # + Pillow raster
```

> Note: the existing `v0.1.0` tag was pushed before this workflow existed, so it won't
> auto-publish. Once the pending publisher is configured, push a fresh tag (e.g. `v0.1.0`
> re-created, or `v0.1.1`) to publish.
