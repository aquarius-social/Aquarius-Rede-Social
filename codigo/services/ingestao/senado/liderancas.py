"""Lideranças ATUAIS (Câmara, Senado, Congresso) — `/composicao/lideranca` do Senado.

A fonte não traz histórico: a tabela `lideranca` é uma fotografia recarregada.
Deputado → id_externo 'camara' (`codigoDeputado`); senador → 'senado'
(`codigoParlamentar`).
"""
from __future__ import annotations

from typing import Any

URL = "https://legis.senado.leg.br/dadosabertos/composicao/lideranca"


def _txt(v: Any) -> str | None:
    t = (str(v).strip() if v is not None else "")
    return t or None


def liderancas(corpo: Any) -> list[dict]:
    out: list[dict] = []
    for x in corpo if isinstance(corpo, list) else []:
        cod = _txt(x.get("codigo"))
        nome = _txt(x.get("nomeParlamentar"))
        tipo = _txt(x.get("descricaoTipoLideranca"))
        casa = _txt(x.get("casa"))
        if not (cod and nome and tipo and casa):
            continue
        dep = _txt(x.get("codigoDeputado"))
        try:
            ordem = int(x["numeroOrdemViceLider"]) if x.get("numeroOrdemViceLider") not in (None, "") else None
        except (TypeError, ValueError):
            ordem = None
        out.append({
            "codigo_fonte": cod, "casa": casa, "nome_parlamentar": nome, "tipo": tipo,
            "unidade": _txt(x.get("descricaoTipoUnidadeLideranca")),
            "sigla_unidade": _txt(x.get("siglaPartido")) or _txt(x.get("siglaBloco")) or _txt(x.get("nomeBloco")),
            "partido_filiacao": _txt(x.get("siglaPartidoFiliacao")), "uf": _txt(x.get("uf")),
            "ordem_vice": ordem, "data_designacao": (_txt(x.get("dataDesignacao")) or "")[:10] or None,
            # Quem é, em ordem de preferência. Senador que JÁ foi deputado traz o
            # `codigoDeputado` antigo (Plínio Valério, Paulo Paim, Magno Malta…), sem
            # perfil na Câmara — por isso a casa da liderança manda: SF → Senado
            # primeiro; CD/CN → Câmara primeiro; o outro código é a alternativa.
            "ids": _ids_em_ordem(casa, dep, _txt(x.get("codigoParlamentar"))),
        })
        out[-1]["sistema"], out[-1]["id_parlamentar_fonte"] = (out[-1]["ids"] or [(None, None)])[0]
    return out


def _ids_em_ordem(casa: str, dep: str | None, sen: str | None) -> list[tuple[str, str]]:
    cam = [("camara", dep)] if dep else []
    sf = [("senado", sen)] if sen else []
    return sf + cam if casa == "SF" else cam + sf


def resolver_perfil(lid: dict, perfis: dict[str, dict[str, str]]) -> str | None:
    """Primeiro id (na ordem de `ids`) que tem perfil no banco."""
    for sistema, ident in lid.get("ids") or []:
        pid = perfis.get(sistema, {}).get(ident)
        if pid:
            return pid
    return None
