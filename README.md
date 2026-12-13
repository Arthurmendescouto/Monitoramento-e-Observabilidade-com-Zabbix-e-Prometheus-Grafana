# Café Planalto — Monitoramento e Observabilidade

Laboratório de redes para uma torrefação fictícia com uma loja na matriz e clientes na filial. O projeto final deve demonstrar que a dupla consegue detectar uma indisponibilidade, localizar sua causa e acompanhar a recuperação com Zabbix e Prometheus + Grafana observando o mesmo ambiente.

**IFBA · Projeto e Administração de Redes**

Arthur Mendes Couto e Filipe Alves Sousa Júlio

[Relatório técnico em PDF](output/pdf/Relatorio_Cafe_Planalto.pdf) · [Resultados dos ensaios](evidencias/ensaio-integrado.json)

## Subir e verificar

O laboratório atual monta os dois roteadores Linux, as três LANs, o CoreDNS, a loja em três camadas e o Zabbix na LAN Gerência. A API instrumentada grava os pedidos no PostgreSQL e o k6 gera tráfego a partir do nó `cliente-carga`.

Use Ubuntu 24.04 com Docker Engine, Containerlab 0.79 ou superior, GNU Make, Python 3 e iproute2. Na primeira execução, o `make up` cria o arquivo local `.env` com uma senha aleatória para a loja, caso ele não exista. O Git ignora esse arquivo. Se preferir definir os valores antecipadamente, crie-o na raiz:

```dotenv
POSTGRES_DB=cafeplanalto
POSTGRES_USER=loja
POSTGRES_PASSWORD=escolha_uma_senha_so_para_o_lab
```

Guarde `.env` junto com o volume do PostgreSQL: recriar as credenciais sem recriar o banco não altera a senha já armazenada nele. Os arquivos `.env.zabbix`, `.zabbix-admin-password` e as configurações locais de e-mail também não devem ser enviados ao Git.

Execute na raiz do repositório:

```sh
make up
make check
make check-app
make check-zabbix
make check-agentes
```

Para demonstrar a reconstrução completa em uma única execução, use:

```sh
make recriar
```

Esse alvo destrói o laboratório com `containerlab destroy --cleanup` e executa
novamente toda a construção e configuração, sem alterações intermediárias.

Depois da reconstrução, execute `make pedido-filial` para criar um pedido pelo
nome da loja a partir do cliente da filial e mostrar os dois roteadores no
traceroute.

| Interface | Endereço no computador do laboratório |
| --- | --- |
| Loja | `http://127.0.0.1:8081` |
| Zabbix | `http://127.0.0.1:8080` |
| Prometheus | `http://127.0.0.1:9090/targets` |
| Grafana | `http://127.0.0.1:3000` |
| Alertmanager | `http://127.0.0.1:9093` |

No Windows, use um ambiente Linux (VM ou WSL2). Para o laboratório completo, o enunciado sugere 4 vCPU, 8 GB de RAM para a VM e 40 GB de disco. A primeira execução baixa as imagens e dependências.

Na saída de `make check`, confira:

1. A rota para `172.20.10.20` usa `eth1` e o gateway `172.20.20.1`.
2. O traceroute passa pelo roteador da filial (`172.20.20.1`) e pelo da matriz (`10.0.0.1`) antes de chegar a `172.20.10.20`.
3. O DNS retorna `172.20.10.20` para `loja.cafeplanalto.lab` e a requisição HTTP retorna a página Café Planalto.

Para abrir a loja no navegador do computador que executa o laboratório, acesse `http://localhost:8081`. A página consulta o catálogo real e o botão **Pedir café** registra um pedido no PostgreSQL. Esse acesso local serve para demonstração; a carga e as sondagens da filial devem usar `loja.cafeplanalto.lab` pela rede de dados e pela WAN.

Guarde a saída do teste para o relatório. Se o traceroute funcionar e o nome falhar, confira o CoreDNS e se a consulta chega a `172.20.10.10`. Se o primeiro salto responder e o segundo falhar, confira o estado das interfaces WAN e as rotas dos dois roteadores.

Para encerrar o laboratório, use `make down`. As bridges locais ficam disponíveis para reutilização.

## Prometheus, Grafana e logs

O laboratório inclui Prometheus, Alertmanager, Grafana, Loki, Alloy, cAdvisor, node_exporter nos quatro servidores Linux, exporters de Nginx e PostgreSQL e blackbox exporter na filial. As coletas usam IPs das LANs, e as sondas da filial atravessam a WAN para acessar a matriz. Prometheus, Grafana e Loki têm volumes próprios para seus dados.

Após `make up`, acesse Grafana em `http://localhost:3000` e Prometheus em `http://localhost:9090`. Os painéis e as fontes são provisionados a partir de `configs/grafana/`. Para WSL com Docker Engine em um socket diferente do padrão, informe `DOCKER_HOST` e `LAB_DOCKER_SOCKET` ao subir o laboratório; por exemplo, neste computador: `sudo env DOCKER_HOST=unix:///run/cafeplanalto-docker.sock LAB_DOCKER_SOCKET=/run/cafeplanalto-docker.sock make up`.

O Alloy e o cAdvisor precisam do socket do Docker para descobrir contêineres. O caminho padrão é `/var/run/docker.sock`; esse acesso é privilegiado e deve ficar restrito ao laboratório. Os alertas estão configurados no Prometheus e agrupados no Alertmanager, mas o recebedor atual não envia mensagens externas: é necessário configurar um canal real antes da apresentação.

Para configurar e-mail, execute no Ubuntu `python3 configs/alertmanager/configurar_email.py` e informe servidor SMTP, remetente, destinatário e usuário. Digite a senha de aplicativo ou SMTP somente no prompt oculto do programa, sem enviá-la pelo chat. O arquivo local de senha e a configuração gerada são ignorados pelo Git. Depois, inclua `ALERTMANAGER_CONFIG=local/email.yml` no ambiente do comando de subida ou recuperação, além dos parâmetros do Docker se necessários. O envio e a mensagem de resolução devem ser testados no canal real.

O painel de SLOs apresenta uma janela inicial de 24 horas: 99,5% de sucesso da sonda HTTP e 95% das requisições da API em até 300 ms. O cálculo da latência mede a API e não inclui a WAN. O painel de erros oferece um link para os logs da API no mesmo período. As métricas de CPU do node_exporter representam o kernel compartilhado da VM; use o cAdvisor para acompanhar contêineres individualmente.

Os resultados da rodada final estão em [Evidências dos ensaios](evidencias/ensaio-integrado.json). O [histórico técnico](docs/observabilidade-em-andamento.md) registra as rodadas anteriores.

Após reiniciar o WSL ou o Docker, pode acontecer de os contêineres aparecerem como ativos e só terem a interface `eth0`. Rode `make recuperar` no Ubuntu para recriar os enlaces do Containerlab com as imagens locais e os volumes nomeados da loja e do Zabbix.

## Verificar a aplicação (A2 e A3)

O `make check-app` verifica a saúde, o catálogo e a presença das cinco métricas obrigatórias. O k6 abre 8 consultas ao catálogo e 2 pedidos por segundo, via `loja.cafeplanalto.lab`. Ele registra um resumo a cada janela de dois minutos. Como os pedidos de teste são gravados no PostgreSQL, encerre o laboratório com `make down` depois do ensaio.

```sh
sudo docker logs --tail 30 clab-cafeplanalto-api
sudo docker logs --tail 30 clab-cafeplanalto-cliente-carga
```

Nos logs da API procure as rotas `/produtos` e `/pedidos` com códigos `200` e `201`. Cada linha HTTP é um JSON com horário UTC, nível, rota, método, status e duração. O tempo medido pela API começa quando a requisição chega a ela. Para medir o tempo com a WAN incluída, observe a duração do k6 e, depois, as sondas da filial. Os contadores Prometheus começam de zero quando a API reinicia. Os pedidos continuam no volume do PostgreSQL.

### Ensaiar lentidão e erros da API

No Ubuntu, defina este atalho. Ele envia os comandos de controle diretamente ao IP da API pela rede de dados, enquanto o k6 continua acessando a loja pelo Nginx.

```sh
caos() {
    sudo docker exec clab-cafeplanalto-cliente-carga curl --noproxy '*' \
        --fail --silent --show-error --max-time 10 \
        -H 'Content-Type: application/json' -d "$1" \
        http://172.20.10.21:8000/admin/caos
    echo
}
```

1. Rode `caos '{"latencia_ms":800,"taxa_erro":0}'` e veja se os logs de catálogo e pedidos passam de 800 ms.
2. Rode `caos '{"latencia_ms":0,"taxa_erro":0.2}'`, aguarde alguns segundos e procure respostas `500` com `"erro":"erro_simulado"`. A chance de falha é de 20% por requisição.
3. Rode `caos '{"latencia_ms":0,"taxa_erro":0}'` e confirme a volta dos códigos `200` e `201`. O `/health` continua verificando o banco durante todo o ensaio.

Guarde uma linha de log de cada condição e a saída do `make check-app`.

## Primeira validação do Zabbix (Z1, Z3, parte de Z4 e Z5)

O `make up` gera os arquivos locais `.env.zabbix` e `.zabbix-admin-password` na primeira execução e reutiliza os mesmos arquivos nas seguintes. Eles guardam, respectivamente, as credenciais do banco do Zabbix e a senha de acesso como `Admin`. Mantenha-os na máquina junto com o volume `cafeplanalto-zabbix-pgdata`. A loja tem seu próprio banco e volume.

Na primeira subida, espere o `make up` voltar ao prompt e mostrar `7 alvos cadastrados, cenário web e alertas preparados` antes de entrar no navegador. A mensagem de espera indica que o banco ainda está sendo preparado. Se você interromper com `Ctrl+C` e os contêineres já estiverem rodando, use `make configurar-zabbix` para retomar a configuração.

1. No Ubuntu, rode `make check-zabbix`. A rota para `10.0.0.2` deve sair pela `eth1`, via `172.20.99.1`, com origem `172.20.99.10`. O ICMP deve responder nos dois roteadores e no cliente da filial. As consultas SNMP devem listar as interfaces dos roteadores.
2. No navegador do Windows, abra `http://localhost:8080` e entre como `Admin`. Veja sua senha no Ubuntu com `cat .zabbix-admin-password`.
3. Em **Data collection → Hosts**, encontre o grupo **Café Planalto**. Em **Monitoring → Latest data**, filtre pelo grupo e procure `ICMP ping`, `ICMP loss` e `ICMP response time`. Depois que a descoberta rodar, procure também `Interface eth1` em `r-matriz` e `r-filial`. Os itens mostram estado operacional, tráfego e erros. Se os itens das interfaces ainda não aparecerem, abra **Discovery** no host, selecione a regra **Network interfaces discovery** e clique **Execute now**.
4. Em **Monitoring → Hosts**, abra **Web** no host `web` e selecione **Loja: catálogo e pedido**. O primeiro passo consulta o catálogo e espera `200` e `preco_centavos`. O segundo cria um pedido de teste e espera `201` e `total_centavos`. O cenário roda a cada minuto.

ICMP responde «chego até lá?». SNMP responde «como está a porta por onde os dados passam?». O cenário web responde «consigo comprar?». Guarde um resultado de cada tipo. O alerta recebido no celular e o mapa de rede fazem parte do próximo checkpoint.

Se a configuração automática tiver falhado durante a subida, consulte `sudo docker logs --tail 40 clab-cafeplanalto-zabbix-server` e `sudo docker logs --tail 40 clab-cafeplanalto-zabbix-web`. Com os serviços prontos, `make configurar-zabbix` pode retomar o cadastro. `make exportar-zabbix` exporta os templates usados para `configs/zabbix/templates/`.

## Verificar o Agent 2 (Z2)

O Agent 2 roda dentro de `dns`, `web`, `api` e `db`. O servidor do Zabbix consulta cada agente pela LAN Serviços, na porta TCP `10050`. Os quatro recebem o template Linux. O `web` também recebe o template Nginx, que lê `/basic_status` pela interface local. O `db` recebe o template PostgreSQL e usa o plugin do Agent 2 com o papel de leitura `zbx_monitor` pelo socket local. O `make up` prepara esse papel também em bancos de versões anteriores do laboratório.

1. Após atualizar as imagens, execute `make check-agentes` no Ubuntu. Você deve ver quatro respostas `1`, o número de conexões ativas do Nginx e `PostgreSQL: plugin respondeu 1`.
2. Abra **Monitoring → Latest data** no Zabbix e filtre por `dns`, `web`, `api` ou `db`. Procure `Zabbix agent ping` para confirmar o agente e `CPU utilization` para ver uma métrica do template Linux.
3. No host `web`, procure `Connections active`. No host `db`, procure `Status` e confira o item de disponibilidade do PostgreSQL. Aguarde a primeira coleta e verifique se há um valor recente.

Parte das métricas Linux, como a CPU total, vem do kernel compartilhado pelos contêineres no WSL. Para medir o consumo isolado de cada contêiner, o enunciado prevê o cAdvisor na etapa do Prometheus.

## Verificar os alertas (Z6)

Com os serviços e os agentes em execução no Ubuntu, rode `make configurar-zabbix` para aplicar os alertas. No Zabbix, abra **Monitoring → Problems** e filtre pelo grupo **Café Planalto**.

| Situação | O que o Zabbix verifica |
| --- | --- |
| WAN indisponível | Dois pings consecutivos sem resposta no IP WAN do roteador da filial. Os avisos de indisponibilidade da filial dependem desse alerta. O estado da interface continua visível via SNMP. |
| Cliente da filial fora com a WAN acessível | O alerta ICMP do `cliente-carga` pode disparar por conta própria. |
| PostgreSQL parado | O servidor do Zabbix testa a porta `5432` pela rede de dados. A checagem funciona quando o banco e o agente param juntos. |
| Falha de DNS ou da loja | O agente do `web` testa a resolução do nome da loja. O cenário web testa o catálogo e o pedido. O alerta do cenário depende dos alertas de DNS e PostgreSQL. |
| CPU alta | O template Linux acompanha o uso de CPU e gera seu alerta quando o limite configurado se mantém por cinco minutos. |

Para conferir a dependência, abra **Data collection → Hosts**, clique em **Triggers** na linha de `cliente-carga` e abra o alerta de indisponibilidade por ICMP. Na aba **Dependencies**, procure **WAN: roteador da filial inacessível**.

## Mapa e painel de infraestrutura (Z7 e Z8)

O `make configurar-zabbix` cria o mapa **Rede Café Planalto** e o painel **Infraestrutura Café Planalto**. Abra o primeiro em **Monitoring → Maps** e o segundo em **Dashboards**. No mapa, a linha da WAN usa o alerta do enlace para mudar de verde para vermelho. Os rótulos da WAN e das três LANs mostram o tráfego de entrada e saída medido por SNMP nas portas de cada roteador. O painel reúne o mapa, o gráfico da WAN e os problemas do grupo **Café Planalto**.

Para ensaiar a queda, deixe o painel aberto. No Ubuntu, execute este comando para desligar **somente a interface WAN do roteador da filial** e religá-la depois de três minutos e vinte segundos. A janela permite que o Zabbix faça as três verificações ICMP do cliente da filial. O `trap` religa a interface mesmo se você interromper o comando.

```bash
sudo bash -c '
  set -e
  roteador=clab-cafeplanalto-r-filial
  restaurar_wan() {
    docker exec "$roteador" ip link set eth1 up
    docker exec "$roteador" ip route replace 172.20.10.0/24 via 10.0.0.1 dev eth1
    docker exec "$roteador" ip route replace 172.20.99.0/24 via 10.0.0.1 dev eth1
    docker exec clab-cafeplanalto-r-matriz ip route replace 172.20.20.0/24 via 10.0.0.2 dev eth1
  }
  trap restaurar_wan EXIT
  trap "exit 130" INT TERM
  docker exec "$roteador" ip link set eth1 down
  sleep 200
'
```

Durante a queda, procure **WAN: roteador da filial inacessível** em **Monitoring → Problems**. A matriz pode continuar servindo a loja localmente enquanto a filial perde o acesso. Depois da recuperação, confirme que o alerta fechou e rode `make check` para repetir o acesso à loja pela filial.

## Notificação por e-mail (Z8)

O `make configurar-zabbix` cria o canal **E-mail Café Planalto** e a ação **Café Planalto - problemas por e-mail**. Ambos começam desativados. A ação acompanha os alertas de severidade **Warning** ou superior do grupo **Café Planalto** e envia mensagens na abertura e na recuperação.

Se já configurou o e-mail local do Alertmanager e quer usar a mesma conta e destinatário no Zabbix, mantenha `configs/alertmanager/local/email.yml` e execute `make configurar-zabbix`; o procedimento reutiliza o canal automaticamente e de forma idempotente. Também é possível executar `python3 configs/zabbix/reutilizar_email_local.py` diretamente. O programa usa os arquivos locais ignorados pelo Git e ativa o canal e a ação. Confira o recebimento de um alerta de teste. Alternativamente, configure manualmente conforme os passos abaixo.

1. No Zabbix, abra **Alerts → Media types → E-mail Café Planalto**. Configure a conta que vai **enviar** os avisos. Use os dados SMTP do seu provedor e mantenha a verificação do certificado ativada. O SMTP é o serviço que o Zabbix usa para enviar o e-mail.
2. Se usar Gmail com uma conta que permite senha de app, selecione **Gmail**, informe o endereço remetente e use uma [senha de app do Google](https://support.google.com/accounts/answer/185833?hl=pt-BR), disponível com a verificação em duas etapas. Digite a senha de app no próprio Zabbix. Para outros provedores, use as configurações e o método de autenticação indicados pelo provedor.
3. Marque **Enabled**, clique em **Update** e volte à lista de **Media types**. Na linha **E-mail Café Planalto**, clique em **Test**, preencha **Send to** com o endereço que vai **receber** os alertas e envie. Abra a caixa de entrada no celular e confira também o spam se a mensagem não aparecer.
4. Vá a **Users → Users → Admin → Media → Add**. Em **Type**, escolha **E-mail Café Planalto**. Preencha **Send to** com o endereço que recebeu o teste. Mantenha o horário padrão `1-7,00:00-24:00` e as severidades selecionadas. Clique em **Add** e depois em **Update** para salvar o usuário.
5. Vá a **Alerts → Actions → Trigger actions** e habilite **Café Planalto - problemas por e-mail**. Repita o ensaio da WAN acima. No celular, confira as mensagens com **Problema** e **Resolvido**. No Zabbix, verifique o registro em **Reports → Action log**.

## Verificar coleta no Prometheus (P1)

### Comandos da apresentação

Execute os comandos na raiz do projeto no Ubuntu. Confira primeiro `make check` e a página **Targets** do Prometheus. Em **Monitoring → Problems**, use o grupo **Café Planalto**, limpe o filtro de host e mantenha todas as severidades. Em **Latest data**, confira a hora da amostra. Para ver um alerta já encerrado, selecione **History** em **Show**.

| Falha | Injetar | Restaurar | Onde verificar |
| --- | --- | --- | --- |
| 1. WAN | `sudo docker exec clab-cafeplanalto-r-filial ip link set eth1 down` | `make restaurar-wan` | Zabbix **Problems** mostra a WAN e **Latest data** mostra `r-matriz`/`eth1` inativa via SNMP. Prometheus `up{job="blackbox-exporter"}` chega a `0`. O ICMP dependente do cliente fica sem alerta duplicado. |
| 2. Rota | `sudo docker exec clab-cafeplanalto-r-matriz ip route del 172.20.20.0/24` | `make restaurar-rota-filial` | `cliente-carga` fica com ping `0`, mas a `eth1` da matriz segue ativa. A sonda fica inacessível. O alerta do cliente exige três coletas consecutivas com `0`. |
| 3. Atraso e perda | `sudo docker exec clab-cafeplanalto-r-filial tc qdisc add dev eth1 root netem delay 300ms loss 5%` | `sudo docker exec clab-cafeplanalto-r-filial tc qdisc del dev eth1 root` | Veja `ICMP response time` e `ICMP loss` no Zabbix. No Grafana, **Aplicação RED → Duração HTTP vista pela filial** mostra duração e p95 das sondagens HTTP. A perda é aleatória. |
| 4. Banco | ` ` | `make restaurar-db` | Veja **PostgreSQL: porta do serviço indisponível**, o `/health` falhando, 5xx no RED e o campo `erro` com prefixo `postgresql:` no Loki. Se também removeu a rota, restaure-a separadamente. |
| 5. API lenta | `caos '{"latencia_ms":800,"taxa_erro":0}'` | `caos '{"latencia_ms":0,"taxa_erro":0}'` | Veja o p95 da API no RED, a regra `LatenciaAltaApi` no Prometheus e o tempo do cenário web no Zabbix. |
| 6. Erros da API | `caos '{"latencia_ms":0,"taxa_erro":0.2}'` | `caos '{"latencia_ms":0,"taxa_erro":0}'` | Veja respostas 500 no RED e no Loki. A sonda HTTP consulta `/produtos` e pode falhar quando pegar um desses erros, consumindo o orçamento de disponibilidade. |
| 7. DNS | `sudo docker stop clab-cafeplanalto-dns` | `make restaurar-dns` | Veja a sonda DNS com `probe_success=0`, a checagem `net.dns` no Zabbix e a consulta do nome da loja a partir da filial falhando. |

Para a queda do roteador da filial usada no novo barema, execute
`sudo docker stop clab-cafeplanalto-r-filial` e recupere com
`make restaurar-filial`. O alvo remove o nó parado e o Containerlab o recria
com os enlaces e as rotas estáticas da WAN.

No caso da API, defina primeiro a função `caos` conforme a seção **Ensaiar lentidão e erros da API**. A regra de erros fica acima do limite por 15 segundos. Para erros aleatórios, o RED e o Loki podem mostrar o efeito antes que uma sondagem capture uma falha.

`make restaurar-db`, `make restaurar-dns` e `make restaurar-filial` devem ser usados após o `docker stop` do cenário. Eles retiram só o contêiner parado e deixam o Containerlab recriar o nó e seus enlaces. O volume do PostgreSQL mantém os pedidos. Use os mesmos parâmetros de Docker e de Alertmanager empregados na subida. Após cada recuperação, rode `make check` e confira as novas amostras nas duas ferramentas.

O Prometheus fica em `172.20.99.20`, na LAN de Gerência. A cada 15 segundos ele lê `/metrics` da API em `172.20.10.21:8000`, usando a interface `eth1` e o roteador da matriz. Abra `http://127.0.0.1:9090/targets` e confira o job `api` e os demais alvos. Na tela de consulta, `up{job="api"}` deve retornar `1`.

## Topologia atual

```mermaid
flowchart LR
    Cliente["cliente-carga · 172.20.20.20"] --- Filial["LAN Filial · 172.20.20.0/24"]
    Filial --- RF["r-filial"]
    RF ---|"WAN · 10.0.0.2 ↔ 10.0.0.1"| RM["r-matriz"]
    RM --- Servicos["LAN Serviços · 172.20.10.0/24"]
    RM --- Gerencia["LAN Gerência · 172.20.99.0/24"]
    Servicos --- DNS["dns · 172.20.10.10"]
    Servicos --- Web["web / loja · 172.20.10.20"]
    Servicos --- API["api · 172.20.10.21"]
    Servicos --- DB["db · 172.20.10.22"]
    Gerencia --- ZServer["zabbix-server · 172.20.99.10"]
    Gerencia --- ZWeb["zabbix-web · 172.20.99.11"]
    Gerencia --- ZDB["zabbix-db · 172.20.99.12"]
    Gerencia --- Prometheus["prometheus · 172.20.99.20"]
```

| Segmento | Rede | Gateway ou extremos |
| --- | --- | --- |
| Serviços | 172.20.10.0/24 | r-matriz 172.20.10.1 |
| Gerência | 172.20.99.0/24 | r-matriz 172.20.99.1 |
| Filial | 172.20.20.0/24 | r-filial 172.20.20.1 |
| WAN | 10.0.0.0/30 | r-matriz 10.0.0.1, r-filial 10.0.0.2 |
| Gerência fora de banda | 172.30.0.0/24 | Docker, via eth0 |

| Nó | Destino | Próximo salto |
| --- | --- | --- |
| r-matriz | 172.20.20.0/24 | 10.0.0.2 |
| r-filial | 172.20.10.0/24 e 172.20.99.0/24 | 10.0.0.1 |
| Hosts das LANs | 172.20.0.0/16 e 10.0.0.0/30 | Gateway .1 da LAN |

As rotas conectadas /24 têm preferência sobre a rota agregada /16. Assim, o host fala diretamente com vizinhos da própria LAN e envia o tráfego para as demais LANs pelo gateway. Isso mantém as sondagens da filial dependentes da WAN. Use os endereços da rede de dados nos alvos das ferramentas.

## Organização do repositório

| Local | Conteúdo |
| --- | --- |
| [`cafeplanalto.clab.yml`](cafeplanalto.clab.yml) e [`Makefile`](Makefile) | Topologia, endereçamento, rotas, implantação e testes básicos |
| [`imagens/`](imagens/) e [`loja/`](loja/) | Dockerfile, API, PostgreSQL, carga k6 e interface da loja |
| [`configs/zabbix/`](configs/zabbix/) | Provisionamento, notificações e templates exportados |
| [`configs/prometheus/`](configs/prometheus/), [`configs/alertmanager/`](configs/alertmanager/) e [`configs/grafana/`](configs/grafana/) | Coletas, sondas, regras, notificações e painéis provisionados |
| [`configs/loki/`](configs/loki/) e [`configs/alloy/`](configs/alloy/) | Armazenamento e coleta de logs |
| [`tests/`](tests/) e [`evidencias/`](evidencias/) | Scripts e resultados dos sete cenários do catálogo |
| [`output/pdf/`](output/pdf/) | Relatório técnico final |
