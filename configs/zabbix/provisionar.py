"""Prepara o Zabbix e cadastra os alvos de rede do laboratório."""

import argparse
import json
import os
from pathlib import Path
from secrets import token_urlsafe
from time import monotonic, sleep
from urllib.request import Request, urlopen


RAIZ = Path(__file__).resolve().parents[2]
SENHA_ADMIN = RAIZ / ".zabbix-admin-password"
GRUPO = "Café Planalto"
COMUNIDADE = "{$SNMP_COMMUNITY}"
MODELO_SNMP = "Network Generic Device by SNMP"
MODELO_ICMP = "ICMP Ping"
MODELO_LINUX = "Linux by Zabbix agent"
MODELO_NGINX = "Nginx by Zabbix agent"
MODELO_POSTGRES = "PostgreSQL by Zabbix agent 2"
ARQUIVOS_MODELOS = {
    MODELO_SNMP: "rede-snmp.yaml",
    MODELO_ICMP: "icmp.yaml",
    MODELO_LINUX: "linux-agent.yaml",
    MODELO_NGINX: "nginx-agent.yaml",
    MODELO_POSTGRES: "postgres-agent2.yaml",
}
ALVOS = {
    "r-matriz": ("10.0.0.1", (MODELO_SNMP,)),
    "r-filial": ("10.0.0.2", (MODELO_SNMP,)),
    "cliente-carga": ("172.20.20.20", (MODELO_ICMP,)),
    "dns": ("172.20.10.10", (MODELO_LINUX,)),
    "web": ("172.20.10.20", (MODELO_ICMP, MODELO_LINUX, MODELO_NGINX)),
    "api": ("172.20.10.21", (MODELO_LINUX,)),
    "db": ("172.20.10.22", (MODELO_LINUX, MODELO_POSTGRES)),
}
MACROS_SNMP = {
    COMUNIDADE: "cafeplanalto-lab",
    "{$NET.IF.IFNAME.NOT_MATCHES}": "^(lo|eth0)$",
    '{$IFCONTROL:"eth1"}': "0",
}
NOME_CENARIO = "Loja: catálogo e pedido"
MACROS_SERVICOS = {
    "web": {"{$NGINX.STUB_STATUS.HOST}": "127.0.0.1"},
    "db": {
        "{$PG.CONNSTRING.AGENT2}": "unix:/var/run/postgresql/.s.PGSQL.5432",
        "{$PG.USER}": "zbx_monitor",
        "{$PG.PASSWORD}": "",
        "{$PG.DATABASE}": "postgres",
    },
}


def criar_segredo(caminho, conteudo):
    try:
        with open(caminho, "x", encoding="utf-8", opener=abrir_privado) as arquivo:
            arquivo.write(conteudo)
    except FileExistsError:
        pass


def abrir_privado(caminho, flags):
    return os.open(caminho, flags, 0o600)


def preparar():
    # Uma instalação nova precisa subir com um só comando; nunca alterar credenciais existentes.
    criar_segredo(
        RAIZ / ".env",
        f"POSTGRES_DB=cafeplanalto\nPOSTGRES_USER=loja\nPOSTGRES_PASSWORD={token_urlsafe(24)}\n",
    )
    criar_segredo(
        RAIZ / ".env.zabbix",
        f"POSTGRES_DB=zabbix\nPOSTGRES_USER=zabbix\nPOSTGRES_PASSWORD={token_urlsafe(24)}\n",
    )
    criar_segredo(SENHA_ADMIN, token_urlsafe(18) + "\n")


class ErroApi(Exception):
    pass


class Zabbix:
    def __init__(self, url):
        self.url = url
        self.token = None

    def chamar(self, metodo, parametros, *, timeout=60):
        dados = json.dumps(
            {"jsonrpc": "2.0", "method": metodo, "params": parametros, "id": 1}
        ).encode()
        cabecalhos = {"Content-Type": "application/json-rpc"}
        if self.token:
            cabecalhos["Authorization"] = f"Bearer {self.token}"
        pedido = Request(self.url, data=dados, headers=cabecalhos)
        try:
            with urlopen(pedido, timeout=timeout) as resposta:
                retorno = json.load(resposta)
        except (OSError, ValueError) as erro:
            raise ErroApi(f"{metodo}: {erro}") from erro
        if "error" in retorno:
            erro = retorno["error"]
            raise ErroApi(f"{metodo}: {erro.get('data', erro['message'])}")
        return retorno["result"]

    def aguardar(self):
        inicio = monotonic()
        proximo_aviso = inicio + 20
        print("Aguardando a API do Zabbix e a inicialização do banco...", flush=True)
        while True:
            try:
                return self.chamar("apiinfo.version", {}, timeout=6)
            except ErroApi as erro:
                agora = monotonic()
                if agora >= inicio + 300:
                    raise RuntimeError(f"A API do Zabbix não ficou pronta: {erro}") from erro
                if agora >= proximo_aviso:
                    print(f"Zabbix ainda inicializando ({int(agora - inicio)} s).", flush=True)
                    proximo_aviso = agora + 20
                sleep(3)

    def autenticar(self, senha):
        try:
            self.token = self.chamar("user.login", {"username": "Admin", "password": senha})
        except ErroApi:
            self.token = self.chamar("user.login", {"username": "Admin", "password": "zabbix"})
            admin = self.chamar("user.get", {"output": ["userid"], "filter": {"username": "Admin"}})
            self.chamar("user.update", {
                "userid": admin[0]["userid"], "passwd": senha, "current_passwd": "zabbix",
            })
            self.token = None
            self.token = self.chamar("user.login", {"username": "Admin", "password": senha})


def cadastrar_alvos(api):
    grupos = api.chamar("hostgroup.get", {"output": ["groupid"], "filter": {"name": GRUPO}})
    if grupos:
        grupo = grupos[0]["groupid"]
    else:
        grupo = api.chamar("hostgroup.create", {"name": GRUPO})["groupids"][0]

    modelos = api.chamar(
        "template.get",
        {"output": ["templateid", "host"], "filter": {"host": list(ARQUIVOS_MODELOS)}},
    )
    ids_modelos = {modelo["host"]: modelo["templateid"] for modelo in modelos}
    if faltantes := ARQUIVOS_MODELOS.keys() - ids_modelos.keys():
        raise ErroApi("Templates oficiais ausentes: " + ", ".join(sorted(faltantes)))

    hosts = api.chamar("host.get", {
        "output": ["host", "hostid"],
        "selectParentTemplates": ["templateid"],
        "selectMacros": ["macro"],
        "filter": {"host": list(ALVOS)},
    })
    existentes = {host["host"]: host for host in hosts}
    ids_hosts = {}
    for nome, (ip, nomes_modelos) in ALVOS.items():
        snmp = MODELO_SNMP in nomes_modelos
        macros = MACROS_SNMP if snmp else MACROS_SERVICOS.get(nome, {})
        templates = [{"templateid": ids_modelos[modelo]} for modelo in nomes_modelos]
        if nome in existentes:
            atual = existentes[nome]
            ids_hosts[nome] = atual["hostid"]
            vincular_modelos_e_macros(api, atual, templates, macros)
            continue
        print(f"Cadastrando {nome} no Zabbix...", flush=True)
        interface = {"type": 2 if snmp else 1, "main": 1, "useip": 1,
                     "ip": ip, "dns": "", "port": "161" if snmp else "10050"}
        host = {"host": nome, "interfaces": [interface], "groups": [{"groupid": grupo}],
                "templates": templates,
                "macros": [{"macro": chave, "value": valor} for chave, valor in macros.items()]}
        if snmp:
            interface["details"] = {"version": 2, "bulk": 1, "community": COMUNIDADE}
        ids_hosts[nome] = api.chamar("host.create", host)["hostids"][0]
    return ids_hosts, ids_modelos, grupo


def vincular_modelos_e_macros(api, host, templates, macros):
    existentes = {item["templateid"] for item in host["parentTemplates"]}
    faltantes = [item for item in templates if item["templateid"] not in existentes]
    if faltantes:
        vinculados = [{"templateid": templateid} for templateid in sorted(existentes)]
        api.chamar("host.update", {
            "hostid": host["hostid"], "templates": vinculados + faltantes,
        })
    macros_existentes = {item["macro"] for item in host["macros"]}
    for chave, valor in macros.items():
        if chave not in macros_existentes:
            api.chamar("usermacro.create", {"hostid": host["hostid"], "macro": chave, "value": valor})


def cadastrar_cenario(api, host):
    nome = NOME_CENARIO
    cenarios = api.chamar("httptest.get", {"hostids": [host], "filter": {"name": nome}})
    if cenarios:
        return
    loja = "http://loja.cafeplanalto.lab"
    api.chamar("httptest.create", {
        "hostid": host, "name": nome, "delay": "1m",
        "steps": [
            {
                "name": "Consultar catálogo", "no": 1, "url": f"{loja}/produtos",
                "status_codes": "200", "required": "preco_centavos",
            },
            {
                "name": "Criar pedido", "no": 2, "url": f"{loja}/pedidos",
                "status_codes": "201", "required": "total_centavos",
                "headers": [{"name": "Content-Type", "value": "application/json"}],
                "posts": '{"produto_id":1,"quantidade":1}',
            },
        ],
    })


def cadastrar_item(api, hostid, nome, chave, tipo, intervalo, **opcoes):
    item = {"name": nome, "key_": chave, "type": tipo, "value_type": 3,
            "delay": intervalo, **opcoes}
    existentes = api.chamar("item.get", {
        "hostids": [hostid], "filter": {"key_": chave}, "output": ["itemid", *item],
    })
    if not existentes:
        api.chamar("item.create", {"hostid": hostid, **item})
    elif any(str(valor) != str(existentes[0][campo]) for campo, valor in item.items()):
        api.chamar("item.update", {"itemid": existentes[0]["itemid"], **item})


def cadastrar_trigger(api, hostid, nome, expressao, prioridade, dependencias=()):
    pais = [{"triggerid": pai} for pai in dependencias]
    existentes = api.chamar("trigger.get", {
        "hostids": [hostid], "filter": {"description": nome},
        "output": ["triggerid", "expression", "priority"],
        "expandExpression": True, "selectDependencies": ["triggerid"],
    })
    trigger = {"description": nome, "expression": expressao, "priority": prioridade}
    if pais:
        trigger["dependencies"] = pais
    if not existentes:
        return api.chamar("trigger.create", trigger)["triggerids"][0]
    atual = existentes[0]
    if (atual["expression"] != expressao or int(atual["priority"]) != prioridade
            or {pai["triggerid"] for pai in atual["dependencies"]} != set(dependencias)):
        api.chamar("trigger.update", {
            **trigger, "triggerid": atual["triggerid"], "dependencies": pais,
        })
    return atual["triggerid"]


def depender_da_wan(api, hostid, nomes, wan):
    triggers = api.chamar("trigger.get", {
        "hostids": [hostid], "filter": {"description": nomes},
        "output": ["triggerid"], "selectDependencies": ["triggerid"],
    })
    for trigger in triggers:
        pais = {pai["triggerid"] for pai in trigger["dependencies"]}
        if wan not in pais:
            api.chamar("trigger.update", {
                "triggerid": trigger["triggerid"],
                "dependencies": [{"triggerid": pai} for pai in sorted(pais | {wan})],
            })


def cadastrar_alertas(api, hosts):
    # As verificações simples partem do Zabbix, mesmo que o serviço e seu agente parem juntos.
    ping_wan = f"icmpping[{ALVOS['r-filial'][0]}]"
    tcp_postgres = f"net.tcp.service[tcp,{ALVOS['db'][0]},5432]"
    dns_loja = f"net.dns[{ALVOS['dns'][0]},loja.cafeplanalto.lab,A,1,2,udp]"
    cadastrar_item(api, hosts["r-filial"], "WAN: ping do roteador da filial", ping_wan, 3, "15s")
    cadastrar_item(api, hosts["db"], "PostgreSQL: porta TCP 5432", tcp_postgres, 3, "20s")
    interface = api.chamar("hostinterface.get", {
        "hostids": [hosts["web"]], "filter": {"type": 1, "main": 1}, "output": ["interfaceid"],
    })[0]
    cadastrar_item(api, hosts["web"], "DNS: resolução da loja", dns_loja, 0, "20s", **interface)

    wan = cadastrar_trigger(
        api, hosts["r-filial"], "WAN: roteador da filial inacessível",
        f"count(/r-filial/{ping_wan},#2)=2 and max(/r-filial/{ping_wan},#2)=0", 4,
    )
    depender_da_wan(api, hosts["r-filial"], [
        "Network Generic Device: Unavailable by ICMP ping",
        "Network Generic Device: High ICMP ping loss",
        "Network Generic Device: No SNMP data collection",
    ], wan)
    depender_da_wan(api, hosts["cliente-carga"], [
        "ICMP Ping: Unavailable by ICMP ping",
        "ICMP Ping: High ICMP ping loss",
    ], wan)

    banco = cadastrar_trigger(
        api, hosts["db"], "PostgreSQL: porta do serviço indisponível",
        f"count(/db/{tcp_postgres},#2)=2 and max(/db/{tcp_postgres},#2)=0", 4,
    )
    dns = cadastrar_trigger(
        api, hosts["web"], "DNS: falha ao resolver o nome da loja",
        f"count(/web/{dns_loja},#2)=2 and max(/web/{dns_loja},#2)=0", 3,
    )
    falha_web = f"web.test.fail[{NOME_CENARIO}]"
    cadastrar_trigger(
        api, hosts["web"], "Loja: catálogo ou pedido indisponível",
        f"last(/web/{falha_web})>0", 4, (banco, dns),
    )
    return wan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("acao", choices=("preparar", "configurar", "exportar"))
    parser.add_argument("--url", default="http://127.0.0.1:8080/api_jsonrpc.php")
    parser.add_argument("--senha", type=Path, default=SENHA_ADMIN)
    args = parser.parse_args()
    if args.acao == "preparar":
        preparar()
        return

    api = Zabbix(args.url)
    versao = api.aguardar()
    print(f"API do Zabbix {versao} disponível. Configurando o acesso de Admin...", flush=True)
    api.autenticar(args.senha.read_text(encoding="utf-8").strip())
    try:
        from notificacoes import configurar_notificacoes
        from visualizacao import configurar_visualizacao

        hosts, modelos, grupo = cadastrar_alvos(api)
        cadastrar_cenario(api, hosts["web"])
        wan = cadastrar_alertas(api, hosts)
        configurar_visualizacao(api, hosts, {nome: dados[0] for nome, dados in ALVOS.items()}, grupo, wan)
        configurar_notificacoes(api, grupo)
        if args.acao == "exportar":
            destino = RAIZ / "configs/zabbix/templates"
            destino.mkdir(parents=True, exist_ok=True)
            for nome, arquivo in ARQUIVOS_MODELOS.items():
                exportacao = api.chamar("configuration.export", {
                    "format": "yaml", "options": {"templates": [modelos[nome]]},
                })
                (destino / arquivo).write_text(exportacao, encoding="utf-8", newline="\n")
    finally:
        api.chamar("user.logout", [])
    print(f"Zabbix {versao}: {len(hosts)} alvos cadastrados, cenário web e alertas preparados.")
    print("Mapa de rede e painel de infraestrutura preparados.")
    print("Canal de e-mail e ação de notificação preparados.")


if __name__ == "__main__":
    try:
        main()
    except (ErroApi, OSError, RuntimeError) as erro:
        raise SystemExit(str(erro)) from erro
