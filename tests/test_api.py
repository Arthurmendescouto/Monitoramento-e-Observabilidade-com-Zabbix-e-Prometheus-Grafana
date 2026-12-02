"""Verifica o contrato da cafeteria contra a API e o PostgreSQL temporários."""
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:18081"


def chamar(path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    request = Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=8) as response:
            return response.status, response.read().decode()
    except HTTPError as exc:
        return exc.code, exc.read().decode()


for tentativa in range(30):
    try:
        status, _ = chamar('/health')
        if status == 200:
            break
    except (OSError, URLError):
        pass
    time.sleep(1)
else:
    raise SystemExit('API não ficou pronta')

status, body = chamar('/produtos')
produtos = json.loads(body)
assert status == 200 and len(produtos) >= 2
produto = produtos[0]
status, body = chamar('/pedidos', {'produto_id': produto['id'], 'quantidade': 2})
pedido = json.loads(body)
assert status == 201 and pedido['total_centavos'] == produto['preco_centavos'] * 2
assert chamar('/pedidos', {'produto_id': 2147483647, 'quantidade': 1})[0] == 404
assert chamar('/pedidos', {'produto_id': produto['id'], 'quantidade': 0})[0] == 422
status, body = chamar('/admin/caos', {'taxa_erro': 1})
assert status == 200 and json.loads(body)['taxa_erro'] == 1
assert chamar('/produtos')[0] == 500
assert chamar('/admin/caos', {'taxa_erro': 0})[0] == 200
assert chamar('/produtos')[0] == 200
status, metricas = chamar('/metrics')
assert status == 200
for metrica in ('http_requests_total', 'http_request_duration_seconds', 'pedidos_criados_total', 'pedidos_valor_reais_total', 'db_pool_conexoes_em_uso'):
    assert metrica in metricas, metrica
print(f'API, banco, pedido #{pedido["id"]}, falha e métricas: OK')
