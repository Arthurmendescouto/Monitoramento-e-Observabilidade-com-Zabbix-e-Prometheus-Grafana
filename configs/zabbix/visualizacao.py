"""Cria o mapa e o painel de infraestrutura no Zabbix."""

NOME_MAPA = "Rede Café Planalto"
NOME_PAINEL = "Infraestrutura Café Planalto"
NOME_GRAFICO = "WAN: tráfego na matriz"

# Os switches e a infraestrutura de gerência aparecem como elementos de topologia.
# Os sete hosts cadastrados usam o estado dos seus triggers.
ELEMENTOS = {
    "r-matriz": ("Router", 218, 85, ""),
    "r-filial": ("Router", 915, 85, ""),
    "servicos": ("Switch", 165, 245, "LAN Serviços\n172.20.10.0/24"),
    "gerencia": ("Switch", 565, 245, "LAN Gerência\n172.20.99.0/24"),
    "filial": ("Switch", 915, 245, "LAN Filial\n172.20.20.0/24"),
    "dns": ("Server", 40, 388, ""),
    "web": ("Server", 145, 388, ""),
    "api": ("Server", 250, 388, ""),
    "db": ("Server", 355, 388, ""),
    "zabbix-server": ("Server", 464, 388, "zabbix-server\n172.20.99.10"),
    "zabbix-web": ("Server", 586, 388, "zabbix-web\n172.20.99.11"),
    "zabbix-db": ("Server", 710, 388, "zabbix-db\n172.20.99.12"),
    "prometheus": ("Server", 810, 388, "prometheus\n172.20.99.20"),
    "cliente-carga": ("Workstation", 915, 388, ""),
}
ENLACES = (
    ("servicos", "dns"), ("servicos", "web"), ("servicos", "api"), ("servicos", "db"),
    ("gerencia", "zabbix-server"), ("gerencia", "zabbix-web"), ("gerencia", "zabbix-db"),
    ("gerencia", "prometheus"),
    ("filial", "cliente-carga"),
)
ENLACES_MEDIDOS = (
    ("wan", "WAN matriz–filial", "r-matriz", "r-filial", "eth1"),
    ("servicos", "Serviços", "r-matriz", "servicos", "eth2"),
    ("gerencia", "Gerência", "r-matriz", "gerencia", "eth3"),
    ("filial", "Filial", "r-filial", "filial", "eth2"),
)
DIRECOES = (
    ("in", "entrada", 6, "1976D2"),
    ("out", "saída", 10, "00897B"),
)


def criar_medicoes(api, host, segmento, nome, porta):
    interface = api.chamar("hostinterface.get", {
        "hostids": [host], "filter": {"type": 2, "main": 1}, "output": ["interfaceid"],
    })[0]["interfaceid"]
    chaves = [f"cp.{segmento}.bits.{direcao}" for direcao, _, _, _ in DIRECOES]
    itens = api.chamar("item.get", {
        "hostids": [host], "filter": {"key_": chaves},
        "output": ["itemid", "key_"],
    })
    ids = {item["key_"]: item["itemid"] for item in itens}
    for chave, (_, sentido, contador, _) in zip(chaves, DIRECOES):
        if chave in ids:
            continue
        # Procura a interface por nome. O índice SNMP muda ao recriar o roteador.
        tabela = ".1.3.6.1.2.1.31.1.1.1"
        oid = f'{tabela}.{contador}["index","{tabela}.1","{porta}"]'
        ids[chave] = api.chamar("item.create", {
            "hostid": host, "interfaceid": interface, "name": f"{nome}: {sentido}", "key_": chave,
            "type": 20, "snmp_oid": oid, "value_type": 0, "units": "bps", "delay": "20s",
            "preprocessing": [
                {"type": 10, "params": "", "error_handler": 0, "error_handler_params": ""},
                {"type": 1, "params": "8", "error_handler": 0, "error_handler_params": ""},
            ],
        })["itemids"][0]
    return ids


def criar_mapa(api, hosts, enderecos, trigger_wan):
    existente = api.chamar("map.get", {
        "filter": {"name": NOME_MAPA}, "output": ["sysmapid"], "selectLinks": ["label"],
        "selectSelements": ["label"],
    })
    if existente:
        rotulos = {link["label"].split("\n", 1)[0] for link in existente[0]["links"]}
        nos = {elemento["label"].split("\n", 1)[0] for elemento in existente[0]["selements"]}
        if ELEMENTOS.keys() <= nos and all(nome in rotulos for _, nome, _, _, _ in ENLACES_MEDIDOS):
            return existente[0]["sysmapid"]

    imagens = api.chamar("image.get", {
        "filter": {"imagetype": 1}, "output": ["imageid", "name"],
        "sortfield": "name",
    })
    icones = {img["name"]: img["imageid"] for img in imagens}
    ids = {nome: str(i) for i, nome in enumerate(ELEMENTOS, 1)}
    elementos = []
    for nome, (tipo, x, y, rotulo) in ELEMENTOS.items():
        icone = next((icones[f"{tipo}_({tamanho})"] for tamanho in (48, 32, 64)
                      if f"{tipo}_({tamanho})" in icones), imagens[0]["imageid"])
        elemento = {"selementid": ids[nome], "elementtype": 4, "x": x, "y": y,
                    "iconid_off": icone, "label": rotulo}
        if nome in hosts:
            elemento.update(elementtype=0, elements=[{"hostid": hosts[nome]}],
                            label=f"{nome}\n{enderecos[nome]}")
        elementos.append(elemento)

    links = [{"selementid1": ids[a], "selementid2": ids[b], "color": "64748B"}
             for a, b in ENLACES]
    for segmento, nome, origem, destino, _ in ENLACES_MEDIDOS:
        entrada = f"{{?last(/{origem}/cp.{segmento}.bits.in)}}"
        saida = f"{{?last(/{origem}/cp.{segmento}.bits.out)}}"
        link = {"selementid1": ids[origem], "selementid2": ids[destino], "color": "64748B",
                "label": f"{nome}\nEntrada {entrada}\nSaída {saida}", "show_label": 0}
        if segmento == "wan":
            link.update(color="15803D", drawtype=2, indicator_type=1,
                        linktriggers=[{"triggerid": trigger_wan, "color": "DC2626", "drawtype": 2}])
        links.append(link)

    mapa = {
        "name": NOME_MAPA, "width": 1070, "height": 490, "label_type": 0, "highlight": 1,
        "selements": elementos, "links": links,
    }
    if existente:
        mapa["sysmapid"] = existente[0]["sysmapid"]
        return api.chamar("map.update", mapa)["sysmapids"][0]
    return api.chamar("map.create", mapa)["sysmapids"][0]


def criar_painel(api, mapa, matriz, grupo, itens):
    if api.chamar("dashboard.get", {"filter": {"name": NOME_PAINEL}, "output": ["dashboardid"]}):
        return
    existentes = api.chamar("graph.get", {
        "hostids": [matriz], "filter": {"name": NOME_GRAFICO}, "output": ["graphid"],
    })
    grafico = existentes[0]["graphid"] if existentes else api.chamar("graph.create", {
        "name": NOME_GRAFICO, "width": 900, "height": 250,
        "gitems": [{"itemid": itens[f"cp.wan.bits.{direcao}"], "color": cor, "sortorder": posicao}
                   for posicao, (direcao, _, _, cor) in enumerate(DIRECOES)],
    })["graphids"][0]
    api.chamar("dashboard.create", {
        "name": NOME_PAINEL,
        "pages": [{"widgets": [
            {"type": "map", "name": "Topologia do laboratório", "x": 0, "y": 0,
             "width": 72, "height": 12, "fields": [
                 {"type": 8, "name": "sysmapid.0", "value": mapa},
                 {"type": 0, "name": "rf_rate", "value": 30},
             ]},
            {"type": "graph", "name": "Tráfego da WAN", "x": 0, "y": 12,
             "width": 36, "height": 7, "fields": [
                 {"type": 6, "name": "graphid.0", "value": grafico},
             ]},
            {"type": "problems", "name": "Problemas do Café Planalto", "x": 36, "y": 12,
             "width": 36, "height": 7, "fields": [
                 {"type": 2, "name": "groupids.0", "value": grupo},
                 {"type": 1, "name": "reference", "value": "CPPRB"},
                 {"type": 0, "name": "show_lines", "value": 10},
             ]},
        ]}],
    })


def configurar_visualizacao(api, hosts, enderecos, grupo, trigger_wan):
    itens = {}
    for segmento, nome, origem, _, porta in ENLACES_MEDIDOS:
        itens.update(criar_medicoes(api, hosts[origem], segmento, nome, porta))
    mapa = criar_mapa(api, hosts, enderecos, trigger_wan)
    criar_painel(api, mapa, hosts["r-matriz"], grupo, itens)
