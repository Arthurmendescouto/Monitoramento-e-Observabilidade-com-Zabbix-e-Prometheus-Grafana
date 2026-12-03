FROM alpine:3.23 AS rede
RUN apk add --no-cache iproute2 bind-tools curl traceroute
CMD ["sleep", "infinity"]

FROM coredns/coredns:1.13.1 AS coredns

FROM zabbix/zabbix-agent2:alpine-8.0-latest AS agente-oficial
FROM prom/node-exporter:v1.9.1 AS node-exporter-oficial
FROM nginx/nginx-prometheus-exporter:1.5.1 AS nginx-exporter-oficial
FROM quay.io/prometheuscommunity/postgres-exporter:v0.17.1 AS postgres-exporter-oficial

FROM alpine:3.23 AS arquivos-agente
RUN mkdir -p /opt/agente/plugins
COPY --from=agente-oficial /usr/sbin/zabbix_agent2 /opt/agente/zabbix_agent2
COPY --from=node-exporter-oficial /bin/node_exporter /opt/agente/node_exporter
COPY --chmod=0755 agente/iniciar.sh /opt/agente/iniciar
COPY agente/zabbix_agent2.conf /opt/agente/zabbix_agent2.conf

FROM rede AS dns
COPY --from=coredns /coredns /usr/local/bin/coredns
COPY --from=arquivos-agente /opt/agente /opt/agente
RUN apk add --no-cache pcre2 su-exec && adduser -S -D -H zabbix
ENTRYPOINT ["/opt/agente/iniciar"]
CMD ["coredns", "-conf", "/etc/coredns/Corefile"]

FROM rede AS roteador
RUN apk add --no-cache net-snmp net-snmp-tools
COPY roteador/snmpd.conf /etc/snmp/snmpd.conf
CMD ["snmpd", "-f", "-Lo", "-C", "-c", "/etc/snmp/snmpd.conf"]

FROM nginx:stable-alpine AS web
RUN apk add --no-cache iproute2 pcre2 su-exec && adduser -S -D -H zabbix
COPY --from=arquivos-agente /opt/agente /opt/agente
COPY --from=nginx-exporter-oficial /usr/bin/nginx-prometheus-exporter /opt/agente/nginx-prometheus-exporter
ENTRYPOINT ["/opt/agente/iniciar", "/docker-entrypoint.sh"]
CMD ["nginx", "-g", "daemon off;"]

FROM postgres:17-alpine AS db
RUN apk add --no-cache iproute2 pcre2 su-exec && adduser -S -D -H zabbix
COPY --from=arquivos-agente /opt/agente /opt/agente
COPY --from=agente-oficial /usr/sbin/zabbix-agent2-plugin/postgresql /opt/agente/postgresql
COPY --from=postgres-exporter-oficial /bin/postgres_exporter /opt/agente/postgres_exporter
COPY agente/postgresql.conf /opt/agente/plugins/postgresql.conf
COPY db/01-loja.sql /docker-entrypoint-initdb.d/01-loja.sql
COPY db/monitoramento.sql /opt/agente/monitoramento.sql
ENTRYPOINT ["/opt/agente/iniciar", "/usr/local/bin/docker-entrypoint.sh"]
CMD ["postgres"]

FROM postgres:17-alpine AS zabbix-db
RUN apk add --no-cache iproute2

# O Zabbix roda como usuário zabbix. Só o ip precisa configurar a rede.
FROM zabbix/zabbix-server-pgsql:alpine-8.0-latest AS zabbix-server
USER root
RUN apk add --no-cache iproute2 net-snmp-tools libcap-setcap \
    && setcap cap_net_admin=ep "$(readlink -f "$(command -v ip)")"
USER 1997

FROM zabbix/zabbix-web-nginx-pgsql:alpine-8.0-latest AS zabbix-web
USER root
RUN apk add --no-cache iproute2 libcap-setcap \
    && setcap cap_net_admin=ep "$(readlink -f "$(command -v ip)")"
USER 1997

FROM python:3.12-alpine AS api
RUN apk add --no-cache iproute2 pcre2 su-exec && adduser -S -D -H zabbix
COPY --from=arquivos-agente /opt/agente /opt/agente

WORKDIR /app
COPY api/requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY api/main.py .

ENTRYPOINT ["/opt/agente/iniciar"]
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

FROM grafana/k6:1.7.1 AS k6

FROM rede AS cliente-carga
COPY --from=k6 /usr/bin/k6 /usr/local/bin/k6
COPY carga/ /carga/
CMD ["sh", "/carga/continuo.sh"]

FROM prom/prometheus:v3.5.0 AS prometheus-oficial
<<<<<<< HEAD
FROM prom/blackbox-exporter:v0.27.0 AS blackbox-oficial
FROM prom/alertmanager:v0.28.1 AS alertmanager-oficial
FROM grafana/loki:3.5.5 AS loki-oficial

FROM rede AS prometheus
COPY --from=prometheus-oficial /bin/prometheus /usr/local/bin/prometheus
COPY --from=prometheus-oficial /bin/promtool /usr/local/bin/promtool
CMD ["prometheus", "--config.file=/etc/prometheus/prometheus.yml", "--storage.tsdb.path=/prometheus", "--storage.tsdb.retention.time=7d", "--web.listen-address=:9090"]

FROM rede AS sonda
COPY --from=blackbox-oficial /bin/blackbox_exporter /usr/local/bin/blackbox_exporter
CMD ["blackbox_exporter", "--config.file=/etc/blackbox/blackbox.yml", "--web.listen-address=:9115"]

FROM rede AS alertmanager
COPY --from=alertmanager-oficial /bin/alertmanager /usr/local/bin/alertmanager
CMD ["alertmanager", "--config.file=/etc/alertmanager/alertmanager.yml", "--storage.path=/alertmanager", "--web.listen-address=:9093"]

FROM rede AS loki
COPY --from=loki-oficial /usr/bin/loki /usr/local/bin/loki
CMD ["loki", "-config.file=/etc/loki/config.yml"]

FROM grafana/grafana:12.1.1 AS grafana
USER root
RUN apk add --no-cache iproute2

FROM grafana/alloy:v1.10.2 AS alloy
USER root
RUN apt-get update && apt-get install -y --no-install-recommends iproute2 && rm -rf /var/lib/apt/lists/*
CMD ["run", "/etc/alloy/config.alloy", "--storage.path=/var/lib/alloy/data", "--disable-reporting"]

FROM ghcr.io/google/cadvisor:v0.60.5 AS cadvisor
RUN apk add --no-cache iproute2
=======

FROM rede AS prometheus
COPY --from=prometheus-oficial /bin/prometheus /bin/promtool /usr/local/bin/
CMD ["prometheus", "--config.file=/etc/prometheus/prometheus.yml", "--storage.tsdb.path=/prometheus"]
>>>>>>> 7c589f1 (feat: email no zabbix funcionando)
