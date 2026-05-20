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

The version is derived from the git tag by **setuptools-scm** — there is **no version
number to edit** anywhere. Just tag and push:

```bash
# 1. (optional) update CHANGELOG.md and commit it
# 2. tag the release and push the tag:
git tag -a v0.2.0 -m "v0.2.0"
git push origin v0.2.0     # <- builds version 0.2.0 and publishes it to PyPI
```

Each tag must be a new, higher version (PyPI never allows re-uploading a version).
Between releases, builds get a dev version like `0.2.0.dev3+g<hash>` automatically.

The workflow builds the sdist + wheel and publishes them to PyPI. After it succeeds:

```bash
pip install pythoncharthandler            # SVG only
pip install "pythoncharthandler[raster]"  # + Pillow raster
```

> Note: the existing `v0.1.0` tag was pushed before this workflow existed, so it won't
> auto-publish. Once the pending publisher is configured, push a fresh tag (e.g. `v0.1.0`
> re-created, or `v0.1.1`) to publish.
