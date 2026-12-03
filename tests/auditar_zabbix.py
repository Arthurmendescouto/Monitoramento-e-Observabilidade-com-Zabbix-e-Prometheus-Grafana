"""Audita o Zabbix sem imprimir endereços, senhas ou tokens."""
import json
from pathlib import Path
from urllib.request import Request, urlopen

URL = 'http://127.0.0.1:8080/api_jsonrpc.php'


def chamar(metodo, parametros, token=None):
    cabecalhos = {'Content-Type': 'application/json-rpc'}
    if token:
        cabecalhos['Authorization'] = f'Bearer {token}'
    corpo = json.dumps({'jsonrpc':'2.0', 'method':metodo, 'params':parametros, 'id':1}).encode()
    with urlopen(Request(URL, corpo, cabecalhos), timeout=20) as resposta:
        dados = json.load(resposta)
    if 'error' in dados:
        raise RuntimeError(f'Falha na consulta {metodo}; verifique a API e o acesso local.')
    return dados['result']


senha = (Path(__file__).resolve().parents[1] / '.zabbix-admin-password').read_text(encoding='utf-8').strip()
token = chamar('user.login', {'username':'Admin', 'password':senha})
midias = chamar('mediatype.get', {'filter':{'name':'E-mail Café Planalto'}, 'output':['mediatypeid','status']}, token)
acoes = chamar('action.get', {'filter':{'name':'Café Planalto - problemas por e-mail'}, 'output':['actionid', 'status']}, token)
usuarios = chamar('user.get', {'filter':{'username':'Admin'}, 'output':['userid'], 'selectMedias':['mediatypeid','active']}, token)
midia = midias[0] if midias else {}
print('Canal cadastrado:', bool(midias))
print('Canal habilitado:', midia.get('status') == '0')
print('Ação habilitada:', bool(acoes) and acoes[0].get('status') == '0')
print('Destinatário habilitado:', any(x.get('mediatypeid') == midia.get('mediatypeid') and x.get('active') == '0' for x in usuarios[0].get('medias', [])) if usuarios else False)
print('Quantidade de canais já associados ao usuário:', len(usuarios[0].get('medias', [])) if usuarios else 0)
triggers = chamar('trigger.get', {'filter':{'description':'WAN: roteador da filial inacessível'},'output':['triggerid','value']}, token)
print('Trigger de WAN em problema:', bool(triggers) and triggers[0].get('value') == '1')
if triggers:
    eventos = chamar('event.get', {'objectids':[triggers[0]['triggerid']], 'output':['eventid'], 'filter':{'value':'1'}, 'sortfield':'clock', 'sortorder':'DESC', 'limit':5}, token)
    if eventos:
        avisos = chamar('alert.get', {'eventids':[e['eventid'] for e in eventos], 'output':['status','error'], 'sortfield':'clock', 'sortorder':'DESC', 'limit':10}, token)
        print('Notificações recentes da WAN:', {'enviadas':sum(a['status'] == '1' for a in avisos), 'pendentes':sum(a['status'] == '0' for a in avisos), 'falhas':sum(a['status'] == '2' for a in avisos)})
        recentes = chamar('alert.get', {'eventids':[eventos[0]['eventid']], 'output':['status'], 'sortfield':'clock', 'sortorder':'DESC'}, token)
        print('Último evento WAN: e-mail enviado:', any(a['status'] == '1' for a in recentes))
        erros = ' '.join(a.get('error','') for a in avisos).lower()
        categorias = ['certificate', 'authentication', 'password', 'dns', 'resolve', 'connect', 'timeout', 'smtp', 'tls', 'file']
        print('Categorias de erro:', [categoria for categoria in categorias if categoria in erros])
if acoes:
    for tipo in ('Problema', 'Resolvido'):
        avisos = chamar('alert.get', {'actionids': [acoes[0]['actionid']],
            'search': {'subject': f'{tipo}: WAN:'}, 'output': ['status'],
            'sortfield': 'alertid', 'sortorder': 'DESC', 'limit': 1}, token)
        print(f'Último aviso WAN ({tipo}) registrado como enviado:',
              bool(avisos) and avisos[0]['status'] == '1')
chamar('user.logout', [], token)
