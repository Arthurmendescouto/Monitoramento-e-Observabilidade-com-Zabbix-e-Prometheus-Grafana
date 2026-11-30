#!/bin/sh
set -eu

# O serviço principal mantém seu próprio entrypoint e recebe os sinais do Docker.
su-exec zabbix /opt/agente/zabbix_agent2 -f -c /opt/agente/zabbix_agent2.conf >&2 &
exec "$@"
