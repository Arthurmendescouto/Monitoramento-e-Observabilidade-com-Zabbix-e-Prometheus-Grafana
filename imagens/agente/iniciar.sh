#!/bin/sh
set -eu

# O serviço principal mantém seu próprio entrypoint e recebe os sinais do Docker.
su-exec zabbix /opt/agente/zabbix_agent2 -f -c /opt/agente/zabbix_agent2.conf >&2 &
/opt/agente/node_exporter --web.listen-address=:9100 >&2 &
if [ -x /opt/agente/nginx-prometheus-exporter ]; then
    /opt/agente/nginx-prometheus-exporter --nginx.scrape-uri=http://127.0.0.1/basic_status >&2 &
fi
if [ -x /opt/agente/postgres_exporter ]; then
    export DATA_SOURCE_URI="127.0.0.1:5432/${POSTGRES_DB}?sslmode=disable"
    export DATA_SOURCE_USER="${POSTGRES_USER}"
    export DATA_SOURCE_PASS="${POSTGRES_PASSWORD}"
    /opt/agente/postgres_exporter >&2 &
fi
exec "$@"
