"""Sistema Preditivo de Frota — código original.

Engenharia reversa apenas funcional, a partir de funções públicas observáveis
(telemetria, ativos, alertas, causa provável, ação/OS). Nenhum código, marca,
layout ou dado proprietário foi copiado.
"""
from .modelos import Leitura, Alerta, OrdemServico, Nivel
from .motor import MotorPreditivo, Configuracao

__all__ = ["Leitura", "Alerta", "OrdemServico", "Nivel", "MotorPreditivo", "Configuracao"]
__version__ = "1.0.0"
