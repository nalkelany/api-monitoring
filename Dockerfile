FROM python:3.15.3-alpine3.25@sha256:13776e2caf0d34b5e76aedb7cec8682d4912b694e2cfda15ec7391124c1d211b

WORKDIR /app

COPY requirements.lock .

RUN python -m pip install --no-cache-dir setuptools==84.2.1 \
    && pip install --no-cache-dir --require-hashes -r requirements.lock

COPY project/ ./project/

RUN adduser -D -H -u 10001 -s /sbin/nologin appuser

RUN mkdir -p \
    /app/local_data/databases \
    /app/local_data/logs \
    /app/local_data/reports \
    /app/local_data/runtime \
    && chown -R 10001:10001 /app/local_data

USER 10001:10001

CMD ["python", "project/api_monitor.py"]
