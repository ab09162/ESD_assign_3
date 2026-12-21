FROM python:3.12.10-slim-bookworm AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --gid 10001 campus \
    && useradd --uid 10001 --gid campus --no-create-home campus \
    && mkdir -p /var/log/campus \
    && chown campus:campus /var/log/campus
COPY app ./app
COPY assignment2 ./assignment2
COPY assignment3 ./assignment3
USER campus
EXPOSE 8000 50051 8001
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]

FROM base AS test
USER root
COPY requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY tests ./tests
COPY pyproject.toml ./
USER campus
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
