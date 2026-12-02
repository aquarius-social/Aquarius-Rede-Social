"""Emendas a partir do DOWNLOAD EM MASSA do Portal da Transparência (sem chave).

Fonte: https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares/UNICO
(zip com `EmendasParlamentares.csv`, latin-1, `;`, valores em formato BR). Público,
completo e atualizado semanalmente — ao contrário da API, NÃO exige a chave pessoal
`chave-api-dados`, que só existia no PC do dev (nenhum workflow a tinha; emendas
nunca eram atualizadas na nuvem).

Desenho: `ClienteCsvEmendas` imita a API `/emendas?ano=&pagina=` (mesmo shape de
item, mesma paginação com página vazia no fim). Assim TODO o resto — portão,
curadoria de autoria, `salvar_emendas` — é o mesmo código do caminho da API.

Decisões (auditoria 2026-12-02):
  • Linhas com `Código da Emenda` NÃO numérico ("Sem informação", 2018–2020): cada
    linha vira UMA emenda, com `chaveFonte` = ano + município/UF IBGE + localidade +
    função + subfunção + programa + ação + plano orçamentário — colunas da própria
    fonte, únicas nas 640 linhas (verificado 2026-12-02). A chave única do banco é
    (codigo_emenda, chave_fonte) desde a migration 0034. Nada é inventado.
  • Código repetido em mais de uma linha (≈58, localidades distintas): os VALORES
    de cada estágio são somados dentro do mesmo estágio (nunca entre estágios, §13)
    e a localidade vira "MÚLTIPLO" — o termo que a própria fonte usa.
"""
from __future__ import annotations

import csv
import io
import zipfile
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Iterable

URL_DOWNLOAD = ("https://portaldatransparencia.gov.br/download-de-dados/"
                "emendas-parlamentares/UNICO")
NOME_CSV = "EmendasParlamentares.csv"
LOCALIDADE_MULTIPLA = "MÚLTIPLO"

# Coluna do CSV → campo do item da API (o que `transformar_emenda` lê).
_TEXTO = {
    "Código da Emenda": "codigoEmenda",
    "Tipo de Emenda": "tipoEmenda",
    "Nome do Autor da Emenda": "autor",
    "Número da emenda": "numeroEmenda",
    "Localidade de aplicação do recurso": "localidadeDoGasto",
    "Nome Função": "funcao",
    "Nome Subfunção": "subfuncao",
}
_VALORES = {
    "Valor Empenhado": "valorEmpenhado",
    "Valor Liquidado": "valorLiquidado",
    "Valor Pago": "valorPago",
    "Valor Restos A Pagar Inscritos": "valorRestoInscrito",
    "Valor Restos A Pagar Cancelados": "valorRestoCancelado",
    "Valor Restos A Pagar Pagos": "valorRestoPago",
}


def _num(s: str) -> float:
    s = (s or "").strip()
    return float(s.replace(".", "").replace(",", ".")) if s else 0.0


def _br(x: float) -> str:
    """float → '1.234,56' (o formato que `transformar_emenda._valor` lê)."""
    inteiro, dec = f"{x:.2f}".split(".")
    neg = inteiro.startswith("-")
    inteiro = inteiro.lstrip("-")
    grupos = []
    while inteiro:
        grupos.insert(0, inteiro[-3:])
        inteiro = inteiro[:-3]
    return ("-" if neg else "") + ".".join(grupos or ["0"]) + "," + dec


_COLS_CHAVE = ("Ano da Emenda", "Código Município IBGE", "Código UF IBGE",
               "Localidade de aplicação do recurso", "Código Função",
               "Código Subfunção", "Código Programa", "Código Ação",
               "Código Plano Orçamentário")


def _chave_linha(ln: dict[str, str]) -> str:
    """Chave da linha "Sem informação", só com colunas da fonte."""
    return "|".join((ln.get(c) or "").strip() for c in _COLS_CHAVE)


def itens_por_ano(linhas: Iterable[dict[str, str]]) -> dict[int, list[dict[str, Any]]]:
    """Agrupa as linhas do CSV em itens no shape da API, um por código, por ano."""
    por_ano: dict[int, OrderedDict[str, dict[str, Any]]] = {}
    for ln in linhas:
        codigo = (ln.get("Código da Emenda") or "").strip()
        ano_txt = (ln.get("Ano da Emenda") or "").strip()
        if not ano_txt.isdigit() or not codigo:
            continue
        ano = int(ano_txt)
        bucket = por_ano.setdefault(ano, OrderedDict())
        chave = "" if codigo.isdigit() else _chave_linha(ln)
        item = bucket.get((codigo, chave))
        if item is None:
            item = {campo: (ln.get(col) or "").strip() or None
                    for col, campo in _TEXTO.items()}
            item["ano"] = ano
            item["nomeAutor"] = item["autor"]
            item["chaveFonte"] = chave
            item["_somas"] = {campo: 0.0 for campo in _VALORES.values()}
            bucket[(codigo, chave)] = item
        elif (ln.get("Localidade de aplicação do recurso") or "").strip() != item["localidadeDoGasto"]:
            item["localidadeDoGasto"] = LOCALIDADE_MULTIPLA
        for col, campo in _VALORES.items():
            item["_somas"][campo] += _num(ln.get(col) or "")
    out: dict[int, list[dict[str, Any]]] = {}
    for ano, bucket in por_ano.items():
        lista = []
        for item in bucket.values():
            somas = item.pop("_somas")
            item.update({campo: _br(v) for campo, v in somas.items()})
            lista.append(item)
        out[ano] = lista
    return out


def ler_csv(texto: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(texto), delimiter=";"))


def ler_zip(bruto: bytes) -> list[dict[str, str]]:
    with zipfile.ZipFile(io.BytesIO(bruto)) as z:
        texto = z.read(NOME_CSV).decode("latin-1")
    return ler_csv(texto)


@dataclass
class _Resp:
    status: int
    corpo: Any

    def texto(self) -> str:
        return str(self.corpo)[:200]


class ClienteCsvEmendas:
    """Cliente "HTTP" que serve `/emendas?ano=&pagina=` a partir do CSV —
    mesma paginação da API (página vazia encerra)."""

    def __init__(self, itens: dict[int, list[dict[str, Any]]], por_pagina: int = 100):
        self._itens = itens
        self._n = por_pagina

    def get(self, url: str, params: dict[str, Any] | None = None) -> _Resp:
        p = params or {}
        ano, pagina = int(p.get("ano", 0)), int(p.get("pagina", 1))
        lista = self._itens.get(ano, [])
        ini = (pagina - 1) * self._n
        return _Resp(200, lista[ini:ini + self._n])
