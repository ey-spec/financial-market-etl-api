FROM apache/airflow:2.11.0-python3.12

USER airflow

# Same dependencies as pyproject.toml (Airflow already ships some of them)
RUN pip install --no-cache-dir \
    "httpx>=0.29.0" \
    "matplotlib>=3.11.2" \
    "numpy>=2.5.5" \
    "pandas>=2.2" \
    "psycopg[binary]>=3.3.9" \
    "pydantic-settings>=2.16.3" \
    "tzdata>=2024.1"

# Your ETL code and SQL migrations, importable as `import etl`
COPY --chown=airflow:root etl /opt/airflow/etl_src/etl
COPY --chown=airflow:root migrations /opt/airflow/etl_src/migrations
ENV PYTHONPATH="/opt/airflow/etl_src:${PYTHONPATH}"