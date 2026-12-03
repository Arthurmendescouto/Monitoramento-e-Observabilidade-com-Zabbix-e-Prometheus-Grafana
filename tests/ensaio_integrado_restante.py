"""Ensaia seis falhas nas duas plataformas, com restauração e resultados reais.

Executar com o laboratório saudável. Os testes enviam alertas aos canais reais.
O teste da WAN desligada é coberto por ensaio_wan_integrado.py.
"""
import json
import os
import signal
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

RAIZ=Path(__file__).resolve().parents[1]
os.environ.setdefault('DOCKER_HOST','unix:///var/run/docker.sock')
if os.environ['DOCKER_HOST'].startswith('unix://'):
    os.environ.setdefault('LAB_DOCKER_SOCKET',os.environ['DOCKER_HOST'][7:])
if (RAIZ/'configs/alertmanager/local/email.yml').exists():
    os.environ.setdefault('ALERTMANAGER_CONFIG','local/email.yml')
token=None

def interromper(signum, frame):
    raise KeyboardInterrupt('Interrompido; restaurando cenário')
signal.signal(signal.SIGTERM,interromper)

def cmd(*args, check=True, timeout=20):
    return subprocess.run(args,cwd=RAIZ,capture_output=True,text=True,check=check,timeout=timeout)
def no(nome,*args,check=True):
    return cmd('docker','exec','clab-cafeplanalto-'+nome,*args,check=check)
def api(method,params):
    headers={'Content-Type':'application/json-rpc'}
    if token: headers['Authorization']='Bearer '+token
    req=Request('http://127.0.0.1:8080/api_jsonrpc.php',json.dumps({'jsonrpc':'2.0','method':method,'params':params,'id':1}).encode(),headers)
    with urlopen(req,timeout=10) as resp: data=json.load(resp)
    if 'error' in data: raise RuntimeError('Falha de API do Zabbix em '+method)
    return data['result']
def prom(expr):
    with urlopen('http://127.0.0.1:9090/api/v1/query?'+urlencode({'query':expr}),timeout=10) as resp:
        return [float(x['value'][1]) for x in json.load(resp)['data']['result']]
def trigger(nome):
    result=api('trigger.get',{'filter':{'description':nome},'output':['value']})
    return len(result)==1 and result[0]['value']=='1'
def item(host,chave):
    hs=api('host.get',{'filter':{'host':host},'output':['hostid']})
    values=api('item.get',{'hostids':[hs[0]['hostid']],'webitems':True,'filter':{'key_':chave},'output':['lastvalue','lastclock']})
    return values[0] if len(values)==1 else {}
def amostra_nova(host,chave,inicio,limite):
    x=item(host,chave)
    return bool(x) and int(x.get('lastclock',0))>=inicio and float(x.get('lastvalue',0))>limite
def amostra_igual(host,chave,inicio,valor):
    x=item(host,chave)
    return bool(x) and int(x.get('lastclock',0))>=inicio and float(x.get('lastvalue',-1))==valor
def caos(latencia=0,erros=0):
    return no('cliente-carga','curl','--noproxy','*','-fsS','--max-time','10','-H','Content-Type: application/json','-d',json.dumps({'latencia_ms':latencia,'taxa_erro':erros}),'http://172.20.10.21:8000/admin/caos')
def recriar_no(nome):
    cmd('docker','rm','-f','clab-cafeplanalto-'+nome,timeout=30)
    cmd('containerlab','deploy','-t','cafeplanalto.clab.yml',timeout=120)
def snmp_eth1_matriz():
    args=['snmpwalk','-v2c','-c','cafeplanalto-lab','-m','','-On','10.0.0.1','.1.3.6.1.2.1.31.1.1.1.1']
    linhas=no('zabbix-server',*args).stdout.splitlines()
    linha=next((l for l in linhas if l.rstrip().endswith('"eth1"')),None)
    if not linha: return None
    indice=linha.split(' = ',1)[0].rsplit('.',1)[1]
    out=no('zabbix-server','snmpget','-v2c','-c','cafeplanalto-lab','-m','','-On','10.0.0.1','.1.3.6.1.2.1.2.2.1.8.'+indice).stdout
    return out.strip().endswith('INTEGER: 1')
def run(nome,aplicar,restaurar,verificar,timeout=180):
    inicio=time.monotonic(); epoch=int(time.time()); observados={}; erro=None
    print('INÍCIO '+nome,flush=True)
    try:
        aplicar()
        while time.monotonic()-inicio<timeout:
            novos=verificar(epoch)
            for k,v in novos.items():
                if v and k not in observados:
                    observados[k]=round(time.monotonic()-inicio,1)
                    print('  '+k+' detectado',flush=True)
            if all(k in observados for k in ('prometheus','zabbix')): break
            time.sleep(5)
    except Exception as exc:
        erro=type(exc).__name__+': '+str(exc)[:200]
    finally:
        try: restaurar()
        except Exception as exc:
            raise RuntimeError('Falha ao restaurar '+nome+'; intervenção necessária') from exc
    prazo=time.monotonic()+150
    while time.monotonic()<prazo:
        try:
            if prom('probe_success{job="sonda-http"}')==[1.0] and prom('up{job="blackbox-exporter"}')==[1.0]: break
        except Exception: pass
        time.sleep(5)
    else: raise RuntimeError('Loja ou sonda não recuperou após '+nome)
    resultado={'cenario':nome,'detectado_em_segundos':observados,'erro':erro,'recuperacao_sonda':True}
    print('RESULTADO '+json.dumps(resultado,ensure_ascii=False),flush=True)
    return resultado

senha=(RAIZ/'.zabbix-admin-password').read_text(encoding='utf-8').strip()
token=api('user.login',{'username':'Admin','password':senha})
if prom('probe_success{job="sonda-http"}')!=[1.0]: raise SystemExit('Loja indisponível no início; testes não iniciados.')
resultados=[]
try:
    resultados.append(run('Rota estática removida',lambda:no('r-matriz','ip','route','del','172.20.20.0/24'),lambda:no('r-matriz','ip','route','replace','172.20.20.0/24','via','10.0.0.2','dev','eth1'),lambda t:{'prometheus':prom('up{job="blackbox-exporter"}')==[0.0],'zabbix':amostra_igual('cliente-carga','icmpping',t,0) and snmp_eth1_matriz() is True}))
    resultados.append(run('Latência e perda na WAN',lambda:no('r-filial','tc','qdisc','add','dev','eth1','root','netem','delay','300ms','loss','5%'),lambda:no('r-filial','tc','qdisc','del','dev','eth1','root',check=False),lambda t:{'prometheus':any(v>0.3 for v in prom('probe_duration_seconds{job="sonda-http"}')),'zabbix':amostra_nova('r-filial','icmppingsec',t,0.1)}))
    resultados.append(run('Banco de dados parado',lambda:cmd('docker','stop','clab-cafeplanalto-db'),lambda:recriar_no('db'),lambda t:{'prometheus':prom('probe_success{job="sonda-http"}')==[0.0],'zabbix':trigger('PostgreSQL: porta do serviço indisponível')}))
    resultados.append(run('API lenta 800 ms',lambda:caos(latencia=800),lambda:caos(),lambda t:{'prometheus':any(v>0.3 for v in prom('histogram_quantile(0.95,sum by(le)(rate(http_request_duration_seconds_bucket{rota=~"/produtos|/pedidos"}[30s])))')) and bool(prom('ALERTS{alertname="LatenciaAltaApi",alertstate="firing"}')),'zabbix':amostra_nova('web','web.test.time[Loja: catálogo e pedido,Consultar catálogo,resp]',t,0.7)},timeout=220))
    resultados.append(run('API com 20% de erros',lambda:caos(erros=0.2),lambda:caos(),lambda t:{'prometheus':any(v>0 for v in prom('sum(rate(http_requests_total{status=~"5..",rota=~"/produtos|/pedidos"}[30s]))')),'zabbix':amostra_nova('web','web.test.fail[Loja: catálogo e pedido]',t,0)},timeout=260))
    resultados.append(run('DNS parado',lambda:cmd('docker','stop','clab-cafeplanalto-dns'),lambda:recriar_no('dns'),lambda t:{'prometheus':prom('probe_success{job="sonda-dns"}')==[0.0],'zabbix':trigger('DNS: falha ao resolver o nome da loja')}))
finally:
    arquivo=Path(os.environ.get('EVIDENCIA_ENSAIO', RAIZ/'evidencias'/'ensaio-integrado.json'))
    arquivo.parent.mkdir(parents=True,exist_ok=True)
    saida={'data_utc':datetime.now(timezone.utc).isoformat(),'resultados':resultados}
    arquivo.write_text(json.dumps(saida,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Evidências salvas em {arquivo}',flush=True)

if any(r['erro'] or not {'prometheus','zabbix'} <= r['detectado_em_segundos'].keys() for r in resultados):
    raise SystemExit('Pelo menos um cenário ficou sem confirmação nas duas plataformas.')
