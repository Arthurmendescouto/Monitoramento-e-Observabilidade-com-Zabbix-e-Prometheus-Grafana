"""Cria configuração local de e-mail sem gravar a senha no repositório."""
import getpass
import json
import os
import re
from pathlib import Path

diretorio = Path(__file__).resolve().parent / 'local'
diretorio.mkdir(mode=0o700, exist_ok=True)
print('Configure SMTP para o Alertmanager. A senha não será exibida nem incluída no Git.')
host = input('Servidor SMTP com porta (ex.: smtp.gmail.com:587): ').strip()
remetente = input('E-mail remetente: ').strip()
destinatario = input('E-mail destinatário: ').strip()
usuario = input('Usuário SMTP (normalmente o e-mail remetente): ').strip()
if not all((host, remetente, destinatario, usuario)):
    raise SystemExit('Preencha todos os campos.')
if any(not x.isascii() or any(c.isspace() for c in x) for x in (host, remetente, destinatario, usuario)):
    raise SystemExit('Servidor e endereços devem conter apenas caracteres ASCII, sem espaços. Digite os dados novamente.')
if not re.fullmatch(r'[^:@]+:[0-9]{1,5}', host) or not all(re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', x) for x in (remetente, destinatario)):
    raise SystemExit('Verifique o servidor com porta e os endereços de e-mail e tente novamente.')
senha = getpass.getpass('Senha SMTP ou senha de aplicativo: ')
if not senha:
    raise SystemExit('A senha SMTP não pode ficar vazia.')

def escrever_privado(caminho, conteudo):
    fd = os.open(caminho, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as arquivo:
        arquivo.write(conteudo)

escrever_privado(diretorio / 'senha-smtp', senha)
config = f'''global:
  resolve_timeout: 2m
route:
  receiver: email
  group_by: [alertname, ambiente]
  group_wait: 10s
  group_interval: 1m
  repeat_interval: 1h
receivers:
  - name: email
    email_configs:
      - to: {json.dumps(destinatario)}
        from: {json.dumps(remetente)}
        smarthost: {json.dumps(host)}
        auth_username: {json.dumps(usuario)}
        auth_password_file: /etc/alertmanager/local/senha-smtp
        require_tls: true
        send_resolved: true
'''
escrever_privado(diretorio / 'email.yml', config)
print('Arquivos criados em configs/alertmanager/local/. Ative com ALERTMANAGER_CONFIG=local/email.yml ao subir o laboratório.')
