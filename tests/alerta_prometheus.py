"""Verifica disparo e resolução do alerta de erros sem enviar notificações externas."""
import json
import os
import subprocess
import time
from urllib.request import urlopen

os.environ.setdefault('DOCKER_HOST', 'unix:///var/run/docker.sock')


def caos(taxa):
    body = json.dumps({'taxa_erro': taxa, 'latencia_ms': 0})
    subprocess.run(['docker', 'exec', 'clab-cafeplanalto-cliente-carga', 'curl', '--noproxy', '*', '-fsS', '-H', 'Content-Type: application/json', '-d', body, 'http://172.20.10.21:8000/admin/caos'], check=True, capture_output=True)


def esta_disparado():
    with urlopen('http://127.0.0.1:9093/api/v2/alerts', timeout=10) as resposta:
        alertas = json.load(resposta)
    return any(a.get('labels', {}).get('alertname') == 'ErrosNaApi' and a.get('status', {}).get('state') == 'active' for a in alertas)


def esperar(valor, timeout):
    limite = time.monotonic() + timeout
    while time.monotonic() < limite:
        try:
            if esta_disparado() == valor:
                return
        except Exception:
            pass
        time.sleep(5)
    raise AssertionError(f'Alerta não chegou ao estado esperado: {valor}')


try:
    caos(1)
    esperar(True, 150)
    print('Alerta de erros chegou ao Alertmanager.', flush=True)
finally:
    caos(0)
esperar(False, 240)
print('Alerta resolvido após a recuperação da API.', flush=True)
