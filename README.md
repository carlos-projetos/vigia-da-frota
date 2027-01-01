# 🛡️ Vigia da Frota

> **Autor:** Carlos Eduardo Azevedo Rodrigues — Nova Andradina–MS. **O que é:** manutenção preditiva de frota agro/indústria em Python, com dados sintéticos de demonstração.

**Manutenção preditiva de frota agro/indústria em Python** — telemetria,
baseline por regime, anomalia explicável, diagnóstico por regras físicas,
análise de óleo e alerta que vira ordem de serviço.

Código original, sem dependências externas (só biblioteca padrão do
Python ≥ 3.10). Engenharia reversa apenas **funcional**, a partir de funções
públicas observáveis de plataformas de telemetria/central de inteligência
(ativos, alertas, causa provável, ação/OS). Nenhum código, marca, layout ou
dado proprietário foi copiado.

Autor: **Carlos Eduardo Azevedo Rodrigues** — Gestão da Tecnologia da
Informação, UNIFRAN, 2017. Mecânico automotivo.

▶️ **Demonstração clicável (sem instalar nada):
https://carlos-projetos.github.io/carlos-links/vigia-da-frota/** — painel
do simulador, como testar em 1 minuto e limites honestos.

📖 **Manual de uso e teste: [`docs/MANUAL.md`](docs/MANUAL.md)** — o que
faz, como testar no simulador em 1 minuto, telemetria real, como ler o
resultado e limites honestos.

## Rodar em 1 comando

```bash
python3 sistema.py            # demo: dados sintéticos + dashboard + OS
```

Gera `dashboard.html`, `data/telemetria_sintetica.csv`, `alertas.json`,
`alertas.csv` e `ordens_servico.json`.

## Telemetria real

```bash
python3 sistema.py analisar telemetria.csv --saida saida/
python3 sistema.py servir --porta 8765        # API local
```

CSV aceita pt-BR (`;`, vírgula decimal, `01/09/2026`) e EN. Colunas
reconhecidas (aliases): `ativo, tipo, instante/data, horas/horímetro,
vibracao, temperatura, rpm, carga, velocidade, consumo, pressao_oleo,
ferro_ppm, cobre_ppm, silicio_ppm, viscosidade_desvio_pct, tan, tbn,
iso4406, horas_no_oleo`. Linha inválida é reportada com número e não
derruba o lote. Exemplo em `data/exemplo_telemetria.csv`.

API (localhost por padrão): `GET /saude /alertas /ativos /os /dashboard` ·
`POST /analisar` (CSV ou JSON). Sem autenticação: uso local/rede controlada.

## Arquitetura

```
src/preditiva/
  modelos.py      Leitura, Alerta, OrdemServico, Nivel
  ingestao.py     CSV/JSON, aliases pt-BR/EN, validação por linha
  qualidade.py    regime (parado/marcha lenta/operação/carga alta) + sensor
  baseline.py     mediana/MAD por ativo+regime, EWMA, CUSUM, inclinação
  oleo.py         taxa ppm/1.000h, silício, viscosidade, TAN/TBN, ISO 4406
  diagnostico.py  regras físicas → causa provável, ação, peça provável
  motor.py        score explicável 0–100, níveis, geração de OS (P1–P3)
  relatorio.py    dashboard HTML autocontido, JSON/CSV
  api.py          API HTTP JSON (stdlib)
  cli.py          demo / analisar / servir
  sintetico.py    gerador sintético determinístico (demonstração)
tests/test_vigia.py        21 testes unitários
scripts/teste_mesa.py      teste de mesa simulado → docs/RELATORIO-TESTE-MESA.md
```

## Método em resumo

1. **Regime primeiro**: partida/marcha lenta não contamina baseline de operação.
2. **Baseline robusto** mediana/MAD por ativo+regime; z robusto, CUSUM e
   inclinação enxergam deriva lenta.
3. **Limiar absoluto** de severidade (vibração 4,5/7,1 mm/s RMS, temperatura,
   pressão de óleo) como rede de segurança.
4. **Óleo como taxa** (ppm/1.000 h no óleo), não só valor absoluto.
5. **Score explicável**: cada ponto vem de evidência nomeada; anomalia ≠ diagnóstico.
6. **Alerta vira OS** com prioridade, prazo, peça provável e responsável.
7. **Qualidade do dado**: sensor travado/fora de faixa/salto isolado e
   horímetro retrocedendo viram aviso, não alerta de máquina.

Detalhe, limites e plano de piloto: `docs/METODOLOGIA.md`.

## Testes

```bash
python3 -m unittest discover -s tests -v   # 21 testes
python3 scripts/teste_mesa.py              # usabilidade/confiabilidade/segurança
```

## Limites honestos

- Demonstração usa **dados sintéticos**; não prova desempenho em frota real.
- Sem espectro de vibração, causa é **família provável** + inspeção, nunca peça condenada.
- Limiares genéricos de literatura: ajustar por classe de máquina e fabricante no piloto.
- Não promete ROI nem prazo de falha (RUL) sem histórico rotulado.
- API sem autenticação/TLS: não expor direto na internet.

## Licença de uso

Código aberto sem fins lucrativos: estudar, usar e melhorar mantendo
autoria/crédito. Proibido vender ou cobrar pelo acesso.
