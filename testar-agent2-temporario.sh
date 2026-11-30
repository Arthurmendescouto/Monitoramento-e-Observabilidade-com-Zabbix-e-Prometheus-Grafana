#!/bin/bash
set -Eeuo pipefail
origem="$PWD"
teste="$(mktemp -d /tmp/cp-agent2.XXXXXX)"
bridges=(cpa-srv cpa-ger cpa-fil)
cleanup() {
    if test -f "$teste/cafeplanalto.clab.yml"; then
        containerlab destroy -t "$teste/cafeplanalto.clab.yml" --cleanup >/dev/null 2>&1 || true
    fi
    for bridge in "${bridges[@]}"; do
        ip link delete "$bridge" type bridge 2>/dev/null || true
    done
    docker volume rm cpvag2-zabbix-pgdata cpvag2-pgdata >/dev/null 2>&1 || true
    for alvo in rede dns web db api cliente-carga roteador zabbix-db zabbix-server zabbix-web; do
        docker image rm "cpvag2/$alvo:lab" >/dev/null 2>&1 || true
    done
    rm -rf -- "$teste"
}
trap cleanup EXIT
cp -r Makefile cafeplanalto.clab.yml configs imagens loja "$teste/"
cd "$teste"
cat > .env <<'EOF'
POSTGRES_DB=cafeplanalto
POSTGRES_USER=loja
POSTGRES_PASSWORD=teste-agent2
POSTGRES_INITDB_ARGS=--no-sync
EOF

python3 - <<'PY'
from pathlib import Path

for nome in (
    "Makefile", "cafeplanalto.clab.yml", "configs/dns/Corefile",
    "configs/zabbix/provisionar.py", "configs/nginx/default.conf",
    "imagens/roteador/snmpd.conf", "imagens/agente/zabbix_agent2.conf",
):
    p = Path(nome)
    conteudo = p.read_text()
    for antes, depois in (
        ("cafeplanalto-oob", "cpvag2-oob"),
        ("cafeplanalto/", "cpvag2/"),
        ("name: cafeplanalto", "name: cpvag2"),
        ("clab-cafeplanalto-", "clab-cpvag2-"),
        ("cafeplanalto-pgdata", "cpvag2-pgdata"),
        ("cafeplanalto-zabbix-pgdata", "cpvag2-zabbix-pgdata"),
        ("172.20.", "172.26."),
        ("172.30.0.", "172.31.227."),
        ("10.0.0.", "10.216.17."),
        ("sw-servicos", "cpa-srv"),
        ("sw-gerencia", "cpa-ger"),
        ("sw-filial", "cpa-fil"),
        ("cp-srv-", "cpa-srv-"),
        ("cp-ger-", "cpa-ger-"),
        ("cp-fil-", "cpa-fil-"),
        ("127.0.0.1:8080", "127.0.0.1:18089"),
    ):
        conteudo = conteudo.replace(antes, depois)
    if nome == "cafeplanalto.clab.yml":
        conteudo = conteudo.replace(
            "image: cpvag2/zabbix-db:lab",
            "image: cpvag2/zabbix-db:lab\n      cmd: postgres -c synchronous_commit=off",
        )
    p.write_text(conteudo)
PY

echo 'Construindo e iniciando a topologia descartável'
python3 configs/zabbix/provisionar.py preparar
echo 'POSTGRES_INITDB_ARGS=--no-sync' >> .env.zabbix
if ! make up >"$teste/subida.log" 2>&1; then
    tail -75 "$teste/subida.log"
    exit 1
fi
tail -15 "$teste/subida.log"
if ! make check-app check-agentes; then
    for no in dns web db api; do docker logs --tail 12 "clab-cpvag2-$no" 2>&1 || true; done
    exit 1
fi

python3 - <<'PY'
import runpy
from time import sleep
m = runpy.run_path("configs/zabbix/provisionar.py")
api = m["Zabbix"]("http://127.0.0.1:18089/api_jsonrpc.php")
api.autenticar(m["SENHA_ADMIN"].read_text().strip())
hosts = api.chamar("host.get", {"filter": {"host": ["dns", "web", "api", "db"]}})
hosts = {host["host"]: host["hostid"] for host in hosts}
for _ in range(24):
    items = api.chamar("item.get", {
        "hostids": list(hosts.values()),
        "output": ["hostid", "name", "key_", "lastclock", "lastvalue", "error"],
    })
    pings = {i["hostid"] for i in items if i["key_"] == "agent.ping" and i["lastvalue"] == "1"}
    pg = [i for i in items if i["key_"].startswith("pgsql.ping[") and float(i["lastvalue"] or 0) == 1]
    web = [i for i in items if "nginx.connections.active" == i["key_"] and i["lastclock"] != "0"]
    if len(pings) == 4 and pg and web:
        print("A API do Zabbix registrou os quatro agent.ping, o Nginx e o PostgreSQL.")
        break
    sleep(5)
else:
    print([i for i in items if i["key_"] == "agent.ping" or i["key_"].startswith(("pgsql.ping", "nginx.connections.active"))])
    raise SystemExit("A coleta ainda não foi confirmada nos templates.")
web = next(host for host in api.chamar("host.get", {
    "hostids": [hosts["web"]], "selectParentTemplates": ["templateid", "host"],
}))
linux_e_nginx = [{"templateid": t["templateid"]} for t in web["parentTemplates"] if t["host"] != m["MODELO_ICMP"]]
api.chamar("host.update", {"hostid": hosts["web"], "templates_clear": linux_e_nginx})
api.chamar("user.logout", [])
PY

make configurar-zabbix
make exportar-zabbix
mkdir -p "$origem/configs/zabbix/templates"
cp configs/zabbix/templates/{linux-agent,nginx-agent,postgres-agent2}.yaml "$origem/configs/zabbix/templates/"
echo 'Teste do Agent 2 e exportação concluídos'
