"""Calendário legislativo: qual legislatura vale numa data e quais anos ainda
recebem dados atrasados. Fonte única para a ingestão diária (antes havia "57"
fixo em quatro lugares, que em 1º/fev/2027 passaria a ingerir a legislatura
errada sem erro nenhum).

Fatos usados:
  • a legislatura dura 4 anos e começa em 1º de FEVEREIRO (55ª: 2015-02-01;
    56ª: 2019-02-01; 57ª: 2023-02-01; 58ª: 2027-02-01). Vale para as duas casas;
  • despesa (CEAP/CEAPS) e autoria de proposição continuam chegando para o ano
    anterior nos primeiros meses do ano seguinte (prazo de reembolso e cadastro
    atrasado). Ingerir só o "ano corrente" em janeiro perdia esse rabo.
"""

from __future__ import annotations

import sys
from datetime import date, datetime, timezone

INICIO_55 = 2015
MESES_DE_CARENCIA = 3


def legislatura_vigente(d: date) -> int:
    """Legislatura em exercício na data `d` (troca em 1º/fev do ano de posse)."""
    ano_efetivo = d.year if d.month >= 2 else d.year - 1
    if ano_efetivo < INICIO_55:
        raise ValueError(f"{d}: anterior à 55ª legislatura — fora do escopo")
    return 55 + (ano_efetivo - INICIO_55) // 4


def anos_abertos(d: date, meses_de_carencia: int = MESES_DE_CARENCIA) -> list[int]:
    """Anos que ainda recebem dados na data `d`: o corrente e, nos primeiros
    `meses_de_carencia` meses, também o anterior."""
    if d.month <= meses_de_carencia:
        return [d.year - 1, d.year]
    return [d.year]


def _hoje() -> date:
    return datetime.now(timezone.utc).date()


if __name__ == "__main__":  # para os workflows: python -m pipeline.legislatura anos|vigente
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "vigente":
        print(legislatura_vigente(_hoje()))
    elif cmd == "anos":
        print(" ".join(str(a) for a in anos_abertos(_hoje())))
    else:
        raise SystemExit("uso: python -m pipeline.legislatura vigente|anos")
