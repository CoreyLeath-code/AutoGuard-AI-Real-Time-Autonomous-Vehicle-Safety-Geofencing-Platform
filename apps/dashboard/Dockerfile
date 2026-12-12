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

# Install dependencies
RUN pip install --no-cache-dir \
    "streamlit>=1.35,<2" \
    "requests>=2.31,<3"

# Copy application source
COPY apps/ apps/
COPY libs/ libs/

# The prebuilt runtime does not create environments or bootstrap pip.
# Remove the actual unused ensurepip module and its embedded legacy wheels,
# and uninstall build tooling itself, not just its vulnerability metadata.
# Check dependency consistency before removing the installer.
RUN python -m pip uninstall -y setuptools wheel \
    && python -m pip check \
    && python -m pip uninstall -y pip \
    && python -c "import ensurepip, pathlib, shutil; shutil.rmtree(pathlib.Path(ensurepip.__file__).parent)" \
    && python -c "import importlib.util; assert all(importlib.util.find_spec(name) is None for name in ('ensurepip', 'setuptools', 'wheel', 'pip'))"
# Run as a non-root user
RUN useradd --uid 1000 --create-home appuser
USER appuser

ENV PYTHONPATH=/app

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"

CMD ["streamlit", "run", "apps/dashboard/streamlit_app.py", \
     "--server.port=8501", "--server.address=0.0.0.0"]
