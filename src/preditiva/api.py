"""API HTTP JSON do Vigia da Frota (somente biblioteca padrão).

Endpoints: GET /saude · GET /alertas · GET /ativos · GET /os ·
GET /dashboard · POST /analisar (CSV ou JSON de leituras).
Sem autenticação: uso local/piloto atrás de rede controlada. Não expor
direto na internet sem proxy com autenticação/TLS.
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from .ingestao import ErroIngestao, ler_csv_texto, ler_json_texto
from .modelos import Alerta, Leitura, OrdemServico
from .motor import MotorPreditivo
from .relatorio import dashboard_html


class Estado:
    def __init__(self, leituras: list[Leitura] | None = None):
        self.motor = MotorPreditivo()
        self.leituras: list[Leitura] = leituras or []
        self.alertas: list[Alerta] = []
        self.ordens: list[OrdemServico] = []
        if self.leituras:
            self.recalcular()

    def recalcular(self) -> None:
        self.alertas = self.motor.analisar(self.leituras)
        self.ordens = self.motor.gerar_ordens(self.alertas)

    def resumo(self) -> dict[str, Any]:
        from collections import Counter
        return {"servico": "Vigia da Frota", "ativos": len(self.alertas),
                "leituras": len(self.leituras),
                "niveis": dict(Counter(a.nivel.value for a in self.alertas)),
                "ordens_abertas": len(self.ordens)}


def criar_servidor(estado: Estado, host: str = "127.0.0.1", porta: int = 8765) -> ThreadingHTTPServer:
    class Manipulador(BaseHTTPRequestHandler):
        def _json(self, obj: Any, status: int = 200) -> None:
            corpo = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)

        def do_GET(self) -> None:  # noqa: N802
            rota = self.path.split("?")[0].rstrip("/") or "/"
            if rota in ("/", "/saude"):
                self._json({"ok": True, **estado.resumo()})
            elif rota == "/alertas":
                self._json([a.para_dict() for a in estado.alertas])
            elif rota == "/ativos":
                self._json([{"ativo": a.ativo, "tipo": a.tipo, "nivel": a.nivel.value,
                             "score": a.score} for a in estado.alertas])
            elif rota == "/os":
                self._json([o.para_dict() for o in estado.ordens])
            elif rota == "/dashboard":
                corpo = dashboard_html(estado.alertas, estado.ordens).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(corpo)))
                self.end_headers()
                self.wfile.write(corpo)
            else:
                self._json({"erro": "rota não encontrada"}, 404)

        def do_POST(self) -> None:  # noqa: N802
            rota = self.path.split("?")[0].rstrip("/")
            if rota != "/analisar":
                self._json({"erro": "rota não encontrada"}, 404)
                return
            tamanho = int(self.headers.get("Content-Length") or 0)
            if tamanho <= 0 or tamanho > 20_000_000:
                self._json({"erro": "corpo vazio ou acima de 20 MB"}, 400)
                return
            texto = self.rfile.read(tamanho).decode("utf-8-sig", errors="replace")
            try:
                if texto.lstrip().startswith(("[", "{")):
                    leituras, erros = ler_json_texto(texto)
                else:
                    leituras, erros = ler_csv_texto(texto)
            except (ErroIngestao, json.JSONDecodeError) as exc:
                self._json({"erro": str(exc)}, 400)
                return
            if not leituras:
                self._json({"erro": "nenhuma leitura válida", "erros": erros}, 400)
                return
            estado.leituras = leituras
            estado.recalcular()
            self._json({"ok": True, "erros_ingestao": erros, **estado.resumo(),
                        "alertas": [a.para_dict() for a in estado.alertas]})

        def log_message(self, *_args: Any) -> None:
            pass

    return ThreadingHTTPServer((host, porta), Manipulador)


def servir(leituras: list[Leitura], host: str = "127.0.0.1", porta: int = 8765) -> None:
    servidor = criar_servidor(Estado(leituras), host, porta)
    print(f"Vigia da Frota em http://{host}:{porta}  (/saude /alertas /os /dashboard)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        servidor.shutdown()
