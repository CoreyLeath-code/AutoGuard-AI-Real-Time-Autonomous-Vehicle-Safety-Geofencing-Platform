FROM python:3.13-slim
# Refresh the Debian security packages even when the upstream image lags.
# Upgrade packaging tools to the fixed-version floors identified by Trivy.
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-cache-dir --upgrade \
        "pip>=26.2,<27" "setuptools>=84.1,<85" "wheel>=0.46.2,<1" \
        "jaraco.context>=6.1,<7"
WORKDIR /app
COPY pyproject.toml README.md ./
COPY libs/ libs/
COPY services/ services/
COPY agents/ agents/
COPY apps/ apps/
RUN pip install --no-cache-dir ".[observability]" && useradd --create-home --uid 1000 appuser
# The prebuilt runtime does not create environments or bootstrap pip.
# Remove the actual unused ensurepip module and its embedded legacy wheels,
# and uninstall build tooling itself, not just its vulnerability metadata.
# Check dependency consistency before removing the installer.
RUN python -m pip uninstall -y setuptools wheel \
    && python -m pip check \
    && python -m pip uninstall -y pip \
    && python -c "import ensurepip, pathlib, shutil; shutil.rmtree(pathlib.Path(ensurepip.__file__).parent)" \
    && python -c "import importlib.util; assert all(importlib.util.find_spec(name) is None for name in ('ensurepip', 'setuptools', 'wheel', 'pip'))"
USER appuser
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health/live', timeout=3)"
CMD ["python", "-m", "uvicorn", "services.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
