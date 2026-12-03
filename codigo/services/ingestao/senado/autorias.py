"""Autoria de matérias do Senado — `/processo/{idProcesso}` → `documento.autoria[]`.

O endpoint antigo `/materia/autoria/{codigo}` foi DESCONTINUADO (desativação
2026-02-01); a fonte aponta `/processo/{idProcesso}` como substituto (o mesmo do
backfill de tramitações do Senado). Cada autor traz `ordem` e, quando senador,
`codigoParlamentar` → perfil pelo id_externo 'senado' (§6).
"""
from __future__ import annotations

from typing import Any

FONTE = "senado.autorias"
BASE = "https://legis.senado.leg.br/dadosabertos"


def _txt(v: Any) -> str | None:
    t = (str(v).strip() if v is not None else "")
    return t or None


def autorias_do_processo(corpo: Any) -> list[dict]:
    """JSON do /processo → autorias (prata). Ignora autor sem nome ou sem ordem."""
    if isinstance(corpo, list):
        corpo = corpo[0] if corpo else {}
    doc = (corpo or {}).get("documento") or {}
    out: list[dict] = []
    vistas: set[int] = set()
    for a in doc.get("autoria") or []:
        if not isinstance(a, dict):
            continue
        nome = _txt(a.get("autor"))
        try:
            ordem = int(a.get("ordem"))
        except (TypeError, ValueError):
            continue
        if not nome or ordem <= 0 or ordem in vistas:
            continue
        vistas.add(ordem)
        cod = a.get("codigoParlamentar")
        out.append({
            "ordem": ordem,
            "id_autor_fonte": str(cod) if cod not in (None, "") else None,
            "autor_nome": nome,
            "tipo_autor": _txt(a.get("cargo")) or _txt(a.get("descricaoTipo")),
            "partido_sigla_na_epoca": _txt(a.get("siglaPartido")),
            "uf": _txt(a.get("uf")),
            "proponente": ordem == 1,
        })
    return out
