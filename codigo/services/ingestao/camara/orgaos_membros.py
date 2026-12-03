"""Membros de órgãos da Câmara — arquivo `orgaosDeputados-L{legislatura}.csv`.

Uma linha por (órgão, deputado, cargo, período). O deputado e o órgão vêm como
URI (`.../deputados/{id}`, `.../orgaos/{id}`); o id é o último segmento. Linha sem
deputado, órgão, cargo ou data de início é descartada (não se inventa período).
"""
from __future__ import annotations

import csv
import io
from typing import Any

URL_ARQUIVO = ("https://dadosabertos.camara.leg.br/arquivos/orgaosDeputados/csv/"
               "orgaosDeputados-L{leg}.csv")


def _ultimo(uri: Any) -> str | None:
    t = (str(uri or "")).rstrip("/")
    seg = t.rsplit("/", 1)[-1] if t else ""
    return seg if seg.isdigit() else None


def _txt(v: Any) -> str | None:
    t = (str(v).strip() if v is not None else "")
    return t or None


def membros_do_csv(texto: str) -> tuple[list[dict], int]:
    out: list[dict] = []
    descartadas = 0
    vistos: set[tuple] = set()
    for ln in csv.DictReader(io.StringIO(texto.lstrip("﻿")), delimiter=";"):
        dep = _ultimo(ln.get("uriDeputado"))
        org = _ultimo(ln.get("uriOrgao"))
        cargo = _txt(ln.get("cargo"))
        ini = _txt(ln.get("dataInicio"))
        nome = _txt(ln.get("nomeOrgao")) or _txt(ln.get("nomePublicacaoOrgao"))
        if not (dep and org and cargo and ini and nome):
            descartadas += 1
            continue
        chave = (org, dep, cargo, ini[:10])
        if chave in vistos:
            continue
        vistos.add(chave)
        out.append({"orgao_id_fonte": org, "orgao_sigla": _txt(ln.get("siglaOrgao")), "orgao_nome": nome,
                    "id_parlamentar_fonte": dep, "cargo": cargo,
                    "data_inicio": ini[:10], "data_fim": (_txt(ln.get("dataFim")) or "")[:10] or None})
    return out, descartadas
