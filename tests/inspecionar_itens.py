"""Lista itens de diagnóstico da loja sem imprimir dados de autenticação."""
import json
from pathlib import Path
from urllib.request import Request, urlopen

URL='http://127.0.0.1:8080/api_jsonrpc.php'
token=None
def chamar(method, params):
    headers={'Content-Type':'application/json-rpc'}
    if token:
        headers['Authorization']='Bearer '+token
    req=Request(URL,json.dumps({'jsonrpc':'2.0','method':method,'params':params,'id':1}).encode(),headers)
    with urlopen(req,timeout=10) as response:
        result=json.load(response)
    if 'error' in result:
        raise RuntimeError('Falha ao consultar Zabbix: '+method)
    return result['result']
senha=(Path(__file__).resolve().parents[1]/'.zabbix-admin-password').read_text(encoding='utf-8').strip()
token=chamar('user.login',{'username':'Admin','password':senha})
hosts=chamar('host.get',{'filter':{'host':['web','r-filial','db']},'output':['hostid','host']})
for host in hosts:
    itens=chamar('item.get',{'hostids':[host['hostid']],'webitems':True,'output':['name','key_','lastvalue','lastclock'],'search':{'key_':['web.test.time','web.test.fail','net.dns','net.tcp.service','icmpping']},'searchByAny':True})
    print(host['host'],json.dumps(itens,ensure_ascii=False))
