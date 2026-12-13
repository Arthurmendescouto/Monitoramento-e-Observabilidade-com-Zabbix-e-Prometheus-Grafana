"""Ativa, sob solicitação da dupla, o mesmo SMTP local usado pelo Alertmanager.

Não imprime endereços ou credenciais e não grava segredos no Git. Os parâmetros
são enviados exclusivamente à API local do Zabbix. É necessário manter os arquivos
locais do Alertmanager e o volume do banco do Zabbix protegidos.
"""
import json
from pathlib import Path
from urllib.request import Request, urlopen

RAIZ = Path(__file__).resolve().parents[2]
LOCAL = RAIZ / 'configs' / 'alertmanager' / 'local'
campos = {}
for linha in (LOCAL / 'email.yml').read_text(encoding='utf-8').splitlines():
    linha = linha.strip().removeprefix('- ')
    if ': ' in linha:
        chave, valor = linha.split(': ', 1)
        if chave in ('to', 'from', 'smarthost', 'auth_username'):
            campos[chave] = json.loads(valor)
if set(campos) != {'to', 'from', 'smarthost', 'auth_username'}:
    raise SystemExit('A configuração SMTP local está incompleta.')
servidor, porta = campos['smarthost'].rsplit(':', 1)
if porta != '587':
    raise SystemExit('Este procedimento exige SMTP STARTTLS na porta 587; configure manualmente para outras portas.')
senha_smtp = (LOCAL / 'senha-smtp').read_text(encoding='utf-8').strip()
senha_admin = (RAIZ / '.zabbix-admin-password').read_text(encoding='utf-8').strip()


def chamar(metodo, params, token=None):
    headers = {'Content-Type': 'application/json-rpc'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    request = Request('http://127.0.0.1:8080/api_jsonrpc.php',
                      json.dumps({'jsonrpc':'2.0','method':metodo,'params':params,'id':1}).encode(), headers)
    with urlopen(request, timeout=20) as response:
        result = json.load(response)
    if 'error' in result:
        raise RuntimeError(f'A operação local {metodo} foi recusada; nenhuma credencial será mostrada.')
    return result['result']


token = chamar('user.login', {'username':'Admin', 'password':senha_admin})
midias = chamar('mediatype.get', {'filter':{'name':'E-mail Café Planalto'}, 'output':['mediatypeid']}, token)
acoes = chamar('action.get', {'filter':{'name':'Café Planalto - problemas por e-mail'}, 'output':['actionid']}, token)
usuarios = chamar('user.get', {'filter':{'username':'Admin'}, 'output':['userid'], 'selectMedias':'extend'}, token)
if len(midias) != 1 or len(acoes) != 1 or len(usuarios) != 1:
    raise SystemExit('Execute make configurar-zabbix antes de ativar o e-mail.')
usuario = usuarios[0]
midia = midias[0]['mediatypeid']
chamar('mediatype.update', {'mediatypeid':midia, 'status':0, 'provider':0,
    'smtp_server':servidor, 'smtp_port':int(porta), 'smtp_email':campos['from'],
    'smtp_security':1, 'smtp_verify_peer':1, 'smtp_verify_host':1,
    'smtp_authentication':1, 'username':campos['auth_username'], 'passwd':senha_smtp}, token)
midias_usuario = [
    item for item in usuario.get('medias', []) if item.get('mediatypeid') != midia
]
midias_usuario.append({
    'mediatypeid':midia, 'sendto':[campos['to']], 'active':0, 'severity':63,
    'period':'1-7,00:00-24:00'})
chamar('user.update', {'userid':usuario['userid'], 'medias':midias_usuario}, token)
chamar('action.update', {'actionid':acoes[0]['actionid'], 'status':0}, token)
print('Canal e destinatário locais do Zabbix habilitados. Verifique a entrega real com um alerta.')
