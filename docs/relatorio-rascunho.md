# Rascunho do relatório — Café Planalto

Este documento reúne dados preliminares. Não é o relatório final de entrega: faltam os resultados com o Zabbix, medições comparativas de consumo, canal real de alerta e revisão da dupla.

## Objetivo e arquitetura

A infraestrutura representa uma loja com matriz e filial ligadas por WAN. A matriz mantém DNS, proxy web, API e PostgreSQL na LAN 172.20.10.0/24 e os serviços de monitoramento na LAN 172.20.99.0/24. A filial usa a LAN 172.20.20.0/24, com cliente de carga e sonda blackbox. Os roteadores se comunicam pela rede 10.0.0.0/30 e usam rotas estáticas. A rede 172.30.0.0/24 é de gerência fora de banda e não deve ser usada para as coletas avaliadas.

O diagrama e a tabela de rotas devem acompanhar a versão final da topologia no README. Na verificação anterior da infraestrutura, o traceroute da filial à loja passou por 172.20.20.1 e 10.0.0.1.

## Decisões de monitoramento

O Prometheus coleta a API e os exporters pelas redes de dados. O blackbox exporter, situado na filial, mede HTTP, DNS e ICMP; assim, a observação da filial depende do enlace WAN. O Grafana recebe dados do Prometheus e logs do Loki, alimentado pelo Alloy. O Alertmanager agrupa alertas. A configuração, os dashboards e as regras fazem parte do repositório.

O painel RED apresenta taxa de requisições, taxa de erros e duração. O painel USE apresenta utilização, saturação e erros; o kernel compartilhado significa que medidas de CPU do node_exporter devem ser interpretadas como métricas da VM. O cAdvisor fornece informações individuais dos contêineres. Os sinais considerados são métricas e logs; traces são bônus e não foram implementados nesta etapa.

## SLOs preliminares

1. Disponibilidade da loja vista pela filial de pelo menos 99,5% em uma janela de 24 horas, medida pela sonda HTTP. O orçamento de erro corresponde a 0,5% das avaliações da janela. A falta da sonda é tratada como falha.
2. Pelo menos 95% das requisições de catálogo e pedidos concluídas pela API em até 300 ms em 24 horas, calculado pelo histograma da API. O orçamento corresponde aos 5% de requisições que podem exceder o limite. Esta medição não inclui a WAN.

As metas são hipóteses iniciais para o laboratório, que devem ser revisadas e justificadas pela dupla. Quando ainda não há 24 horas de amostras, os valores refletem somente o período disponível.

## Resultados preliminares de falhas

Os resultados detalhados dos sete cenários estão em `observabilidade-em-andamento.md`. Em resumo, foram observadas a perda da sonda com a queda da WAN e a remoção de rota; duração HTTP em torno de 0,91 s com atraso/perda; falha da sonda HTTP com o banco parado; aumento de p95 para 0,99 s com a API lenta; aumento de 5xx com erros simulados; e falha da sonda DNS quando o servidor foi parado. O alerta de erros chegou ao Alertmanager e resolveu depois da recuperação; a entrega em canal externo ainda precisa ser testada.

## Comparação e recomendação — completar após o Zabbix

Registrar para cada falha os horários, evidências e recuperação nas duas ferramentas. Comparar modelos de coleta, facilidade de configuração, rede, aplicação, alertas e consumo de recursos a partir de medições reais. A recomendação final à diretoria depende desses resultados e ainda não foi determinada.
