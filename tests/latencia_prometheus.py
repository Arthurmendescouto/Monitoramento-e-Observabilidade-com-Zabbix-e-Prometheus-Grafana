"""Verifica uma janela recente com latência artificial, restaurando a API."""
import json
import os
import subprocess
import time
from urllib.parse import urlencode
from urllib.request import urlopen

os.environ.setdefault('DOCKER_HOST', 'unix:///var/run/docker.sock')


def requisitar(path, body=None):
    cmd = ['docker', 'exec', 'clab-cafeplanalto-cliente-carga', 'curl', '--noproxy', '*', '-fsS', '--max-time', '10']
    if body is not None:
        cmd += ['-H', 'Content-Type: application/json', '-d', json.dumps(body)]
    return subprocess.run(cmd + ['http://172.20.10.21:8000' + path], check=True, capture_output=True)


try:
    requisitar('/admin/caos', {'latencia_ms': 800, 'taxa_erro': 0})
    inicio = time.monotonic()
    requisitar('/produtos')
    decorrido = time.monotonic() - inicio
    assert decorrido >= 0.8, decorrido
    time.sleep(30)
    expressao = 'histogram_quantile(0.95, sum by(le)(rate(http_request_duration_seconds_bucket{rota=~"/produtos|/pedidos"}[30s])))'
    with urlopen('http://127.0.0.1:9090/api/v1/query?' + urlencode({'query': expressao}), timeout=10) as resposta:
        resultado = json.load(resposta)['data']['result']
    assert resultado and float(resultado[0]['value'][1]) > 0.3, resultado
    print(f'Latência direta {decorrido:.2f}s; p95 recente {resultado[0]["value"][1]}s', flush=True)
finally:
    requisitar('/admin/caos', {'latencia_ms': 0, 'taxa_erro': 0})
