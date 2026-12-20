FROM python:3.15.3-alpine3.25

RUN apk upgrade --no-cache

WORKDIR /app

COPY requirements.txt .

RUN python -m pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY project/ ./project/

RUN adduser -D -H -u 10001 -s /sbin/nologin appuser

USER 10001:10001

CMD ["python", "project/api_monitor.py"]
