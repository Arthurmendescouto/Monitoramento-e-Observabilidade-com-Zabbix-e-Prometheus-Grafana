"""Prepara as notificações por e-mail do Café Planalto."""

NOME_MIDIA = "E-mail Café Planalto"
NOME_ACAO = "Café Planalto - problemas por e-mail"


def configurar_notificacoes(api, grupo):
    midias = api.chamar("mediatype.get", {
        "filter": {"name": NOME_MIDIA}, "output": ["mediatypeid"],
    })
    if midias:
        midia = midias[0]["mediatypeid"]
    else:
        # O remetente é preenchido no Zabbix e nenhum segredo entra no repositório.
        midia = api.chamar("mediatype.create", {
            "name": NOME_MIDIA, "type": 0, "status": 1,
            "smtp_server": "smtp.example.invalid", "smtp_port": 587,
            "smtp_security": 1, "smtp_verify_peer": 1, "smtp_verify_host": 1,
            "smtp_email": "zabbix@example.invalid", "message_format": 0,
        })["mediatypeids"][0]

    if api.chamar("action.get", {"filter": {"name": NOME_ACAO}, "output": ["actionid"]}):
        return

    admin = api.chamar("user.get", {"filter": {"username": "Admin"}, "output": ["userid"]})[0]
    destinatario = {"operationtype": 0, "opmessage_usr": [{"userid": admin["userid"]}]}
    detalhes = "Equipamento: {HOST.NAME}\nSeveridade: {EVENT.SEVERITY}\nEvento: {EVENT.NAME}"
    api.chamar("action.create", {
        "name": NOME_ACAO, "eventsource": 0, "status": 1,
        "filter": {"evaltype": 0, "conditions": [
            {"conditiontype": 0, "operator": 0, "value": grupo},
            {"conditiontype": 4, "operator": 5, "value": "2"},
        ]},
        "operations": [{**destinatario, "opmessage": {
            "mediatypeid": midia, "default_msg": 0,
            "subject": "[Café Planalto] Problema: {EVENT.NAME}",
            "message": f"{detalhes}\nInício: {{EVENT.DATE}} às {{EVENT.TIME}}",
        }}],
        "recovery_operations": [{**destinatario, "opmessage": {
            "mediatypeid": midia, "default_msg": 0,
            "subject": "[Café Planalto] Resolvido: {EVENT.NAME}",
            "message": f"{detalhes}\nRecuperação: {{EVENT.RECOVERY.DATE}} às {{EVENT.RECOVERY.TIME}}",
        }}],
    })
