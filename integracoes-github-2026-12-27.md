# Integrações GitHub — 27/12/2026

## VLibras (incorporado local, testado presença)
Widget oficial gratuito inserido antes de `</body>` em: Círculo Azul (atualizado + deploy guardado), X da Questão (3 cópias), Parque das Palavras (2), Liga Antes (3), Olhômetro, Carlos Links e Elo da Diária (public). Avatar automático; não substitui intérprete humano; legenda completa continua regra.

## axe-core (teste executado)
axe-core + jsdom, violações na tela inicial estática:
- Carlos Links 0 · Olhômetro 0 · Elo 0
- Liga Antes 1 (region) · X da Questão 1 (region) · Círculo Azul 1 (region x7)
- Parque das Palavras 2 (label-content-name-mismatch, region x5)
Region = conteúdo fora de landmark; correção fina pendente de rodada própria. Axe não prova acessibilidade completa nem som/voz no aparelho.

## Querido Diário (incorporado no Olhômetro)
Seção de busca na API pública `api.queridodiario.ok.org.br/gazettes?territory_ids=5006200` (Nova Andradina), com fallback honesto se API fora/cidade sem cobertura. Terminal local não alcançou a API (curl 000); validar no navegador após publicar.

## PyOD (incorporado opcional no Vigia da Frota)
`src/preditiva/pyod_opcional.py`: ECOD/COPOD/IsolationForest como segunda opinião; núcleo zero-dependência intacto. Experimento: 60 normais + 3 anomalias plantadas — os 3 métodos colocaram as 3 plantadas no top 3. Suíte Vigia 19/19 OK. PyOD 3.6.10 em `~/workspace/.venv-pyod`.

## Sponsors / colaboração (preparado, publicação pendente)
`.github/FUNDING.yml` (github: carlos-projetos) + `CONTRIBUTING.md` nos projetos sociais e Vigia. **Não publicado**: `gh` sem login nesta máquina e Sponsors exige cadastro da conta no programa antes do botão funcionar. Publicar = Carlos entrar no GitHub (ou autorizar sessão) + cadastrar Sponsors; aí subir arquivos e republicar sites nos mesmos links (Netlify antigo sem crédito até 20/01/2027; X/Liga dependem login Netlify novo).
