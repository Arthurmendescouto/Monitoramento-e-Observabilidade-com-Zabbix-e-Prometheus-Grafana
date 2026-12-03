"""Repete latência com janela limpa e corrige a evidência somente após validação."""
import json
import os
import subprocess
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request,urlopen

ROOT=Path(__file__).resolve().parents[1]
os.environ.setdefault('DOCKER_HOST','unix:///var/run/docker.sock')
token=None
def api(method,params):
    headers={'Content-Type':'application/json-rpc'}
    if token: headers['Authorization']='Bearer '+token
    req=Request('http://127.0.0.1:8080/api_jsonrpc.php',json.dumps({'jsonrpc':'2.0','method':method,'params':params,'id':1}).encode(),headers)
    with urlopen(req,timeout=10) as resp: result=json.load(resp)
    if 'error' in result: raise RuntimeError('Falha em '+method)
    return result['result']
def prom():
    expr='histogram_quantile(0.95,sum by(le)(rate(http_request_duration_seconds_bucket{rota=~"/produtos|/pedidos"}[30s])))'
    with urlopen('http://127.0.0.1:9090/api/v1/query?'+urlencode({'query':expr}),timeout=10) as resp:
        return [float(x['value'][1]) for x in json.load(resp)['data']['result']]
def caos(ms):
    cmd=['docker','exec','clab-cafeplanalto-cliente-carga','curl','--noproxy','*','-fsS','-H','Content-Type: application/json','-d',json.dumps({'latencia_ms':ms,'taxa_erro':0}),'http://172.20.10.21:8000/admin/caos']
    subprocess.run(cmd,check=True,capture_output=True,timeout=15)

senha=(ROOT/'.zabbix-admin-password').read_text(encoding='utf-8').strip()
token=api('user.login',{'username':'Admin','password':senha})
host=api('host.get',{'filter':{'host':'web'},'output':['hostid']})[0]['hostid']
param={'hostids':[host],'webitems':True,'filter':{'key_':'web.test.time[Loja: catálogo e pedido,Consultar catálogo,resp]'},'output':['lastvalue','lastclock']}
print('Aguardando a janela anterior de 30 segundos...',flush=True)
time.sleep(35)
inicio=time.monotonic(); epoch=int(time.time()); vistos={}
try:
    caos(800)
    # Só avaliar após uma janela inteira, para não associar amostras antigas à falha.
    time.sleep(35)
    while time.monotonic()-inicio<150:
        p=prom()
        if p and p[0]>.3 and 'prometheus' not in vistos:
            vistos['prometheus']=round(time.monotonic()-inicio,1)
        resultado=api('item.get',param)
        if resultado and int(resultado[0]['lastclock'])>=epoch and float(resultado[0]['lastvalue'])>.7 and 'zabbix' not in vistos:
            vistos['zabbix']=round(time.monotonic()-inicio,1)
        if len(vistos)==2: break
        time.sleep(5)
    if len(vistos)!=2: raise AssertionError('As duas plataformas não confirmaram a latência.')
    arquivo=ROOT/'evidencias'/'ensaio-integrado.json'
    dados=json.loads(arquivo.read_text(encoding='utf-8'))
    for resultado in dados['resultados']:
        if resultado['cenario']=='API lenta 800 ms':
            resultado['detectado_em_segundos']=vistos
            resultado['observacao']='Confirmação após 35 s de janela limpa; não é medida exata do primeiro sinal.'
    arquivo.write_text(json.dumps(dados,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('API lenta confirmada após janela limpa:',json.dumps(vistos),flush=True)
finally:
    caos(0)
