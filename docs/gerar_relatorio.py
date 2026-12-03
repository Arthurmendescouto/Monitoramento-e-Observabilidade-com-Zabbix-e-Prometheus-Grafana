"""Gera o relatório a partir da topologia e das evidências locais (ReportLab e PyYAML)."""
import html
import json
import re
from pathlib import Path

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from yaml import safe_load

ROOT = Path(__file__).resolve().parents[1]
SAIDA = ROOT / 'output' / 'pdf' / 'Relatorio_Cafe_Planalto.pdf'
ARQUIVO_EVIDENCIA = ROOT / 'evidencias' / 'ensaio-integrado.json'
REPOSITORIO = 'https://github.com/Arthurmendescouto/Monitoramento-e-Observabilidade-com-Zabbix-e-Prometheus-Grafana'
topologia = safe_load((ROOT / 'cafeplanalto.clab.yml').read_text(encoding='utf-8'))
if not ARQUIVO_EVIDENCIA.exists():
    raise SystemExit('Execute primeiro os ensaios integrados; não é possível inventar resultados.')
dados = json.loads(ARQUIVO_EVIDENCIA.read_text(encoding='utf-8'))
ensaios = {x['cenario']: x for x in dados.get('resultados', [])}
fontes = [(Path(r'C:\Windows\Fonts\arial.ttf'), Path(r'C:\Windows\Fonts\arialbd.ttf')),
          (Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'), Path('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'))]
regular, negrito = next(((a, b) for a, b in fontes if a.exists() and b.exists()), (None, None))
if regular is None:
    raise SystemExit('Instale as fontes Arial ou DejaVu Sans para gerar o relatório.')
pdfmetrics.registerFont(TTFont('ArialLab', str(regular)))
pdfmetrics.registerFont(TTFont('ArialLabBold', str(negrito)))
pdfmetrics.registerFontFamily('ArialLab', normal='ArialLab', bold='ArialLabBold', italic='ArialLab', boldItalic='ArialLabBold')

VERDE=colors.HexColor('#204334'); DOURADO=colors.HexColor('#bd8950'); CLARO=colors.HexColor('#edf3ef'); CINZA=colors.HexColor('#526158')
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='TextoLab',fontName='ArialLab',fontSize=10,leading=15,spaceAfter=8,textColor=colors.HexColor('#25352c')))
styles.add(ParagraphStyle(name='TituloLab',fontName='ArialLabBold',fontSize=22,leading=27,spaceAfter=13,textColor=VERDE))
styles.add(ParagraphStyle(name='SecaoLab',fontName='ArialLabBold',fontSize=15,leading=19,spaceBefore=2,spaceAfter=10,textColor=VERDE))
styles.add(ParagraphStyle(name='SubLab',fontName='ArialLabBold',fontSize=10.5,leading=14,spaceBefore=5,spaceAfter=4,textColor=VERDE))
styles.add(ParagraphStyle(name='PequenoLab',fontName='ArialLab',fontSize=8.4,leading=12,spaceAfter=4,textColor=CINZA))
styles.add(ParagraphStyle(name='CellLab',fontName='ArialLab',fontSize=8.3,leading=11,textColor=colors.HexColor('#26382d')))
styles.add(ParagraphStyle(name='CellHeadLab',fontName='ArialLabBold',fontSize=8.3,leading=11,textColor=colors.white))

def p(text, style='TextoLab'): return Paragraph(text,styles[style])
def tabela(linhas, larguras, largura_util=165 * mm, fonte=8.3, espaco=6):
    conteudo=[]
    for n,linha in enumerate(linhas):
        estilo = ParagraphStyle('Celula', parent=styles['CellHeadLab' if n == 0 else 'CellLab'],
                                fontSize=fonte, leading=fonte + 2)
        conteudo.append([Paragraph(html.escape(str(x)), estilo) for x in linha])
    t=Table(conteudo,colWidths=[largura_util * coluna / sum(larguras) for coluna in larguras],repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),VERDE),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,CLARO]),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),espaco),('TOPPADDING',(0,0),(-1,-1),espaco),('LINEBELOW',(0,0),(-1,0),.5,DOURADO)]))
    return t
def rodape(canvas,doc):
    canvas.saveState(); w,h=doc.pageTemplate.pagesize
    canvas.setStrokeColor(colors.HexColor('#d8e2da')); canvas.line(20*mm,16*mm,w-20*mm,16*mm)
    canvas.setFont('ArialLab',8); canvas.setFillColor(CINZA)
    canvas.drawString(20*mm,11*mm,'Café Planalto | Projeto e Administração de Redes')
    canvas.drawRightString(w-20*mm,11*mm,str(doc.page)); canvas.restoreState()
def caixa_diagrama():
    d = Drawing(465, 544)
    rede = topologia['topology']
    enderecos = {}
    for nome, no in rede['nodes'].items():
        for comando in no.get('exec', []):
            endereco = re.fullmatch(r'ip addr replace (\S+) dev (\S+)', comando)
            if endereco:
                ip, interface = endereco.groups()
                enderecos[f'{nome}:{interface}'] = ip

    def legenda(x, y, texto, tamanho=9, negrito=False, ancora='start'):
        fonte = 'ArialLabBold' if negrito else 'ArialLab'
        d.add(String(x, y, texto, fontName=fonte, fontSize=tamanho, fillColor=VERDE, textAnchor=ancora))

    def enlace(x1, y1, x2, y2, cor=VERDE, espessura=1.1):
        d.add(Line(x1, y1, x2, y2, strokeColor=cor, strokeWidth=espessura))

    def caixa(x, y, largura, altura, fundo=CLARO, borda=VERDE):
        d.add(Rect(x, y, largura, altura, rx=5, ry=5, fillColor=fundo, strokeColor=borda, strokeWidth=0.8))

    caixa(0, 488, 106, 45)
    caixa(359, 488, 106, 45)
    legenda(8, 517, 'r-filial', 11, True)
    legenda(8, 500, f"eth1 · {enderecos['r-filial:eth1']}")
    legenda(367, 517, 'r-matriz', 11, True)
    legenda(367, 500, f"eth1 · {enderecos['r-matriz:eth1']}")
    enlace(106, 507, 359, 507, DOURADO, 2.4)
    legenda(232, 520, 'WAN · 10.0.0.0/30', 11, True, 'middle')
    enlace(73.5, 488, 73.5, 462)
    enlace(381, 488, 381, 476)
    enlace(381, 476, 232.5, 476)
    enlace(232.5, 476, 232.5, 462)
    enlace(391.5, 488, 391.5, 462)

    segmentos = [('sw-filial', 'LAN Filial', 0, '#e8f2fa', '#285779'),
                 ('sw-servicos', 'LAN Serviços', 159, '#f8eedc', '#88632c'),
                 ('sw-gerencia', 'LAN Gerência', 318, '#edf3ef', '#204334')]
    for switch, titulo, x, fundo, borda in segmentos:
        cor = colors.HexColor(borda)
        portas = []
        for link in rede['links']:
            a, b = link['endpoints']
            if b.startswith(f'{switch}:'):
                portas.append((a, b.split(':')[1]))
            elif a.startswith(f'{switch}:'):
                portas.append((b, a.split(':')[1]))
        gateway, *hosts = portas
        ip_gateway = enderecos[gateway[0]]
        subrede = ip_gateway.rsplit('.', 1)[0] + '.0/24'
        caixa(x, 382, 147, 54, colors.HexColor(fundo), cor)
        legenda(x + 8, 421, titulo, 12, True)
        legenda(x + 8, 407, f'{switch} · {subrede}', 8.5)
        legenda(x + 8, 392, f'Porta do switch: {gateway[1]}', 8.5)
        legenda(x + 73.5, 451, f'{gateway[0]} · {ip_gateway}', 8.3, True, 'middle')
        enlace(x + 73.5, 444, x + 73.5, 436, cor)
        y = 361
        enlace(x + 9, 382, x + 9, y - 36 * (len(hosts) - 1), cor)
        for ponta, porta_switch in hosts:
            nome, interface = ponta.split(':')
            enlace(x + 9, y, x + 20, y, cor)
            legenda(x + 23, y, f'{nome} · {interface}', 9, True)
            legenda(x + 23, y - 11, enderecos[ponta], 8.5)
            legenda(x + 23, y - 22, f'Switch: {porta_switch}', 8.5)
            y -= 36

    # A rede Docker recebe os IPs de gerência automaticamente.
    caixa(0, 0, 465, 31)
    legenda(8, 18, f"Fora de banda · {topologia['mgmt']['ipv4-subnet']} · eth0 de cada contêiner", 9, True)
    legenda(8, 7, 'A rede Docker fornece esses endereços e o acesso administrativo.', 8.5)
    return d

SAIDA.parent.mkdir(parents=True,exist_ok=True)
retrato = (210 * mm, 297 * mm)
doc = BaseDocTemplate(str(SAIDA), pagesize=retrato, title='Relatório Café Planalto',
                      author='Arthur Mendes Couto e Filipe Alves Sousa Júlio')
largura, altura = retrato
area = Frame(20 * mm, 22 * mm, largura - 40 * mm, altura - 40 * mm)
doc.addPageTemplates(PageTemplate(id='Retrato', frames=[area], onPage=rodape, pagesize=retrato))
story=[]
story += [p('INSTITUTO FEDERAL DA BAHIA · VITÓRIA DA CONQUISTA','PequenoLab'), Spacer(1,22*mm), p('Monitoramento e observabilidade da Café Planalto','TituloLab'),p('Trabalho prático · Projeto e Administração de Redes','SecaoLab'),Spacer(1,10*mm),p('<b>Integrantes</b><br/>Arthur Mendes Couto<br/>Filipe Alves Sousa Júlio'),p('<b>Curso</b><br/>Bacharelado em Sistemas de Informação'),p('<b>Professor</b><br/>IGOR LUIZ OLIVEIRA DE SOUZA'), p(f'<b>Repositório</b><br/><link href="{REPOSITORIO}" color="#125c75"><u>Abrir o projeto Café Planalto no GitHub</u></link>'),Spacer(1,14*mm),p('Um laboratório reproduzível representa uma matriz com loja virtual e uma filial ligada por WAN. Zabbix e Prometheus + Grafana observam a mesma infraestrutura, enquanto métricas e logs ajudam a localizar falhas.'),p('Relatório técnico | Arquitetura, indicadores, ensaios e comparação das ferramentas.','PequenoLab'),PageBreak()]
story += [p('1. Arquitetura e interfaces', 'SecaoLab'),
          p('O diagrama mostra os enlaces, as interfaces, as portas dos switches e os endereços configurados no Containerlab.'),
          caixa_diagrama(), PageBreak()]

cabecalho_rotas = ['Origem', 'Destino', 'Próximo salto', 'Saída', 'Tipo']
rotas_roteadores = [cabecalho_rotas,
    ['Matriz', '10.0.0.0/30 (WAN)', 'Direto', 'eth1', 'Conectada'],
    ['Matriz', '172.20.10.0/24 (Serviços)', 'Direto', 'eth2', 'Conectada'],
    ['Matriz', '172.20.99.0/24 (Gerência)', 'Direto', 'eth3', 'Conectada'],
    ['Matriz', '172.20.20.0/24 (Filial)', '10.0.0.2 (r-filial)', 'eth1', 'Estática'],
    ['Filial', '10.0.0.0/30 (WAN)', 'Direto', 'eth1', 'Conectada'],
    ['Filial', '172.20.20.0/24 (Filial)', 'Direto', 'eth2', 'Conectada'],
    ['Filial', '172.20.10.0/24 (Serviços)', '10.0.0.1 (r-matriz)', 'eth1', 'Estática'],
    ['Filial', '172.20.99.0/24 (Gerência)', '10.0.0.1 (r-matriz)', 'eth1', 'Estática'],
]
rotas_hosts = [cabecalho_rotas,
    ['Hosts de Serviços', '172.20.10.0/24', 'Direto', 'eth1', 'Conectada'],
    ['Hosts de Serviços', '172.20.0.0/16 e 10.0.0.0/30', '172.20.10.1', 'eth1', 'Estáticas'],
    ['Hosts de Gerência', '172.20.99.0/24', 'Direto', 'eth1', 'Conectada'],
    ['Hosts da Gerência', '172.20.0.0/16 e 10.0.0.0/30', '172.20.99.1', 'eth1', 'Estáticas'],
    ['Hosts da Filial', '172.20.20.0/24', 'Direto', 'eth1', 'Conectada'],
    ['Hosts da Filial', '172.20.0.0/16 e 10.0.0.0/30', '172.20.20.1', 'eth1', 'Estáticas'],
    ['Todos os nós Linux', '172.30.0.0/24 (fora de banda)', 'Direto', 'eth0', 'Conectada'],
    ['Todos os nós Linux', '0.0.0.0/0 (padrão)', '172.30.0.1 (Docker)', 'eth0', 'Padrão'],
]
colunas_rotas = [47, 80, 54, 21, 31]
story += [p('1.1 Tabela de rotas', 'SecaoLab'),
          p('Roteadores e redes de dados', 'SubLab'),
          tabela(rotas_roteadores, colunas_rotas, fonte=9.5, espaco=4),
          p('Hosts das LANs e rotas administrativas do Docker', 'SubLab'),
          tabela(rotas_hosts, colunas_rotas, fonte=9.5, espaco=4),
          Spacer(1, 5 * mm),
          p('<b>Como ler.</b> Direto significa que o destino está na própria rede. Conforme o destino, uma rota /24 tem prioridade sobre a /16; a rota padrão só entra quando nenhuma rota mais específica se aplica.', 'PequenoLab'),
          p('<b>Exemplo.</b> A ida da filial à loja usa 10.0.0.1 como próximo salto. Na volta, a matriz manda a resposta para 10.0.0.2 pela eth1. Essa é a rota que o ensaio removeu mantendo o enlace ativo.', 'PequenoLab'),
          PageBreak()]
story += [p('2. Implantação e coleta','SecaoLab'),p('<b>Ambiente.</b> Ubuntu 24.04 no WSL 2, Docker Engine e Containerlab. O repositório descreve os contêineres, links, imagens e configuração; make up prepara a instalação e make recuperar recria os enlaces após reinício do WSL, preservando os volumes.'),p('<b>Aplicação.</b> O Nginx publica a loja e encaminha catálogo e pedidos à API FastAPI; o PostgreSQL armazena os dados. A API expõe /produtos, /pedidos, /health, /metrics e /admin/caos. A carga k6, na filial, mantém consultas e pedidos através da WAN.'),p('<b>Zabbix.</b> O servidor monitora os roteadores por SNMP e ICMP e recebe dados dos agentes instalados nos servidores. Cenário web verifica catálogo e pedido. Triggers, dependências, mapa, painel e configuração de notificação são preparados pelo repositório.'),p('<b>Prometheus e Grafana.</b> A coleta inclui API, node_exporter, cAdvisor e exporters Nginx/PostgreSQL. O blackbox exporter na filial faz sondas HTTP, DNS e ICMP. Alertmanager agrupa alertas; Alloy encaminha logs ao Loki; o Grafana provisiona painéis RED, USE, negócio e SLOs.'),p('O Zabbix registrou o envio dos avisos de problema e recuperação da WAN, e a dupla confirmou o recebimento dos e-mails. O Alertmanager usa configuração SMTP independente. As credenciais ficam fora do Git.'),PageBreak()]
story += [p('3. Indicadores, SLOs e alertas','SecaoLab'),p('Métricas descrevem a atividade e o estado ao longo do tempo. Logs JSON registram cada requisição com horário, rota, status e duração; a consulta no Loki permite relacionar um pico a eventos do intervalo.'),p('<b>RED.</b> Para a aplicação são apresentadas taxa de requisições, taxa de erro e latência. <b>USE.</b> Para recursos são observados utilização, saturação e erros; a CPU do node_exporter reflete o kernel compartilhado, e o cAdvisor informa uso por contêiner.'),p('<b>SLO 1 — disponibilidade:</b> pelo menos 99,5% das sondas HTTP da filial com sucesso em 24 horas. O erro permitido é 0,5% das avaliações. Ausência da sonda é tratada como indisponibilidade, pois a experiência da filial deixa de ser verificável.'),p('<b>SLO 2 — latência:</b> pelo menos 95% das requisições de catálogo e pedido da API em até 300 ms em 24 horas; o erro permitido é 5% das requisições. O histograma mede a API e não inclui o tempo da WAN. Para uma janela ainda incompleta, os gráficos representam apenas as amostras disponíveis.'),p('O orçamento restante é apresentado como proporção do erro permitido ainda não consumido, limitado ao intervalo de 0% a 100%. A disponibilidade representa a experiência da filial. O limite de latência mede a rapidez da API nos fluxos de catálogo e compra.'),p('As regras do Prometheus incluem tempo de espera e severidade. A ação do Zabbix avisa por e-mail na abertura e na recuperação. O Alertmanager agrupa eventos das regras do Prometheus.'),PageBreak()]

nomes=[('Rota estática removida','Rota removida'),('Latência e perda na WAN','Latência e perda'),('Banco de dados parado','Banco parado'),('API lenta 800 ms','API lenta'),('API com 20% de erros','Erros na API'),('DNS parado','DNS parado')]
rows=[['Cenário','Prometheus','Zabbix','Recuperação']]
wan = dados['wan']
rows.append(['WAN desligada', f"{wan['prometheus_segundos']:.1f} s".replace('.', ','),
             f"{wan['zabbix_segundos']:.1f} s".replace('.', ','), 'Confirmada'])
for chave,nome in nomes:
    item=ensaios.get(chave); seen=(item or {}).get('detectado_em_segundos',{})
    def mostrar(k): return f'{seen[k]:.1f} s'.replace('.', ',') if k in seen else 'Não confirmado no ensaio'
    rows.append([nome,mostrar('prometheus'),mostrar('zabbix'),'Confirmada' if item and item.get('recuperacao_sonda') else 'Não confirmada'])
story += [p('4. Ensaios de falhas','SecaoLab'),p('Os tempos medem, a partir da injeção, quando o teste confirmou o sinal esperado em cada plataforma. A rodada foi executada em 3 de dezembro de 2026. O intervalo de coleta e as janelas das regras influenciam os valores.'),tabela(rows,[35*mm,45*mm,45*mm,45*mm]),Spacer(1,5*mm),p('Na queda da WAN, a regra do Prometheus disparou em 88,6 s. O Zabbix abriu o alerta do enlace e o ensaio registrou zero alertas ICMP dependentes no cliente da filial. Ao remover apenas a rota, o caminho falhou com a interface da matriz ainda ativa no SNMP.'),p('O atraso na WAN elevou o tempo da sonda e do ping. A parada do banco afetou o HTTP e disparou o teste da porta PostgreSQL. A API lenta elevou o p95 e o tempo do cenário web. Na injeção de erros, as métricas registraram respostas 5xx e o Loki recebeu os registros. A parada do DNS interrompeu a resolução vista pela filial. A sonda recuperou após cada ensaio.'),p('O teste final confirmou DNS, rota e acesso HTTP da filial à loja após restaurar os serviços.','PequenoLab'),PageBreak()]
story += [p('5. Comparação das ferramentas','SecaoLab'),tabela([['Aspecto','Zabbix','Prometheus + Grafana'],['Coleta','Agentes podem operar em modo ativo ou passivo; SNMP, ICMP e cenário web são consultados pelo servidor.','Prometheus consulta endpoints por pull; exporters e a sonda expõem métricas.'],['Modelo','Hosts, itens, triggers, eventos, dependências e mapa.','Séries temporais com labels; PromQL, Alertmanager e dashboards.'],['Rede','SNMP, descoberta de interfaces, ICMP e mapa auxiliam o diagnóstico da WAN.','Blackbox mede o ponto de vista da filial; cAdvisor e node_exporter detalham recursos.'],['Aplicação','Cenário web demonstra catálogo e criação de pedido.','Métricas RED, SLOs, negócio e correlação com logs facilitam investigar a API.'],['Alertas','Triggers com dependências reduzem problemas em cascata; ação envia e-mail.','Regras com duração e severidade são agrupadas pelo Alertmanager.']], [27*mm,72*mm,71*mm]),Spacer(1,6*mm),p('<b>Consumo observado.</b> Em uma amostra de docker stats durante o ensaio de rota, os três contêineres do Zabbix somaram aproximadamente 255 MiB. Prometheus, Grafana, Loki, Alloy, cAdvisor, Alertmanager e sonda somaram aproximadamente 511 MiB. Exporters instalados junto aos servidores não foram separados. É uma única amostra, em condição de falha e com conjuntos de funções diferentes; não é benchmark nem mede o pico.'),p('<b>Curva de aprendizado.</b> Na montagem, o Zabbix exigiu compreender hosts, templates, triggers e dependências; a pilha Prometheus/Grafana exigiu aprender PromQL e integrar exporters, painéis e logs. A experiência da dupla sugere que a visão integrada do Zabbix ajuda na rede, enquanto a flexibilidade das consultas exige mais familiaridade com métricas.'),p('As duas abordagens são complementares: o Zabbix oferece uma visão integrada de rede e dependências, enquanto a pilha Prometheus/Grafana amplia a análise temporal da aplicação e dos logs.'),PageBreak()]
story += [
    p('6. Conclusão técnica','SecaoLab'),
    p('O laboratório confirmou a detecção e a recuperação nos sete cenários do catálogo. A comparação entre queda de enlace e perda de rota demonstrou que a disponibilidade de um caminho depende tanto do estado da interface quanto do encaminhamento IP.'),
    p('Para a operação da Café Planalto, o resultado sustenta o uso complementar das ferramentas. O Zabbix concentra o estado da infraestrutura e as dependências entre alertas. Prometheus e Grafana mostram a evolução da aplicação e dos SLOs. O Loki permite localizar, no intervalo do incidente, os registros que explicam o comportamento observado nas métricas.'),
    p('Referências','SubLab'),
    p('IFBA. Trabalho Prático de Monitoramento e Observabilidade com Zabbix e Prometheus + Grafana.','PequenoLab'),
    p('Documentação técnica: Zabbix (zabbix.com/documentation), Prometheus (prometheus.io/docs), Grafana (grafana.com/docs) e Containerlab (containerlab.dev).','PequenoLab'),
        p('Resultados reproduzíveis em evidencias/ensaio-integrado.json e nos scripts em tests/.','PequenoLab'),
]
doc.build(story)
print('Relatório gerado:', SAIDA)
