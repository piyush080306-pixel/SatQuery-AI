# ---------------------------------------------------------------------------
# SatQuery AI — backend image
# ---------------------------------------------------------------------------
# Python 3.12 with the geospatial system libraries GDAL/GEOS/PROJ. The heavy ML
# wheels (torch, transformers) are installed from requirements.txt; models are
# still loaded lazily and reported UNAVAILABLE when a checkpoint is absent.
# ---------------------------------------------------------------------------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Geospatial system dependencies (GDAL/GEOS/PROJ) for rasterio/geopandas/pyproj.
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        gdal-bin \
        libgdal-dev \
        libgeos-dev \
        libproj-dev \
        curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first for better layer caching.
COPY requirements.txt ./
RUN python -m pip install --upgrade pip && pip install -r requirements.txt

# Application code.
COPY . .

# Run as a non-root user.
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/storage /app/checkpoints /app/datasets \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
