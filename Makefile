SHELL := /bin/bash
TOPOLOGIA := cafeplanalto.clab.yml
BRIDGES := sw-servicos sw-gerencia sw-filial
CLIENTE := clab-cafeplanalto-cliente-carga

.PHONY: up build bridges down check check-app

up: build bridges
	sudo containerlab deploy -t $(TOPOLOGIA)

build:
	sudo docker build -f imagens/Dockerfile --target rede -t cafeplanalto/rede:lab imagens
	sudo docker build -f imagens/Dockerfile --target dns -t cafeplanalto/dns:lab imagens
	sudo docker build -f imagens/Dockerfile --target web -t cafeplanalto/web:lab imagens
	sudo docker build -f imagens/Dockerfile --target db -t cafeplanalto/db:lab imagens
	sudo docker build -f imagens/Dockerfile --target api -t cafeplanalto/api:lab imagens
	sudo docker build -f imagens/Dockerfile --target cliente-carga -t cafeplanalto/cliente-carga:lab imagens

bridges:
	@set -e; for bridge in $(BRIDGES); do \
		if ! ip link show dev "$$bridge" >/dev/null 2>&1; then \
			sudo ip link add name "$$bridge" type bridge; \
		fi; \
		sudo ip link set dev "$$bridge" up; \
	done

down:
	sudo containerlab destroy -t $(TOPOLOGIA) --cleanup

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
