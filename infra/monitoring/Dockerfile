FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY libs/ libs/
COPY services/ services/
COPY agents/ agents/
COPY apps/ apps/
RUN pip install --no-cache-dir ".[observability]" && useradd --create-home --uid 1000 appuser
USER appuser
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-m", "uvicorn", "services.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
