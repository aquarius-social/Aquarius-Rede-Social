"""Comissões de que um senador é membro — `/senador/{codigo}/comissoes`."""
from __future__ import annotations

from typing import Any

BASE = "https://legis.senado.leg.br/dadosabertos"


def _lista(v: Any) -> list:
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def _txt(v: Any) -> str | None:
    t = (str(v).strip() if v is not None else "")
    return t or None


def membros_do_senador(corpo: Any) -> list[dict]:
    parl = (((corpo or {}).get("MembroComissaoParlamentar") or {}).get("Parlamentar") or {})
    out: list[dict] = []
    vistos: set[tuple] = set()
    for c in _lista((parl.get("MembroComissoes") or {}).get("Comissao")):
        ident = c.get("IdentificacaoComissao") or {}
        cod = _txt(ident.get("CodigoComissao"))
        nome = _txt(ident.get("NomeComissao"))
        cargo = _txt(c.get("DescricaoParticipacao"))
        ini = _txt(c.get("DataInicio"))
        if not (cod and nome and cargo and ini):
            continue
        chave = (cod, cargo, ini[:10])
        if chave in vistos:
            continue
        vistos.add(chave)
        out.append({"orgao_id_fonte": cod, "orgao_sigla": _txt(ident.get("SiglaComissao")), "orgao_nome": nome,
                    "cargo": cargo, "data_inicio": ini[:10],
                    "data_fim": (_txt(c.get("DataFim")) or "")[:10] or None,
                    "casa_orgao": _txt(ident.get("SiglaCasaComissao"))})
    return out
