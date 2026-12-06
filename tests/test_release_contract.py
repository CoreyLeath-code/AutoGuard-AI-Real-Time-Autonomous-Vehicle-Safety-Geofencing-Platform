"""Check the source version contract before building a release candidate."""

from pathlib import Path
import tomllib

from services.api.main import app

ROOT = Path(__file__).resolve().parents[1]


def test_release_versions_match():
    with (ROOT / "pyproject.toml").open("rb") as stream:
        version = tomllib.load(stream)["project"]["version"]
    chart = (ROOT / "infra/helm/autoguard/Chart.yaml").read_text(encoding="utf-8")
    values = (ROOT / "infra/helm/autoguard/values.yaml").read_text(encoding="utf-8")
    assert app.version == version
    assert f"version: {version}\n" in chart
    assert f'appVersion: "{version}"' in chart
    assert f'tag: "v{version}"' in values


def test_canonical_cpu_image_matches_compatibility_copy():
    canonical = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    compatibility = (ROOT / "infra/monitoring/Dockerfile").read_text(encoding="utf-8")
    assert canonical == compatibility
    assert "FROM python:3.11-slim" in canonical
    assert "USER appuser" in canonical
    assert "--no-access-log" in canonical


def test_runtime_images_remove_unused_bootstrap_module():
    for path in ("Dockerfile", "apps/dashboard/Dockerfile"):
        image = (ROOT / path).read_text(encoding="utf-8")
        assert "shutil.rmtree(pathlib.Path(ensurepip.__file__).parent)" in image
        assert "('ensurepip', 'setuptools', 'wheel', 'pip')" in image
        assert "python -m pip uninstall -y setuptools wheel" in image
        assert "python -m pip uninstall -y pip" in image
        assert '"setuptools>=84.1,<85"' in image
        assert "python -m pip check" in image
