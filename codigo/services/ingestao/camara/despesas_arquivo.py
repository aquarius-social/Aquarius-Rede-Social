"""Despesas da Câmara (CEAP) a partir do ARQUIVO ANUAL oficial — fonte de verdade.

Fonte: `https://www.camara.leg.br/cotas/Ano-{ano}.csv.zip` (um CSV por ano, `;`).

Por que o arquivo e não a API `/deputados/{id}/despesas` (achados de 2026-12-04):
  • a API passou a publicar a maioria das linhas com líquido de SINAL INVERTIDO
    (documento +X, líquido −X); o arquivo anual soma positivo e bate com
    documento − glosa;
  • a API esconde janeiro do ano de troca sob a legislatura anterior;
  • um arquivo por ano em vez de ~10 mil requisições.

Este módulo só converte cada linha do arquivo para o MESMO payload que o coletor
da API produz (`camara/despesas.transformar_despesa` faz o resto: código sintético
para documento 0, identidade de valor no portão). Contrato de cabeçalho explícito:
coluna ausente = QUEBRA, nunca mapeamento silencioso para None.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Iterator
from typing import Any

URL_ARQUIVO = "https://www.camara.leg.br/cotas/Ano-{ano}.csv.zip"
FONTE = "camara.despesas"

# Colunas que o carregador LÊ. Se a Câmara renomear/remover, quebra alto.
COLUNAS_EXIGIDAS = frozenset({
    "ideCadastro", "ideDocumento", "numParcela", "numAno", "numMes",
    "txtDescricao", "indTipoDocumento", "txtNumero", "datEmissao",
    "vlrDocumento", "vlrGlosa", "vlrLiquido", "txtFornecedor", "txtCNPJCPF",
    "numLote", "numRessarcimento", "urlDocumento",
})

# indTipoDocumento → texto que a API publica em `tipoDocumento`. Código fora do
# mapa vira None (não inventa rótulo).
_TIPO_DOCUMENTO = {
    "0": "Nota Fiscal",
    "1": "Recibo",
    "2": "Despesa no Exterior",
    "4": "Nota Fiscal Eletrônica",
}


class CabecalhoInesperado(Exception):
    """O arquivo não tem as colunas do contrato — a fonte mudou."""


def _num(v: str | None) -> float | None:
    s = (v or "").strip()
    if not s:
        return None
    if "," in s:                      # formato BR, por garantia
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _int(v: str | None) -> int | None:
    s = (v or "").strip()
    if not s:
        return None
    try:
        return int(float(s))
    except ValueError:
        return None


def _txt(v: str | None) -> str | None:
    s = (v or "").strip()
    return s or None


def linhas_do_csv(texto: Iterable[str]) -> Iterator[dict]:
    """Lê o CSV (iterável de linhas de texto) e valida o cabeçalho."""
    leitor = csv.DictReader(texto, delimiter=";")
    faltam = COLUNAS_EXIGIDAS - set(leitor.fieldnames or [])
    if faltam:
        raise CabecalhoInesperado(
            f"colunas ausentes: {sorted(faltam)}; cabeçalho lido: {leitor.fieldnames}")
    yield from leitor


def para_payload_api(linha: dict) -> tuple[str | None, dict]:
    """(id do deputado, payload no formato da API) para uma linha do arquivo.

    Linha sem `ideCadastro` é de LIDERANÇA (não de deputado) → id None; o
    chamador pula (o produto atribui despesa a parlamentar).
    """
    dep = _txt(linha.get("ideCadastro"))
    payload: dict[str, Any] = {
        "ano": _int(linha.get("numAno")),
        "mes": _int(linha.get("numMes")),
        "tipoDespesa": _txt(linha.get("txtDescricao")),
        "codDocumento": _int(linha.get("ideDocumento")) or 0,
        "tipoDocumento": _TIPO_DOCUMENTO.get((linha.get("indTipoDocumento") or "").strip()),
        "codLote": _int(linha.get("numLote")),
        "numDocumento": _txt(linha.get("txtNumero")),
        "numRessarcimento": _txt(linha.get("numRessarcimento")),
        "parcela": _int(linha.get("numParcela")) or 0,
        "dataDocumento": (_txt(linha.get("datEmissao")) or "")[:10] or None,
        "valorDocumento": _num(linha.get("vlrDocumento")),
        "valorGlosa": _num(linha.get("vlrGlosa")),
        "valorLiquido": _num(linha.get("vlrLiquido")),
        "nomeFornecedor": _txt(linha.get("txtFornecedor")),
        "cnpjCpfFornecedor": _txt(linha.get("txtCNPJCPF")),
        "urlDocumento": _txt(linha.get("urlDocumento")),
    }
    return dep, payload


def abrir_zip(conteudo: bytes) -> Iterator[str]:
    """Linhas de texto do CSV dentro do zip oficial."""
    import zipfile
    z = zipfile.ZipFile(io.BytesIO(conteudo))
    nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    with z.open(nome) as f:
        yield from io.TextIOWrapper(f, encoding="utf-8-sig")
