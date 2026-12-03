"""Gera o relatório a partir de evidências locais, sem dados de acesso."""
import html
import json
from pathlib import Path

from reportlab.graphics.shapes import Drawing, Line, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether

ROOT = Path(__file__).resolve().parents[1]
SAIDA = ROOT / 'output' / 'pdf' / 'Relatorio_Cafe_Planalto.pdf'
ARQUIVO_EVIDENCIA = ROOT / 'evidencias' / 'ensaio-integrado.json'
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
def tabela(linhas, larguras):
    conteudo=[]
    for n,linha in enumerate(linhas):
        conteudo.append([p(html.escape(str(x)),'CellHeadLab' if n==0 else 'CellLab') for x in linha])
    t=Table(conteudo,colWidths=larguras,repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),VERDE),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,CLARO]),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,0),(-1,0),.5,DOURADO)]))
    return t
def rodape(canvas,doc):
    canvas.saveState(); w,h=doc.pagesize
    canvas.setStrokeColor(colors.HexColor('#d8e2da')); canvas.line(20*mm,16*mm,w-20*mm,16*mm)
    canvas.setFont('ArialLab',8); canvas.setFillColor(CINZA)
    canvas.drawString(20*mm,11*mm,'Café Planalto | Projeto e Administração de Redes')
    canvas.drawRightString(w-20*mm,11*mm,str(doc.page)); canvas.restoreState()
def caixa_diagrama():
    d=Drawing(500,160)
    def box(x,y,w,h,label,sub):
        d.add(Rect(x,y,w,h,rx=5,ry=5,fillColor=CLARO,strokeColor=VERDE))
        d.add(String(x+8,y+h-17,label,fontName='ArialLabBold',fontSize=9,fillColor=VERDE))
        d.add(String(x+8,y+h-32,sub,fontName='ArialLab',fontSize=7.5,fillColor=CINZA))
    box(0,61,100,44,'Filial','cliente e sonda'); box(125,61,100,44,'r-filial','172.20.20.1')
    box(275,61,100,44,'r-matriz','10.0.0.1'); box(400,113,100,44,'Serviços','172.20.10.0/24')
    box(400,8,100,44,'Gerência','172.20.99.0/24')
    for x1,y1,x2,y2 in [(100,83,125,83),(225,83,275,83),(375,83,400,135),(375,83,400,30)]:
        d.add(Line(x1,y1,x2,y2,strokeColor=VERDE,strokeWidth=1.4))
    d.add(String(226,92,'WAN /30',fontName='ArialLab',fontSize=7.5,fillColor=CINZA))
    return d

SAIDA.parent.mkdir(parents=True,exist_ok=True)
doc=SimpleDocTemplate(str(SAIDA),pagesize=(210*mm,297*mm),rightMargin=20*mm,leftMargin=20*mm,topMargin=18*mm,bottomMargin=22*mm,title='Relatório Café Planalto',author='Arthur Mendes Couto e Filipe Alves Sousa Júlio')
story=[]
story += [p('INSTITUTO FEDERAL DA BAHIA · VITÓRIA DA CONQUISTA','PequenoLab'), Spacer(1,22*mm), p('Monitoramento e observabilidade da Café Planalto','TituloLab'),p('Trabalho prático · Projeto e Administração de Redes','SecaoLab'),Spacer(1,10*mm),p('<b>Integrantes</b><br/>Arthur Mendes Couto<br/>Filipe Alves Sousa Júlio'),p('<b>Curso</b><br/>Bacharelado em Sistemas de Informação'),p('<b>Data</b><br/>3 de dezembro de 2026'),Spacer(1,14*mm),p('Um laboratório reproduzível representa uma matriz com loja virtual e uma filial ligada por WAN. Zabbix e Prometheus + Grafana observam a mesma infraestrutura, enquanto métricas e logs ajudam a localizar falhas.'),p('A avaliação é presencial e depende de demonstração ao vivo. Este relatório registra os ensaios disponíveis e aponta explicitamente eventuais verificações pendentes.','PequenoLab'),PageBreak()]
story += [p('1. Arquitetura e endereçamento','SecaoLab'),caixa_diagrama(),Spacer(1,8*mm),tabela([['Segmento','Rede','Elementos principais'],['WAN','10.0.0.0/30','Matriz 10.0.0.1; filial 10.0.0.2'],['Serviços','172.20.10.0/24','DNS .10, web .20, API .21, banco .22'],['Gerência','172.20.99.0/24','Zabbix .10-.12; Prometheus .20; Alertmanager .21; Grafana .22; Loki .23'],['Filial','172.20.20.0/24','Gateway .1, cliente .20, sonda .30'],['Fora de banda','172.30.0.0/24','eth0 dos nós; administração e acesso externo']], [30*mm,40*mm,100*mm]),Spacer(1,5*mm),p('As redes de dados usam eth1 em diante. Na verificação da filial, o traceroute à loja passou pelo gateway da filial e pelo roteador da matriz. A rede de gerência fora de banda não é alvo das coletas avaliadas.'),tabela([['Equipamento','Destino','Próximo salto'],['r-matriz','172.20.20.0/24','10.0.0.2'],['r-filial','172.20.10.0/24 e 172.20.99.0/24','10.0.0.1'],['Hosts','172.20.0.0/16 e 10.0.0.0/30','Gateway .1 de sua LAN']], [35*mm,75*mm,60*mm]),PageBreak()]
story += [p('2. Implantação e coleta','SecaoLab'),p('<b>Ambiente.</b> Ubuntu 24.04 no WSL 2, Docker Engine e Containerlab. O repositório descreve os contêineres, links, imagens e configuração; make up prepara a instalação e make recuperar recria os enlaces após reinício do WSL, preservando os volumes.'),p('<b>Aplicação.</b> O Nginx publica a loja e encaminha catálogo e pedidos à API FastAPI; o PostgreSQL armazena os dados. A API expõe /produtos, /pedidos, /health, /metrics e /admin/caos. A carga k6, na filial, mantém consultas e pedidos através da WAN.'),p('<b>Zabbix.</b> O servidor monitora os roteadores por SNMP e ICMP e recebe dados dos agentes instalados nos servidores. Cenário web verifica catálogo e pedido. Triggers, dependências, mapa, painel e configuração de notificação são preparados pelo repositório.'),p('<b>Prometheus e Grafana.</b> A coleta inclui API, node_exporter, cAdvisor e exporters Nginx/PostgreSQL. O blackbox exporter na filial faz sondas HTTP, DNS e ICMP. Alertmanager agrupa alertas; Alloy encaminha logs ao Loki; o Grafana provisiona painéis RED, USE, negócio e SLOs.'),p('As credenciais SMTP ficam fora do Git. O mesmo destinatário foi escolhido para o laboratório, com configurações independentes em cada ferramenta. Os recebimentos de teste foram confirmados pela dupla.'),PageBreak()]
story += [p('3. Indicadores, SLOs e alertas','SecaoLab'),p('Métricas descrevem a atividade e o estado ao longo do tempo. Logs JSON registram cada requisição com horário, rota, status e duração; a consulta no Loki permite relacionar um pico a eventos do intervalo. Traces não foram implementados e permanecem como bônus.'),p('<b>RED.</b> Para a aplicação são apresentadas taxa de requisições, taxa de erro e latência. <b>USE.</b> Para recursos são observados utilização, saturação e erros; a CPU do node_exporter reflete o kernel compartilhado, e o cAdvisor informa uso por contêiner.'),p('<b>SLO 1 — disponibilidade:</b> pelo menos 99,5% das sondas HTTP da filial com sucesso em 24 horas. O erro permitido é 0,5% das avaliações. Ausência da sonda é tratada como indisponibilidade, pois a experiência da filial deixa de ser verificável.'),p('<b>SLO 2 — latência:</b> pelo menos 95% das requisições de catálogo e pedido da API em até 300 ms em 24 horas; o erro permitido é 5% das requisições. O histograma mede a API e não inclui o tempo da WAN. Para uma janela ainda incompleta, os gráficos representam apenas as amostras disponíveis.'),p('O orçamento restante é apresentado como proporção do erro permitido ainda não consumido, limitado ao intervalo de 0% a 100%. As metas são escolhas de laboratório, alinhadas à sugestão do enunciado, e devem ser revisadas conforme necessidades reais do negócio.'),p('As regras do Prometheus incluem tempo de espera e severidade. Ações do Zabbix e do Alertmanager enviam avisos por e-mail de modo independente; a configuração local de credenciais não é versionada.'),PageBreak()]

nomes=[('Rota estática removida','Rota removida'),('Latência e perda na WAN','Latência e perda'),('Banco de dados parado','Banco parado'),('API lenta 800 ms','API lenta'),('API com 20% de erros','Erros na API'),('DNS parado','DNS parado')]
rows=[['Cenário','Prometheus','Zabbix','Recuperação']]
rows.append(['WAN desligada','Sonda indisponível; 15,8 s','WAN detectada; 36,0 s','Rotas e interface restauradas'])
for chave,nome in nomes:
    item=ensaios.get(chave); seen=(item or {}).get('detectado_em_segundos',{})
    def mostrar(k): return (('Confirmado em ' if item.get('observacao') else 'Detectado em ')+str(seen[k])+' s') if k in seen else 'Não confirmado no ensaio'
    rows.append([nome,mostrar('prometheus'),mostrar('zabbix'),'Confirmada' if item and item.get('recuperacao_sonda') else 'Não confirmada'])
story += [p('4. Ensaios de falhas','SecaoLab'),p('Os tempos abaixo correspondem a uma execução local e incluem efeitos dos intervalos de coleta. A primeira linha usa o ensaio integrado da WAN de 3/12/2026; as demais usam o arquivo de evidências gerado pelos testes. Na API lenta, os sinais foram confirmados após aguardar 35 segundos para limpar a janela de medição; esse valor não é o tempo exato da primeira detecção.'),tabela(rows,[35*mm,45*mm,45*mm,45*mm]),Spacer(1,5*mm),p('Na queda da WAN, o alerta Prometheus passou a firing em aproximadamente 91 s, coerente com a espera configurada. Na simulação de falha de rota, o teste verifica também o estado SNMP da interface física virtual: o enlace pode permanecer ativo mesmo quando o caminho para a filial falha.'),p('Ao religar a interface da filial, o kernel pode ter removido rotas cujo próximo salto ficou indisponível. O procedimento de recuperação restaura as rotas. Após parar um contêiner, os enlaces virtuais precisam ser reconstruídos pelo Containerlab.'),p('Detalhes, tempos e limitações constam dos scripts de ensaio e do documento de observabilidade no repositório.','PequenoLab'),PageBreak()]
story += [p('5. Comparação das ferramentas','SecaoLab'),tabela([['Aspecto','Zabbix','Prometheus + Grafana'],['Coleta','Agentes podem operar em modo ativo ou passivo; SNMP, ICMP e cenário web são consultados pelo servidor.','Prometheus consulta endpoints por pull; exporters e a sonda expõem métricas.'],['Modelo','Hosts, itens, triggers, eventos, dependências e mapa.','Séries temporais com labels; PromQL, Alertmanager e dashboards.'],['Rede','SNMP, descoberta de interfaces, ICMP e mapa auxiliam o diagnóstico da WAN.','Blackbox mede o ponto de vista da filial; cAdvisor e node_exporter detalham recursos.'],['Aplicação','Cenário web demonstra catálogo e criação de pedido.','Métricas RED, SLOs, negócio e correlação com logs facilitam investigar a API.'],['Alertas','Triggers com dependências reduzem problemas em cascata; ação envia e-mail.','Regras com duração e severidade são agrupadas pelo Alertmanager.']], [27*mm,72*mm,71*mm]),Spacer(1,6*mm),p('<b>Consumo observado.</b> Em uma amostra de docker stats durante o ensaio de rota, os três contêineres do Zabbix somaram aproximadamente 255 MiB. Prometheus, Grafana, Loki, Alloy, cAdvisor, Alertmanager e sonda somaram aproximadamente 511 MiB. Exporters instalados junto aos servidores não foram separados. É uma única amostra, em condição de falha e com conjuntos de funções diferentes; não é benchmark nem mede o pico.'),p('<b>Curva de aprendizado.</b> Na montagem, o Zabbix exigiu compreender hosts, templates, triggers e dependências; a pilha Prometheus/Grafana exigiu aprender PromQL e integrar exporters, painéis e logs. A experiência da dupla sugere que a visão integrada do Zabbix ajuda na rede, enquanto a flexibilidade das consultas exige mais familiaridade com métricas.'),p('As duas abordagens são complementares: o Zabbix oferece uma visão integrada de rede e dependências, enquanto a pilha Prometheus/Grafana amplia a análise temporal da aplicação e dos logs.'),PageBreak()]
story += [p('6. Recomendação e apresentação','SecaoLab'),p('Recomenda-se manter Zabbix para o estado de roteadores, enlaces e infraestrutura, com dependências para evitar cascatas. Usar Prometheus e Grafana para métricas da aplicação, SLOs e análise de tendências; usar Loki para investigar as requisições com erro. Manter notificações independentes e testar periodicamente seu recebimento.'),p('Antes da apresentação, a dupla deve conferir o estado real dos painéis e alertas, completar quaisquer ensaios não confirmados na tabela, validar o clique do gráfico até os logs e repetir a reconstrução em instalação limpa. O envio dos alertas foi testado nas duas plataformas, mas as credenciais são locais e precisam ser configuradas no computador de apresentação.'),p('Roteiro: arquitetura e rotas; acesso da filial; Zabbix; Prometheus, Grafana e Loki; duas falhas sorteadas com recuperação; arguição individual. Ambos os integrantes precisam explicar partes de toda a solução.'),p('Referências','SubLab'),p('Enunciado: Trabalho Prático — Monitoramento e Observabilidade com Zabbix e Prometheus + Grafana, IFBA. Documentação oficial: zabbix.com/documentation, prometheus.io/docs, grafana.com/docs e containerlab.dev. Conceitos de SLO e alertas: Google SRE Workbook; método USE: Brendan Gregg.','PequenoLab'),p('Repositório: github.com/Arthurmendescouto/Monitoramento-e-Observabilidade-com-Zabbix-e-Prometheus-Grafana','PequenoLab'),p('Dados dos ensaios: '+html.escape(str(dados.get('data_utc','não registrada')))+' (UTC).','PequenoLab')]
doc.build(story,onFirstPage=rodape,onLaterPages=rodape)
print('Relatório gerado:', SAIDA)
