# Vigia da Frota — Metodologia, limites e piloto

## Problema → solução

| Problema real | Solução no Vigia da Frota |
|---|---|
| Rolamento falha por lubrificação/contaminação | Vibração + metal no óleo (taxa ppm/1.000h) + temperatura cruzados |
| Poeira entrando (filtro/vedação) desgasta motor | Silício alto + ferro subindo → causa de contaminação externa |
| Falso alarme em partida/troca de operação | Baseline por regime; marcha lenta não contamina operação |
| Sensor solto/morto gera alerta falso | Monitoramento do monitoramento: travado, fora de faixa, salto isolado |
| Alerta sem ação vira ruído | Alerta gera OS com prioridade, prazo, peça provável, responsável |
| Poucas falhas rotuladas p/ treinar ML | Anomalia + regras físicas explicáveis antes de qualquer modelo |
| Óleo degradado passa batido | Viscosidade ±10/20%, TAN≥TBN, ISO 4406, taxa de metais |

## Fluxo

Ingestão validada → regime → qualidade do dado → baseline mediana/MAD por
ativo+regime → anomalia (z robusto + CUSUM/EWMA + limiar absoluto) → óleo →
diagnóstico por regras → score explicável → OS → dashboard/API.

## Score e níveis

Score 0–100 = soma das evidências nomeadas (teto 100). Níveis:
OK <25 · OBSERVAR 25–44 (OS P3/30d) · ALERTA 45–69 (P2/7d) ·
CRITICO ≥70 (P1/24h). Cada evidência carrega regra, descrição, valor e
referência — auditável pelo PCM.

## O que NÃO faz (ainda)

- **RUL/prazo de falha**: exige histórico de falhas rotulado; sem isso seria chute.
- **Diagnóstico fechado de rolamento/engrenagem**: exige espectro/envelope
  (BPFO/BPFI, 1×/2×, harmônicos). Hoje aponta família provável + inspeção.
- **Integração CAN/ISOBUS/OPC UA**: entrada atual é CSV/JSON/API; coletor é etapa de piloto.
- **ML supervisionado**: só com ≥20–30 eventos rotulados do mesmo modo de falha,
  validação por ativo e por tempo (sem vazamento).

## Piloto recomendado (12–16 semanas)

1. Uma família homogênea crítica (ex.: um modelo de trator/colhedora), 20–60 ativos.
2. Auditar ~200 OS antigas: modo × mecanismo × causa; lista controlada de códigos.
3. Coleta: telemetria existente + checklist digital + óleo laboratorial.
4. Detecção em sombra com orçamento de alertas (precisão antes de volume).
5. Operação assistida: alerta → OS → inspeção confirma/refuta → rótulo volta.
6. Sucesso = precisão do alerta, antecedência útil, parada evitada, adoção —
   não "acurácia". Critério de parada se dado/regime/rótulo inviabilizarem.

## Segurança

Sem dependências, sem `eval/exec/subprocess`, sem segredo hardcoded, escape
de HTML no dashboard, API em localhost por padrão com limite de corpo
(20 MB) e erros sem stack trace. Produção exige proxy com autenticação/TLS,
backup e controle de acesso por papel.

Autor: Carlos Eduardo Azevedo Rodrigues — GTI/UNIFRAN 2017.
