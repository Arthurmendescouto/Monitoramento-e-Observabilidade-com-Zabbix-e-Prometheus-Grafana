# Histórico técnico dos ensaios

Este arquivo registra rodadas preliminares. O [relatório final](../output/pdf/Relatorio_Cafe_Planalto.pdf) usa as [evidências da rodada de entrega](../evidencias/ensaio-integrado.json).

O laboratório implementa Prometheus, Alertmanager, Grafana, Loki, Alloy, cAdvisor, node_exporter nos quatro servidores Linux e exporters de Nginx e PostgreSQL. A sonda blackbox fica na filial. Na validação inicial, todos os alvos estavam UP, `nginx_up` e `pg_up` responderam 1 e o Loki apresentou rótulos de contêineres, incluindo a API. Após atualizar o cAdvisor e montar o socket do containerd, o Prometheus identificou 17 contêineres do laboratório individualmente.

O Grafana carrega dashboards provisionados de aplicação (RED), infraestrutura (USE), negócio, logs e SLOs. No gráfico de erros existe um link para o painel de logs no período selecionado. Os dados de CPU do node_exporter representam o kernel compartilhado da VM; cAdvisor fornece dados por contêiner.

## SLOs propostos

- Disponibilidade de 99,5% em 24 horas, medida pelo sucesso da sonda HTTP da filial. A ausência de amostra da sonda é contabilizada como falha. A janela inicial contém apenas os dados já observados, não um histórico completo de 24 horas.
- Pelo menos 95% das requisições de catálogo e pedido processadas em até 300 ms em 24 horas, medido no histograma da API. Esse tempo não inclui a WAN. Isso corresponde à meta de p95 até 300 ms sobre essas requisições.
- O orçamento restante é limitado ao intervalo de 0% a 100%; após esgotado, o painel indica 0%, mesmo que o SLO tenha sido violado por uma margem maior.

## Ensaio preliminar no Prometheus

Em 2 de dezembro de 2026, `tests/ensaio_prometheus.py` observou, com recuperação da loja após cada cenário:

| Falha | Sinal observado |
|---|---|
| WAN desligada | `up{job="blackbox-exporter"}` igual a 0; retornou a 1 após restaurar a interface e as rotas. |
| Rota removida | Sonda ficou indisponível; voltou após restaurar a rota. |
| Latência e perda na WAN | `probe_duration_seconds` HTTP observado em aproximadamente 0,91 s. |
| Banco parado | `probe_success` HTTP igual a 0; o laboratório foi reconstruído para restaurar os enlaces do nó. |
| API lenta | Uma repetição isolada observou requisição direta de 1,04 s e p95 recente de 0,99 s. |
| Erros na API | Taxa de respostas 5xx da loja ficou acima de zero. |
| DNS parado | `probe_success` DNS igual a 0; o laboratório foi reconstruído para restaurar os enlaces do nó. |

O alerta de erros chegou ao Alertmanager e foi resolvido após a recuperação da API. Uma consulta LogQL encontrou os erros simulados no Loki, e o Grafana carregou o link para o painel de logs; o clique precisa ser verificado na interface. O teste anterior verifica sinais e recuperação, mas não substitui a demonstração das duas ferramentas nem prova por si só notificações externas. Ao derrubar `r-filial:eth1`, o kernel remove as duas rotas estáticas que usam o próximo salto da WAN; ao restaurar a interface, é preciso restaurar essas rotas. `make recuperar` recria toda a topologia preservando os volumes. Reiniciar isoladamente um contêiner não recria seus enlaces veth.

## Pendente antes da entrega

- Repetir a verificação da mensagem de recuperação nos canais reais de e-mail.
- Validar o clique do link de métricas para logs no Grafana e conferir visualmente os gráficos USE/cAdvisor com dados reais.
- Verificar a reconstrução em outro computador seguindo o README e confirmar a apresentação com o professor.

## Integração e ensaios de 3 de dezembro

Os ensaios observaram sinais nas duas plataformas para queda da WAN, remoção de rota, latência e perda na WAN, banco parado, API lenta, erros da API e DNS parado. Os resultados das seis últimas falhas e a recuperação da sonda estão em `evidencias/ensaio-integrado.json`. Na queda da WAN, a sonda ficou indisponível em 15,8 s, o Zabbix detectou o problema em 36,0 s e o alerta do Prometheus passou a firing em 91,1 s; os tempos variam com os intervalos de coleta.

O recebimento de uma mensagem de teste de cada plataforma foi confirmado pela dupla. O Zabbix usa o mesmo serviço SMTP configurado localmente para o Alertmanager, com configurações independentes e credenciais fora do repositório. A confirmação da mensagem de recuperação ainda deve ser repetida.
