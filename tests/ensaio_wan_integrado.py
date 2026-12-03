"""Ensaia a WAN nas duas plataformas; restaura interface e rotas em qualquer falha."""
import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

os.environ.setdefault('DOCKER_HOST', 'unix:///var/run/docker.sock')
RAIZ = Path(__file__).resolve().parents[1]
token = None


def api(method, params):
    headers = {'Content-Type':'application/json-rpc'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    req = Request('http://127.0.0.1:8080/api_jsonrpc.php', json.dumps({'jsonrpc':'2.0','method':method,'params':params,'id':1}).encode(), headers)
    with urlopen(req, timeout=10) as response:
        dados = json.load(response)
    if 'error' in dados:
        raise RuntimeError('Erro na consulta à API do Zabbix: ' + method)
    return dados['result']


def prom(expr):
    with urlopen('http://127.0.0.1:9090/api/v1/query?' + urlencode({'query':expr}), timeout=10) as response:
        return [float(x['value'][1]) for x in json.load(response)['data']['result']]


def docker(*args):
    subprocess.run(['docker', *args], check=True, capture_output=True, timeout=15)


def no(nome, *args):
    docker('exec', 'clab-cafeplanalto-' + nome, *args)


def restaurar():
    no('r-filial', 'ip', 'link', 'set', 'eth1', 'up')
    no('r-filial', 'ip', 'route', 'replace', '172.20.10.0/24', 'via', '10.0.0.1', 'dev', 'eth1')
    no('r-filial', 'ip', 'route', 'replace', '172.20.99.0/24', 'via', '10.0.0.1', 'dev', 'eth1')
    no('r-matriz', 'ip', 'route', 'replace', '172.20.20.0/24', 'via', '10.0.0.2', 'dev', 'eth1')


def estado():
    triggers = api('trigger.get', {'filter':{'description':'WAN: roteador da filial inacessível'},'output':['triggerid','value']})
    if len(triggers) != 1:
        raise RuntimeError('Trigger WAN do Zabbix não encontrada de forma única.')
    return triggers[0]


senha = (RAIZ / '.zabbix-admin-password').read_text(encoding='utf-8').strip()
token = api('user.login', {'username':'Admin','password':senha})
if estado()['value'] != '0' or prom('up{job="blackbox-exporter"}') != [1.0]:
    raise SystemExit('A WAN não está saudável no início; nenhum teste foi iniciado.')
inicio = time.monotonic()
resultados = {'inicio_utc': datetime.now(timezone.utc).isoformat(), 'cenario':'WAN desligada'}
try:
    no('r-filial','ip','link','set','eth1','down')
    limite = time.monotonic() + 180
    while time.monotonic() < limite:
        if 'prometheus_segundos' not in resultados and prom('up{job="blackbox-exporter"}') == [0.0]:
            resultados['prometheus_segundos'] = round(time.monotonic()-inicio, 1)
            print('Prometheus detectou indisponibilidade da sonda.', flush=True)
        if 'zabbix_segundos' not in resultados and estado()['value'] == '1':
            resultados['zabbix_segundos'] = round(time.monotonic()-inicio, 1)
            print('Zabbix detectou indisponibilidade da WAN.', flush=True)
        if 'prometheus_firing_segundos' not in resultados and prom('ALERTS{alertname="SondaFilialIndisponivel",alertstate="firing"}'):
            resultados['prometheus_firing_segundos'] = round(time.monotonic()-inicio, 1)
            print('Alerta da WAN disparou no Prometheus.', flush=True)
        if all(x in resultados for x in ('prometheus_segundos','zabbix_segundos','prometheus_firing_segundos')):
            break
        time.sleep(5)
    if not all(x in resultados for x in ('prometheus_segundos','zabbix_segundos','prometheus_firing_segundos')):
        raise AssertionError('As duas plataformas não apresentaram todos os sinais dentro de 180 s.')
    # Uma dependência é avaliada pelo registro de problemas, não apenas pelo valor do trigger filho.
    filial = api('host.get', {'filter': {'host': 'cliente-carga'}, 'output': ['hostid']})[0]
    problemas = api('problem.get', {'hostids': [filial['hostid']], 'recent':False,
        'output':['name','r_eventid'],'filter':{'name':['ICMP Ping: Unavailable by ICMP ping']}})
    resultados['problemas_icmp_filial_abertos'] = sum(1 for p in problemas if p.get('r_eventid') == '0')
    if resultados['problemas_icmp_filial_abertos']:
        raise AssertionError('A queda da WAN abriu um alerta ICMP dependente na filial.')
finally:
    restaurar()
    print('WAN e rotas restauradas; aguardando recuperação.', flush=True)

limite = time.monotonic() + 180
while time.monotonic() < limite:
    if estado()['value'] == '0' and prom('up{job="blackbox-exporter"}') == [1.0]:
        resultados['recuperacao_utc'] = datetime.now(timezone.utc).isoformat()
        print(json.dumps(resultados, ensure_ascii=False), flush=True)
        break
    time.sleep(5)
else:
    raise AssertionError('WAN restaurada, mas as plataformas ainda não confirmaram a recuperação.')
