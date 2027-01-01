# Vigia da Frota — Relatório de Teste de Mesa (simulado)

**Resultado: 18/18 cenários aprovados.**

Teste de mesa simulado executado contra o código real (`scripts/teste_mesa.py`). Personas e cenários são simulados: não substitui teste com usuário real, telemetria real nem piloto com OS rotulada. Dados sintéticos.

## Usabilidade

| Cenário | Resultado | Evidência |
|---|---|---|
| PCM: demo em 1 comando gera dashboard/alertas/OS | ✅ PASS | 30 ativos, 12 OS, dashboard 18 KB autocontido |
| Gestor: KPIs por nível + filtro/busca no dashboard | ✅ PASS | KPIs, select de nível e busca presentes |
| Operador: alerta diz causa, evidência e ação (não só número) | ✅ PASS | causa+ação em 100% dos alertas; evidências nomeadas nos não-OK: 12/12 |
| Planilha pt-BR (; e vírgula decimal) importa sem converter | ✅ PASS | vibração lida=2.5 |

## Confiabilidade

| Cenário | Resultado | Evidência |
|---|---|---|
| Falso positivo em frota saudável simulada (20 ativos) | ✅ PASS | 0/20 em ALERTA/CRITICO |
| Lead time: alerta antes da vibração severa (7,1 mm/s) | ✅ PASS | alerta no dia 25, severo no dia 50 (antecedência 25 dias no cenário) |
| Troca de regime não gera falso alerta | ✅ PASS | nível=OK score=0 |
| Ativo novo com 2 leituras: sem baseline inventado | ✅ PASS | nível=OK |
| Desempenho: 200 ativos × 365 dias (73 mil leituras) | ✅ PASS | 2.40s para gerar+analisar 73000 leituras |
| Determinismo: mesma entrada → mesmo resultado | ✅ PASS | scores idênticos em 2 execuções |
| CSV com 1/3 de linhas ruins: aproveita o válido e reporta | ✅ PASS | 200 válidas, 100 erros reportados com linha |

## Segurança

| Cenário | Resultado | Evidência |
|---|---|---|
| XSS: nome de ativo malicioso é escapado no dashboard | ✅ PASS | script injetado não aparece cru |
| Sem eval/exec/subprocess/os.system no código-fonte | ✅ PASS | varredura estática limpa |
| Sem segredo/senha/token hardcoded | ✅ PASS | varredura estática limpa |
| API sobe em localhost por padrão (não expõe na rede) | ✅ PASS | bind padrão 127.0.0.1; sem autenticação = só rede controlada (documentado) |
| API: rota desconhecida responde 404 sem vazar stack | ✅ PASS | 404 limpo |
| API: POST inválido responde 400 sem traceback | ✅ PASS | erro tratado, sem stack trace |
| API: corpo acima de 20 MB é rejeitado | ✅ PASS | limite de tamanho aplicado |

## Limites conhecidos

- API sem autenticação/TLS: uso local ou atrás de proxy controlado.
- Score por regras/baseline: anomalia ≠ diagnóstico; sem espectro, causa é família provável.
- Limiares genéricos: ajustar por classe de máquina/fabricante no piloto.
- Falso positivo/lead time medidos em cenário sintético, não em frota real.

Autor: Carlos Eduardo Azevedo Rodrigues — GTI/UNIFRAN 2017.
