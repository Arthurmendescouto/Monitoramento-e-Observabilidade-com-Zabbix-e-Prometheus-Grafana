FROM alpine:3.23 AS rede
RUN apk add --no-cache iproute2 bind-tools curl traceroute
CMD ["sleep", "infinity"]

FROM coredns/coredns:1.13.1 AS coredns

FROM rede AS dns
COPY --from=coredns /coredns /usr/local/bin/coredns
CMD ["coredns", "-conf", "/etc/coredns/Corefile"]

FROM nginx:stable-alpine AS web
RUN apk add --no-cache iproute2

# ------------------

FROM postgres:17-alpine AS db
RUN apk add --no-cache iproute2
COPY db/01-loja.sql /docker-entrypoint-initdb.d/01-loja.sql

FROM python:3.12-slim AS api
RUN apt-get update \
    && apt-get install -y --no-install-recommends iproute2 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY api/requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY api/main.py .

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

FROM grafana/k6:1.7.1 AS k6

FROM rede AS cliente-carga
COPY --from=k6 /usr/bin/k6 /usr/local/bin/k6
COPY carga/ /carga/
CMD ["sh", "/carga/continuo.sh"]
