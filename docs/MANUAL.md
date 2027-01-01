# Vigia da Frota — Manual de uso e teste

Autor: **Carlos Eduardo Azevedo Rodrigues** — Gestão da Tecnologia da
Informação, UNIFRAN, 2017. Mecânico automotivo.

Este manual explica, sem rodeio: o que o sistema faz, como testar no
simulador em 1 minuto, como testar com telemetria real, como ler o
resultado e o que ele **não** promete.

## 1. O que é

O Vigia da Frota é um sistema de **manutenção preditiva** para frota
agro e industrial, escrito em Python (só biblioteca padrão, Python ≥ 3.10,
nada para instalar).

Ele recebe leituras de telemetria — vibração, temperatura, RPM, carga,
consumo, pressão de óleo e análise de óleo — e devolve, para cada ativo:

- um **score de risco de 0 a 100**, com cada ponto explicado por uma
  evidência nomeada;
- um **nível**: OK, OBSERVAR, ALERTA ou CRÍTICO;
- a **causa provável** (família do problema, nunca peça condenada);
- a **ação recomendada**;
- uma **ordem de serviço** (P1, P2 ou P3) quando o nível sai do OK.

## 2. Como funciona por dentro

1. **Regime primeiro.** Cada leitura é classificada: parado, marcha
   lenta, operação ou carga alta. Partida e marcha lenta não contaminam
   a referência de operação — isso corta falso alarme.
2. **Baseline do próprio ativo.** Mediana e MAD por ativo + regime.
   O sistema compara a máquina com o histórico dela mesma, não com uma
   média genérica.
3. **Deriva lenta.** EWMA, CUSUM e inclinação enxergam a piora aos
   poucos, antes de estourar o limiar.
4. **Limiar absoluto de severidade.** Vibração 4,5 e 7,1 mm/s RMS,
   temperatura e pressão de óleo funcionam como rede de segurança.
5. **Óleo como taxa.** Ferro, cobre e silício em ppm por 1.000 horas no
   óleo; silício alto aponta poeira entrando (filtro/vedação);
   viscosidade, TAN/TBN e ISO 4406 completam.
6. **Qualidade do dado.** Sensor travado, fora de faixa, salto isolado e
   horímetro retrocedendo viram aviso de dado — não alerta de máquina.
7. **Diagnóstico por regras físicas.** O conjunto de evidências vira
   causa provável + ação + peça provável. Anomalia não é diagnóstico:
   sem espectro de vibração, o sistema aponta a família provável e
   manda inspecionar.

### Níveis e prazos

| Nível | Score | Ordem de serviço | Prazo |
|---|---|---|---|
| OK | abaixo de 25 | — | — |
| OBSERVAR | 25–44 | P3 | 30 dias |
| ALERTA | 45–69 | P2 | 7 dias |
| CRÍTICO | 70–100 | P1 | 24 horas |

## 3. Teste rápido no simulador (1 minuto)

Pré-requisito: Python 3.10 ou mais novo. Confira com `python3 --version`.

Na pasta do projeto:

```bash
python3 sistema.py
```

Isso roda a **demonstração**: o simulador cria uma frota fictícia de
**30 ativos durante 90 dias** (trator, colhedora, carreta, caminhão,
bomba e motor), com defeitos plantados de propósito — a cada 10
máquinas, 6 saudáveis, 2 com degradação lenta, 1 com contaminação por
poeira e 1 com falha rápida nos últimos dias. O motor analisa essa
frota como se fosse real.

Arquivos gerados:

| Arquivo | O que é |
|---|---|
| `dashboard.html` | Painel visual — abra no navegador |
| `alertas.json` / `alertas.csv` | Alertas por ativo, com evidências |
| `ordens_servico.json` | Ordens de serviço geradas |
| `data/telemetria_sintetica.csv` | Os dados que o simulador criou |

**Resultado esperado:** 30 ativos analisados e 12 ordens de serviço —
as máquinas saudáveis ficam em OK e as com defeito plantado sobem para
OBSERVAR, ALERTA ou CRÍTICO, cada uma com causa e ação.

Variações do simulador:

```bash
python3 sistema.py demo --ativos 100 --dias 180
python3 sistema.py demo --ativos 10 --dias 30 --saida saida-teste/
```

O simulador é determinístico: mesma entrada, mesmo resultado. Dá para
repetir o teste e conferir.

## 4. Teste com telemetria real (CSV)

```bash
python3 sistema.py analisar telemetria.csv --saida saida/
```

- Aceita CSV em pt-BR (`;`, vírgula decimal, data `01/09/2026`) e em
  formato EN. JSON também é aceito.
- Colunas reconhecidas (aliases): `ativo, tipo, instante/data,
  horas/horímetro, vibracao, temperatura, rpm, carga, velocidade,
  consumo, pressao_oleo, ferro_ppm, cobre_ppm, silicio_ppm,
  viscosidade_desvio_pct, tan, tbn, iso4406, horas_no_oleo`.
- Linha inválida é reportada com o número da linha e **não derruba o
  lote** — o válido é aproveitado.
- Exemplo pronto para copiar o formato: `data/exemplo_telemetria.csv`.

A saída é a mesma da demonstração: `dashboard.html`, `alertas.json`,
`alertas.csv` e `ordens_servico.json` na pasta indicada.

## 5. API local (opcional)

```bash
python3 sistema.py servir --porta 8765
```

Sobe uma API em `127.0.0.1` (só a própria máquina) com
`GET /saude /alertas /ativos /os /dashboard` e `POST /analisar`
(CSV ou JSON). Sem autenticação: uso local ou rede controlada, nunca
exposta direto na internet. Para carregar um CSV inicial:
`python3 sistema.py servir --arquivo telemetria.csv`.

## 6. Como ler o resultado

1. Abra `dashboard.html`: os KPIs mostram quantos ativos estão em cada
   nível; dá para filtrar por nível e buscar por ativo.
2. Em cada alerta, leia nesta ordem: **nível e score → evidências**
   (o que pesou, com valor e referência) **→ causa provável → ação**.
3. As ordens em `ordens_servico.json` já vêm com prioridade, prazo,
   peça provável e responsável (PCM). Alerta fora do OK vira OS;
   ativo OK não gera OS.
4. Aviso de qualidade de dado (sensor travado, horímetro retrocedendo)
   é problema de medição, não de máquina: corrija a coleta antes de
   condenar o ativo.

## 7. Testes do próprio sistema

```bash
python3 -m unittest discover -s tests -v   # 23 testes unitários
python3 scripts/teste_mesa.py              # 18 cenários simulados
```

O teste de mesa cobre usabilidade, confiabilidade e segurança:
falso positivo em frota saudável simulada (0/20), antecedência do
alerta no cenário de degradação (dia 25 contra vibração severa no
dia 50), desempenho (200 ativos × 365 dias) e segurança da API.
Relatório: `docs/RELATORIO-TESTE-MESA.md`.

## 8. Problemas comuns

| Sintoma | Causa provável | Correção |
|---|---|---|
| `python3: command not found` | Python não instalado ou fora do PATH | Instale Python ≥ 3.10; no Windows tente `python` |
| `arquivo não encontrado` | Caminho do CSV errado | Rode da pasta do projeto e confira o nome do arquivo |
| `nenhuma leitura válida` | Cabeçalho fora dos aliases ou arquivo vazio | Compare com `data/exemplo_telemetria.csv` |
| Avisos de ingestão com número de linha | Linhas ruins no CSV | Corrija as linhas citadas; o restante já foi analisado |
| Ativo novo sempre OK | Poucas leituras, sem baseline | É de propósito: sem histórico, o sistema não inventa referência |
| Dashboard não atualiza | Arquivo antigo aberto | Rode de novo e reabra `dashboard.html` da pasta de saída |

## 9. Limites honestos

- A demonstração usa **dados sintéticos**: prova que o motor funciona,
  não prova desempenho em frota real.
- Sem espectro de vibração, a causa é **família provável + inspeção**,
  nunca peça condenada.
- Limiares são genéricos de literatura: ajustar por classe de máquina e
  fabricante no piloto.
- Não promete ROI nem prazo de falha (RUL) sem histórico de falhas
  rotulado.
- Entrada atual é CSV/JSON/API. Integração CAN/ISOBUS/OPC UA é etapa de
  piloto. Plano de piloto em `docs/METODOLOGIA.md`.
- API sem autenticação/TLS: não expor direto na internet.

## 10. Licença de uso

Código aberto sem fins lucrativos: estudar, usar e melhorar mantendo
autoria/crédito. Proibido vender ou cobrar pelo acesso.
