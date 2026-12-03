"""Autoria de proposições da Câmara — arquivo oficial `proposicoesAutores-{ano}.csv`.

Fonte: https://dadosabertos.camara.leg.br/arquivos/proposicoesAutores/csv/proposicoesAutores-{ano}.csv
(`;`, UTF-8 com BOM). Uma linha por (proposição, autor), com `ordemAssinatura` e
`proponente` (1 = proponente). Autor deputado traz `idDeputadoAutor` → resolvido ao
perfil pelo id_externo 'camara' (§6). Autor não deputado (Senado como órgão, Poder
Executivo, comissão) fica sem perfil, com o nome como publicado.
"""
from __future__ import annotations

import csv
import io
from typing import Any

URL_ARQUIVO = ("https://dadosabertos.camara.leg.br/arquivos/proposicoesAutores/csv/"
               "proposicoesAutores-{ano}.csv")
FONTE = "camara.autorias"


def ler_csv(texto: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(texto.lstrip("﻿")), delimiter=";"))


def _int(v: Any) -> int | None:
    try:
        return int(str(v).strip())
    except (TypeError, ValueError):
        return None


def _txt(v: Any) -> str | None:
    t = (str(v).strip() if v is not None else "")
    return t or None


def transformar_autor_camara(ln: dict[str, str]) -> dict | None:
    """Linha do CSV → autoria (prata). None quando falta o essencial: proposição,
    ordem válida ou nome do autor (não se inventa)."""
    prop = _txt(ln.get("idProposicao"))
    ordem = _int(ln.get("ordemAssinatura"))
    nome = _txt(ln.get("nomeAutor"))
    if not prop or not ordem or ordem <= 0 or not nome:
        return None
    return {
        "id_proposicao_fonte": prop,
        "ordem": ordem,
        "id_autor_fonte": _txt(ln.get("idDeputadoAutor")),   # vazio = não deputado
        "autor_nome": nome,
        "tipo_autor": _txt(ln.get("tipoAutor")),
        "partido_sigla_na_epoca": _txt(ln.get("siglaPartidoAutor")),
        "uf": _txt(ln.get("siglaUFAutor")),
        "proponente": _txt(ln.get("proponente")) == "1",
    }


def autorias_do_csv(texto: str) -> tuple[list[dict], int]:
    """Devolve (autorias válidas, descartadas). Repetição da mesma (proposição,
    ordem) mantém a primeira — a chave do banco é (proposicao_id, ordem)."""
    vistas: set[tuple[str, int]] = set()
    out: list[dict] = []
    descartadas = 0
    for ln in ler_csv(texto):
        a = transformar_autor_camara(ln)
        if a is None:
            descartadas += 1
            continue
        chave = (a["id_proposicao_fonte"], a["ordem"])
        if chave in vistas:
            continue
        vistas.add(chave)
        out.append(a)
    return out, descartadas
