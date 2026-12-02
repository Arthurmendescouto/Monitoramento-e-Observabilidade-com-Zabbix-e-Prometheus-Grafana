"""Ensaia falhas no laboratório ativo; restaura cada falha mesmo se o teste falhar."""
import json
import os
import subprocess
import time
from urllib.parse import urlencode
from urllib.request import urlopen

os.environ.setdefault('DOCKER_HOST', 'unix:///var/run/docker.sock')
PREFIXO = 'clab-cafeplanalto-'


def docker(*args, check=True):
    return subprocess.run(['docker', *args], text=True, capture_output=True, check=check)


def no(nome, *args, check=True):
    return docker('exec', PREFIXO + nome, *args, check=check)


def caos(latencia=0, erros=0):
    corpo = json.dumps({'latencia_ms': latencia, 'taxa_erro': erros})
    return no('cliente-carga', 'curl', '--noproxy', '*', '-fsS', '-H', 'Content-Type: application/json', '-d', corpo, 'http://172.20.10.21:8000/admin/caos')


def restaurar_topologia():
    # Reiniciar um nó Docker não recria os enlaces veth do Containerlab.
    subprocess.run(['make', 'recuperar'], check=True, capture_output=True, text=True, timeout=180)


def restaurar_wan():
    no('r-filial', 'ip', 'link', 'set', 'eth1', 'up')
    # O kernel remove as rotas cujo próximo salto ficou inacessível ao derrubar a interface.
    for rede in ('172.20.10.0/24', '172.20.99.0/24'):
        no('r-filial', 'ip', 'route', 'replace', rede, 'via', '10.0.0.1', 'dev', 'eth1')


def valor(expr):
    try:
        with urlopen('http://127.0.0.1:9090/api/v1/query?' + urlencode({'query': expr}), timeout=8) as resposta:
            resultados = json.load(resposta)['data']['result']
        return [float(item['value'][1]) for item in resultados]
    except Exception:
        return []


def aguardar(expr, predicado, timeout=65):
    limite = time.monotonic() + timeout
    ultima = []
    while time.monotonic() < limite:
        ultima = valor(expr)
        if ultima and predicado(ultima):
            return ultima
        time.sleep(3)
    raise AssertionError(f'{expr}: valor observado {ultima}')


def igual(n):
    return lambda valores: all(v == n for v in valores)


def passo(nome, aplicar, restaurar, expr, predicado, espera_inicial=0):
    print(f'INÍCIO {nome}', flush=True)
    try:
        aplicar()
        if espera_inicial:
            time.sleep(espera_inicial)
        observado = aguardar(expr, predicado)
        print(f'OK {nome}: {expr} = {observado}', flush=True)
    finally:
        restaurar()
    aguardar('up{job="blackbox-exporter"}', igual(1))
    aguardar('probe_success{job="sonda-http"}', igual(1))
    print(f'RECUPERADO {nome}', flush=True)


aguardar('probe_success{job="sonda-http"}', igual(1))
passo('WAN desligada', lambda: no('r-filial', 'ip', 'link', 'set', 'eth1', 'down'), restaurar_wan, 'up{job="blackbox-exporter"}', igual(0))
passo('Rota removida', lambda: no('r-matriz', 'ip', 'route', 'del', '172.20.20.0/24'), lambda: no('r-matriz', 'ip', 'route', 'replace', '172.20.20.0/24', 'via', '10.0.0.2', 'dev', 'eth1'), 'up{job="blackbox-exporter"}', igual(0))
passo('Latência e perda na WAN', lambda: no('r-filial', 'tc', 'qdisc', 'add', 'dev', 'eth1', 'root', 'netem', 'delay', '300ms', 'loss', '5%'), lambda: no('r-filial', 'tc', 'qdisc', 'del', 'dev', 'eth1', 'root', check=False), 'probe_duration_seconds{job="sonda-http"}', lambda v: v[0] > 0.3)
passo('Banco parado', lambda: docker('stop', PREFIXO + 'db'), restaurar_topologia, 'probe_success{job="sonda-http"}', igual(0))
passo('API lenta', lambda: caos(latencia=800), lambda: caos(), 'histogram_quantile(0.95, sum by(le)(rate(http_request_duration_seconds_bucket{rota=~"/produtos|/pedidos"}[30s])))', lambda v: v[0] > 0.3, espera_inicial=20)
passo('Erros na API', lambda: caos(erros=0.2), lambda: caos(), 'sum(rate(http_requests_total{status=~"5..",rota=~"/produtos|/pedidos"}[30s]))', lambda v: v[0] > 0, espera_inicial=20)
passo('DNS parado', lambda: docker('stop', PREFIXO + 'dns'), restaurar_topologia, 'probe_success{job="sonda-dns"}', igual(0))
print('Sete cenários do Prometheus ensaiados.', flush=True)
