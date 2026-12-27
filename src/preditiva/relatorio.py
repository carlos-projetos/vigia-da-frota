"""Dashboard HTML autocontido e exportações JSON/CSV do Vigia da Frota."""
from __future__ import annotations

import csv
import html
import io
import json
from collections import Counter
from pathlib import Path

from .modelos import Alerta, Nivel, OrdemServico

_CORES = {Nivel.OK: "#22c55e", Nivel.OBSERVAR: "#eab308",
          Nivel.ALERTA: "#f97316", Nivel.CRITICO: "#ef4444"}


def dashboard_html(alertas: list[Alerta], ordens: list[OrdemServico] | None = None,
                   titulo: str = "Vigia da Frota") -> str:
    ordens = ordens or []
    contagem = Counter(a.nivel for a in alertas)
    kpis = "".join(
        f'<div class="kpi"><b style="color:{_CORES[n]}">{contagem.get(n, 0)}</b><span>{n.value}</span></div>'
        for n in (Nivel.CRITICO, Nivel.ALERTA, Nivel.OBSERVAR, Nivel.OK))
    linhas = ""
    for a in alertas:
        evid = "<br>".join(html.escape(e.descricao) for e in a.evidencias[:3]) or "—"
        qual = "<br>".join(html.escape(q) for q in a.qualidade) or "—"
        linhas += (
            f'<tr data-nivel="{a.nivel.value}"><td><b>{html.escape(a.ativo)}</b><br>'
            f'<small>{html.escape(a.tipo)} · {html.escape(a.regime)}</small></td>'
            f'<td><span class="badge" style="background:{_CORES[a.nivel]}">{a.nivel.value}</span>'
            f'<div class="barra"><i style="width:{a.score:.0f}%;background:{_CORES[a.nivel]}"></i></div>'
            f'{a.score:.0f}/100</td>'
            f'<td>{html.escape(a.causa_provavel)}<br><small>{evid}</small></td>'
            f'<td>{html.escape(a.acao_recomendada)}</td><td><small>{qual}</small></td></tr>')
    linhas_os = "".join(
        f"<tr><td>{html.escape(o.numero)}</td><td>{html.escape(o.ativo)}</td>"
        f"<td>{o.prioridade}</td><td>{html.escape(o.titulo)}</td>"
        f"<td>{o.prazo_horas}h</td><td>{html.escape(o.peca_provavel)}</td>"
        f"<td>{o.status}</td></tr>" for o in ordens) or \
        '<tr><td colspan="7">Nenhuma OS gerada.</td></tr>'
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(titulo)} — Manutenção Preditiva</title>
<style>
body{{font-family:system-ui,Arial,sans-serif;margin:0;background:#0f172a;color:#e2e8f0}}
main{{max-width:1200px;margin:auto;padding:20px}}
h1{{margin:4px 0}} .sub{{color:#94a3b8}}
.kpis{{display:flex;gap:12px;flex-wrap:wrap;margin:16px 0}}
.kpi{{background:#1e293b;border-radius:12px;padding:14px 20px;text-align:center}}
.kpi b{{font-size:30px;display:block}} .kpi span{{color:#94a3b8;font-size:12px}}
table{{width:100%;border-collapse:collapse;background:#1e293b;border-radius:12px;overflow:hidden}}
td,th{{padding:10px;border-bottom:1px solid #334155;text-align:left;vertical-align:top}}
small{{color:#94a3b8}} .badge{{color:#0f172a;font-weight:700;border-radius:99px;padding:2px 10px;font-size:12px}}
.barra{{height:6px;background:#334155;border-radius:99px;margin:6px 0;width:90px}}
.barra i{{display:block;height:6px;border-radius:99px}}
select,input{{background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:8px;padding:8px}}
@media(max-width:700px){{td,th{{padding:7px;font-size:13px}}}}
</style></head><body><main>
<h1>🛡️ {html.escape(titulo)}</h1>
<p class="sub">Manutenção preditiva de frota agro/indústria · anomalia ≠ diagnóstico definitivo ·
dados sintéticos na demonstração · validar em piloto com OS rotulada e inspeção.</p>
<div class="kpis">{kpis}</div>
<p><label>Nível <select id="filtro" onchange="filtrar()">
<option value="">Todos</option><option>CRITICO</option><option>ALERTA</option>
<option>OBSERVAR</option><option>OK</option></select></label>
<input id="busca" placeholder="Buscar ativo/causa…" oninput="filtrar()"></p>
<table id="alertas"><tr><th>Ativo</th><th>Risco</th><th>Causa provável / evidências</th>
<th>Ação</th><th>Qualidade do dado</th></tr>{linhas}</table>
<h2>Ordens de serviço geradas</h2>
<table><tr><th>Número</th><th>Ativo</th><th>Prioridade</th><th>Título</th>
<th>Prazo</th><th>Peça provável</th><th>Status</th></tr>{linhas_os}</table>
<p class="sub">Vigia da Frota · código original · autor: Carlos Eduardo Azevedo Rodrigues (GTI/UNIFRAN 2017)</p>
</main><script>
function filtrar(){{const n=document.getElementById('filtro').value;
const q=document.getElementById('busca').value.toLowerCase();
document.querySelectorAll('#alertas tr[data-nivel]').forEach(tr=>{{
tr.style.display=(!n||tr.dataset.nivel===n)&&tr.textContent.toLowerCase().includes(q)?'':'none'}})}}
</script></body></html>"""


def alertas_json(alertas: list[Alerta]) -> str:
    return json.dumps([a.para_dict() for a in alertas], ensure_ascii=False, indent=2)


def ordens_json(ordens: list[OrdemServico]) -> str:
    return json.dumps([o.para_dict() for o in ordens], ensure_ascii=False, indent=2)


def alertas_csv(alertas: list[Alerta]) -> str:
    buf = io.StringIO()
    campos = ["ativo", "tipo", "nivel", "score", "regime", "causa_provavel",
              "acao_recomendada", "vibracao_mm_s", "temperatura_c", "ferro_ppm"]
    w = csv.DictWriter(buf, fieldnames=campos)
    w.writeheader()
    for a in alertas:
        w.writerow({"ativo": a.ativo, "tipo": a.tipo, "nivel": a.nivel.value,
                    "score": a.score, "regime": a.regime,
                    "causa_provavel": a.causa_provavel,
                    "acao_recomendada": a.acao_recomendada,
                    "vibracao_mm_s": a.metricas.get("vibracao_mm_s"),
                    "temperatura_c": a.metricas.get("temperatura_c"),
                    "ferro_ppm": a.metricas.get("ferro_ppm")})
    return buf.getvalue()


def salvar(texto: str, caminho: str | Path) -> Path:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(texto, encoding="utf-8")
    return caminho
