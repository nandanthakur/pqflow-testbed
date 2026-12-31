# pqflow's program next to Python, DuckDB, which reads what pqflow wrote, and what fills the company's systems.
ARG PQFLOW_IMAGE
FROM ${PQFLOW_IMAGE} AS pqflow

FROM python:3.13-slim-trixie
RUN pip install --no-cache-dir duckdb==1.4.3 openpyxl==3.1.5 "psycopg[binary]==3.2.13" \
    pymongo==4.20.3 pymssql==2.6.0 PyMySQL==1.2.4
# Older releases, for the cases about an upgrade. They come first, so that images for other versions of pqflow share them.
COPY --from=ghcr.io/nandanthakur/pqflow:v0.3.0 /usr/local/bin/pqflow /usr/local/bin/pqflow-v0.3.0
COPY --from=ghcr.io/nandanthakur/pqflow:v0.4.0 /usr/local/bin/pqflow /usr/local/bin/pqflow-v0.4.0
COPY --from=ghcr.io/nandanthakur/pqflow:v0.4.1 /usr/local/bin/pqflow /usr/local/bin/pqflow-v0.4.1
COPY --from=pqflow /usr/local/bin/pqflow /usr/local/bin/pqflow
WORKDIR /testbed
ENV PYTHONDONTWRITEBYTECODE=1
ENTRYPOINT ["python", "-m"]
