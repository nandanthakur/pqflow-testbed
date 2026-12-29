# pqflow's program next to Python and DuckDB, which reads what pqflow wrote.
ARG PQFLOW_IMAGE
FROM ${PQFLOW_IMAGE} AS pqflow

FROM python:3.13-slim-trixie
RUN pip install --no-cache-dir duckdb==1.4.3
COPY --from=pqflow /usr/local/bin/pqflow /usr/local/bin/pqflow
WORKDIR /testbed
ENV PYTHONDONTWRITEBYTECODE=1
ENTRYPOINT ["python", "-m"]
