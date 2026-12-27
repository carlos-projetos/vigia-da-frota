"""Modelos de domínio (sem dependências externas)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional


class Nivel(str, Enum):
    OK = "OK"
    OBSERVAR = "OBSERVAR"
    ALERTA = "ALERTA"
    CRITICO = "CRITICO"

    @property
    def ordem(self) -> int:
        return {"OK": 0, "OBSERVAR": 1, "ALERTA": 2, "CRITICO": 3}[self.value]


@dataclass(frozen=True)
class Leitura:
    """Uma leitura de telemetria/checklist de um ativo num instante.

    Campos opcionais ausentes = sensor não instalado ou sem dado; o motor
    nunca inventa valor para sensor ausente.
    """

    ativo: str
    instante: datetime
    tipo: str = "ativo"
    horas: Optional[float] = None          # horímetro acumulado
    vibracao_mm_s: Optional[float] = None  # velocidade RMS
    temperatura_c: Optional[float] = None
    rpm: Optional[float] = None
    carga_pct: Optional[float] = None
    velocidade_kmh: Optional[float] = None
    consumo_l_h: Optional[float] = None
    pressao_oleo_bar: Optional[float] = None
    # Análise de óleo (laboratório)
    ferro_ppm: Optional[float] = None
    cobre_ppm: Optional[float] = None
    silicio_ppm: Optional[float] = None
    viscosidade_desvio_pct: Optional[float] = None
    tan: Optional[float] = None
    tbn: Optional[float] = None
    iso4406: Optional[str] = None          # ex.: "19/17/14"
    horas_no_oleo: Optional[float] = None
    regime: Optional[str] = None           # preenchido na ingestão/motor
    fonte: str = "csv"

    def valor(self, campo: str) -> Optional[float]:
        v = getattr(self, campo, None)
        return float(v) if isinstance(v, (int, float)) else None

    def para_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["instante"] = self.instante.isoformat()
        return d


@dataclass
class Evidencia:
    regra: str
    descricao: str
    contribuicao: float  # pontos no score 0-100
    valor: Optional[float] = None
    referencia: Optional[float] = None


@dataclass
class Alerta:
    ativo: str
    tipo: str
    nivel: Nivel
    score: float
    causa_provavel: str
    acao_recomendada: str
    regime: str
    instante: datetime
    evidencias: list[Evidencia] = field(default_factory=list)
    qualidade: list[str] = field(default_factory=list)  # problemas de sensor/dado
    metricas: dict[str, Optional[float]] = field(default_factory=dict)

    def para_dict(self) -> dict[str, Any]:
        return {
            "ativo": self.ativo,
            "tipo": self.tipo,
            "nivel": self.nivel.value,
            "score": round(self.score, 1),
            "causa_provavel": self.causa_provavel,
            "acao_recomendada": self.acao_recomendada,
            "regime": self.regime,
            "instante": self.instante.isoformat(),
            "evidencias": [asdict(e) for e in self.evidencias],
            "qualidade": list(self.qualidade),
            "metricas": self.metricas,
        }


@dataclass
class OrdemServico:
    numero: str
    ativo: str
    tipo: str
    prioridade: str          # P1..P4
    titulo: str
    descricao: str
    prazo_horas: int
    peca_provavel: str
    responsavel: str
    status: str = "ABERTA"
    criada_em: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    score_origem: float = 0.0

    def para_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["criada_em"] = self.criada_em.isoformat()
        return d
