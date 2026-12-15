SHELL := /bin/bash
LAB_DOCKER_SOCKET ?= $(patsubst unix://%,%,$(DOCKER_HOST))
export LAB_DOCKER_SOCKET
TOPOLOGIA := cafeplanalto.clab.yml
BRIDGES := sw-servicos sw-gerencia sw-filial
CLIENTE := clab-cafeplanalto-cliente-carga
ZABBIX := clab-cafeplanalto-zabbix-server
DB_LOJA := clab-cafeplanalto-db
PROVISIONAR_ZABBIX := python3 -B configs/zabbix/provisionar.py

.PHONY: up recuperar recriar build build-prometheus bridges down check pedido-filial check-app check-zabbix check-agentes configurar-postgres-monitor configurar-zabbix exportar-zabbix
.PHONY: restaurar-wan restaurar-rota-filial restaurar-filial restaurar-db restaurar-dns

up: build
recuperar: OPCOES_DEPLOY := --reconfigure

up recuperar: bridges
	$(PROVISIONAR_ZABBIX) preparar
	sudo --preserve-env=LAB_DOCKER_SOCKET,DOCKER_HOST,ALERTMANAGER_CONFIG containerlab deploy -t $(TOPOLOGIA) $(OPCOES_DEPLOY)
	$(MAKE) configurar-zabbix

build: build-prometheus
	sudo docker build -f imagens/Dockerfile --target rede -t cafeplanalto/rede:lab imagens
	sudo docker build -f imagens/Dockerfile --target dns -t cafeplanalto/dns:lab imagens
	sudo docker build -f imagens/Dockerfile --target web -t cafeplanalto/web:lab imagens
	sudo docker build -f imagens/Dockerfile --target db -t cafeplanalto/db:lab imagens
	sudo docker build -f imagens/Dockerfile --target api -t cafeplanalto/api:lab imagens
	sudo docker build -f imagens/Dockerfile --target cliente-carga -t cafeplanalto/cliente-carga:lab imagens
	sudo docker build -f imagens/Dockerfile --target roteador -t cafeplanalto/roteador:lab imagens
	sudo docker build -f imagens/Dockerfile --target zabbix-db -t cafeplanalto/zabbix-db:lab imagens
	sudo docker build -f imagens/Dockerfile --target zabbix-server -t cafeplanalto/zabbix-server:lab imagens
	sudo docker build -f imagens/Dockerfile --target zabbix-web -t cafeplanalto/zabbix-web:lab imagens
	sudo docker build -f imagens/Dockerfile --target prometheus -t cafeplanalto/prometheus:lab imagens
	sudo docker build -f imagens/Dockerfile --target sonda -t cafeplanalto/sonda:lab imagens
	sudo docker build -f imagens/Dockerfile --target alertmanager -t cafeplanalto/alertmanager:lab imagens
	sudo docker build -f imagens/Dockerfile --target loki -t cafeplanalto/loki:lab imagens
	sudo docker build -f imagens/Dockerfile --target grafana -t cafeplanalto/grafana:lab imagens
	sudo docker build -f imagens/Dockerfile --target alloy -t cafeplanalto/alloy:lab imagens
	sudo docker build -f imagens/Dockerfile --target cadvisor -t cafeplanalto/cadvisor:lab imagens

build-prometheus:
	sudo docker build -f imagens/Dockerfile --target prometheus -t cafeplanalto/prometheus:lab imagens

bridges:
	@set -e; for bridge in $(BRIDGES); do \
		if ! ip link show dev "$$bridge" >/dev/null 2>&1; then \
			sudo ip link add name "$$bridge" type bridge; \
		fi; \
		sudo ip link set dev "$$bridge" up; \
	done

down:
	sudo containerlab destroy -t $(TOPOLOGIA) --cleanup

recriar: down
	$(MAKE) up

restaurar-rota-filial:
	sudo docker exec clab-cafeplanalto-r-matriz ip route replace 172.20.20.0/24 via 10.0.0.2 dev eth1

restaurar-filial:
	@estado=$$(sudo docker inspect -f '{{.State.Status}}' clab-cafeplanalto-r-filial) && \
		[ "$$estado" = exited ] && sudo docker rm clab-cafeplanalto-r-filial
	sudo --preserve-env=LAB_DOCKER_SOCKET,DOCKER_HOST,ALERTMANAGER_CONFIG containerlab deploy -t $(TOPOLOGIA)
	sudo docker exec clab-cafeplanalto-r-matriz ip addr replace 10.0.0.1/30 dev eth1
	$(MAKE) restaurar-rota-filial

pedido-filial:
	sudo docker exec $(CLIENTE) curl --noproxy '*' --fail --silent --show-error --max-time 10 \
		-X POST -H 'Content-Type: application/json' \
		-d '{"produto_id":1,"quantidade":1}' \
		http://loja.cafeplanalto.lab/pedidos
	@echo
	sudo docker exec $(CLIENTE) traceroute -I -n -q 1 -w 2 -m 5 172.20.10.20

restaurar-wan:
	sudo docker exec clab-cafeplanalto-r-filial ip link set eth1 up
	sudo docker exec clab-cafeplanalto-r-filial ip route replace 172.20.10.0/24 via 10.0.0.1 dev eth1
	sudo docker exec clab-cafeplanalto-r-filial ip route replace 172.20.99.0/24 via 10.0.0.1 dev eth1
	$(MAKE) restaurar-rota-filial

restaurar-db: NO := db
restaurar-dns: NO := dns
restaurar-db restaurar-dns:
	@estado=$$(sudo docker inspect -f '{{.State.Status}}' clab-cafeplanalto-$(NO)) && \
		[ "$$estado" = exited ] && sudo docker rm clab-cafeplanalto-$(NO)
	sudo --preserve-env=LAB_DOCKER_SOCKET,DOCKER_HOST,ALERTMANAGER_CONFIG containerlab deploy -t $(TOPOLOGIA)

check:
	@rota="$$(sudo docker exec $(CLIENTE) ip route get 172.20.10.20)" && \
		echo "$$rota" && [[ "$$rota" == *"via 172.20.20.1 dev eth1"* ]]
	@saltos="$$(sudo docker exec $(CLIENTE) traceroute -I -n -q 1 -w 2 -m 5 172.20.10.20)" && \
		echo "$$saltos" && echo "$$saltos" | awk '$$1 == 1 && $$2 == "172.20.20.1" { filial=1 } $$1 == 2 && $$2 == "10.0.0.1" { matriz=1 } $$1 == 3 && $$2 == "172.20.10.20" { loja=1 } END { exit !(filial && matriz && loja) }'
	@endereco="$$(sudo docker exec $(CLIENTE) dig +short +tries=1 +time=3 loja.cafeplanalto.lab A)" && \
		echo "$$endereco" && [[ "$$endereco" == "172.20.10.20" ]]
	sudo docker exec $(CLIENTE) curl --noproxy '*' --fail --silent --show-error --max-time 10 http://loja.cafeplanalto.lab/

check-app:
	sudo docker exec $(CLIENTE) curl --noproxy '*' --fail --silent --show-error --max-time 10 http://loja.cafeplanalto.lab/health
	@echo
	sudo docker exec $(CLIENTE) curl --noproxy '*' --fail --silent --show-error --max-time 10 http://loja.cafeplanalto.lab/produtos
	@echo
	@saida="$$(sudo docker exec $(CLIENTE) curl --noproxy '*' --fail --silent --show-error --max-time 10 http://172.20.10.21:8000/metrics)" && \
		echo "$$saida" | awk '/^# TYPE http_requests_total counter$$/ { http=1; print } /^# TYPE http_request_duration_seconds histogram$$/ { duracao=1; print } /^(pedidos_criados_total|pedidos_valor_reais_total|db_pool_conexoes_em_uso) / { negocio++; print } END { exit !(http && duracao && negocio == 3) }'

configurar-postgres-monitor:
	@echo "Aguardando o PostgreSQL da loja para habilitar a leitura de métricas..."
	@for tentativa in {1..60}; do \
		if sudo docker exec $(DB_LOJA) sh -ec 'pg_isready -q -h 127.0.0.1 -U "$$POSTGRES_USER" -d postgres'; then \
			sudo docker exec $(DB_LOJA) sh -ec 'psql -X -q -v ON_ERROR_STOP=1 -U "$$POSTGRES_USER" -d postgres -f /opt/agente/monitoramento.sql'; \
			exit $$?; \
		fi; \
		sleep 2; \
	done; echo "PostgreSQL da loja ainda não está disponível." >&2; exit 1

configurar-zabbix: configurar-postgres-monitor
	$(PROVISIONAR_ZABBIX) configurar
	@if [ -f configs/alertmanager/local/email.yml ]; then \
		python3 -B configs/zabbix/reutilizar_email_local.py; \
	fi

exportar-zabbix:
	$(PROVISIONAR_ZABBIX) exportar

check-zabbix:
	sudo docker exec $(ZABBIX) ip route get 10.0.0.2
	sudo docker exec --user zabbix $(ZABBIX) /usr/sbin/fping -c 3 10.0.0.1 10.0.0.2 172.20.20.20
	sudo docker exec $(ZABBIX) snmpwalk -v2c -c cafeplanalto-lab -m '' -On 10.0.0.1 .1.3.6.1.2.1.31.1.1.1.1
	sudo docker exec $(ZABBIX) snmpwalk -v2c -c cafeplanalto-lab -m '' -On 10.0.0.2 .1.3.6.1.2.1.31.1.1.1.1

check-agentes:
	@for ip in 172.20.10.{10,20,21,22}; do \
		valor="$$(sudo docker exec $(ZABBIX) zabbix_get -s "$$ip" -k agent.ping)" && \
			[ "$$valor" = 1 ] || exit 1; \
		echo "$$ip: Agent 2 respondeu $$valor"; \
	done
	@sudo docker exec $(ZABBIX) zabbix_get -s 172.20.10.20 -k 'web.page.get[127.0.0.1,basic_status,80]' | awk '/Active connections:/ { ok=1; print } END { exit !ok }'
	@valor="$$(sudo docker exec $(ZABBIX) zabbix_get -s 172.20.10.22 -k 'pgsql.ping["unix:/var/run/postgresql/.s.PGSQL.5432","zbx_monitor","","postgres"]')" && \
		[[ "$$valor" =~ ^1(\.0+)?$$ ]] || { echo "PostgreSQL: resposta inesperada: $$valor" >&2; exit 1; }
	@echo "PostgreSQL: plugin respondeu 1"
