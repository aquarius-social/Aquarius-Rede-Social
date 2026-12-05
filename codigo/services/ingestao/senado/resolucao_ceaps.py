"""Quem é o senador de uma linha da CEAPS — por NOME, na DATA do fato.

A CEAPS não traz código do senador, só um nome, e o nome varia entre fontes
(achados de 2026-12-04, arquivos 2018–2026, ~R$ 0,4–0,9 mi/ano sem dono):

    CEAPS                           perfil (nome · nome civil)
    WEVERTON ROCHA                  Weverton · Weverton Rocha Marques de Sousa
    JEAN PAUL PRATES                Jean-Paul Prates · Jean Paul Terra Prates
    SAMUEL ARAUJO                   Dr. Samuel Araújo · Samuel Pereira de Araujo
    MARIA ELIZA DE AGUIAR E SILVA   Maria Eliza · Maria Eliza de Aguiar e Silva
    PEDRO CHAVES (2025)             HOMÔNIMO: 453 (GO, suplente 07–10/2025) e
                                    5116 (MS, 2016–2019)

O último caso é o motivo da regra: casar só por nome atribuiria a despesa de
2025 ao Pedro Chaves de MS — que não exercia mandato. Identidade se resolve na
data do fato (princípio 6), com o mandato (`vinculo_temporal`) como 2º sinal.

Regra, nesta ordem:
  1. EXATO: nome normalizado (hífen = espaço, sem título "Dr."/"Prof.") igual ao
     nome parlamentar ou ao nome civil. Um candidato → ele. Vários → fica quem
     tinha mandato no mês; precisa sobrar exatamente um.
  2. PARCIAL (sinal mais fraco): tokens da CEAPS em ordem dentro do nome civil
     ou parlamentar, mesmo primeiro nome. Só resolve se EXATAMENTE um candidato
     tinha mandato no mês. Sem mandato conhecido → não resolve.
Nunca adivinha: na dúvida, None (a linha fica fora e aparece na reconciliação).
"""

from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date

from resolucao.normalizacao import normalizar

TITULOS = frozenset({"dr", "dra", "prof", "profa", "professor", "professora"})


def chave(nome: str | None) -> tuple[str, ...]:
    toks = normalizar((nome or "").replace("-", " ")).split()
    while toks and toks[0] in TITULOS:
        toks = toks[1:]
    return tuple(toks)


def _subsequencia(curto: tuple[str, ...], longo: tuple[str, ...]) -> bool:
    if len(curto) < 2 or not longo or curto[0] != longo[0]:
        return False
    it = iter(longo)
    return all(t in it for t in curto)


def _intervalo(vigencia: str) -> tuple[date, date | None] | None:
    """'[2019-02-01,2027-01-31)' → (início, fim exclusivo|None). O Postgres
    devolve 'empty' para intervalo vazio (3 mandatos do Senado em 2026-12-04):
    não cobre data nenhuma → None."""
    v = (vigencia or "").strip()
    if len(v) < 3 or "," not in v:
        return None
    ini_s, fim_s = v[1:-1].split(",")
    ini = date.fromisoformat(ini_s) if ini_s.strip() else date.min
    fim = date.fromisoformat(fim_s) if fim_s.strip() else None
    return ini, fim


class ResolvedorCeaps:
    def __init__(self, perfis: list[dict], mandatos: list[dict]):
        """perfis: {id, nome, nome_civil}; mandatos: {profile_id, vigencia}."""
        self._exato: dict[tuple, set[str]] = defaultdict(set)
        self._chaves: dict[str, set[tuple]] = defaultdict(set)
        for p in perfis:
            for n in (p.get("nome"), p.get("nome_civil")):
                k = chave(n)
                if k:
                    self._exato[k].add(p["id"])
                    self._chaves[p["id"]].add(k)
        self._mandatos: dict[str, list[tuple[date, date | None]]] = defaultdict(list)
        for m in mandatos:
            iv = _intervalo(m.get("vigencia") or "")
            if iv:
                self._mandatos[m["profile_id"]].append(iv)

    def _em_exercicio(self, pid: str, ano: int, mes: int) -> bool:
        ini_mes = date(ano, mes, 1)
        fim_mes = date(ano, mes, calendar.monthrange(ano, mes)[1])
        return any(ini <= fim_mes and (fim is None or fim > ini_mes)
                   for ini, fim in self._mandatos.get(pid, ()))

    def __call__(self, nome: str | None, ano: int | None, mes: int | None) -> str | None:
        k = chave(nome)
        if not k:
            return None
        exatos = self._exato.get(k, set())
        if len(exatos) == 1:
            return next(iter(exatos))
        if not ano or not mes:
            return None
        if exatos:
            ativos = {p for p in exatos if self._em_exercicio(p, ano, mes)}
            return next(iter(ativos)) if len(ativos) == 1 else None
        parciais = {pid for pid, ks in self._chaves.items()
                    if any(_subsequencia(k, c) for c in ks)}
        ativos = {p for p in parciais if self._em_exercicio(p, ano, mes)}
        return next(iter(ativos)) if len(ativos) == 1 else None


def carregar_resolvedor(banco) -> ResolvedorCeaps:
    """Universo COMPLETO do banco: todo perfil com id do Senado (todas as
    legislaturas) e todos os mandatos do Senado em `vinculo_temporal`."""
    ids = {r["profile_id"] for r in banco.selecionar_muitos(
        "id_externo", {"sistema": "senado"}, "profile_id")}
    perfis = [p for p in banco.selecionar_muitos("profiles", {"tipo": "parlamentar"}, "id,nome,nome_civil")
              if p["id"] in ids]
    mandatos = banco.selecionar_muitos(
        "vinculo_temporal", {"casa": "senado"}, "profile_id,vigencia")
    return ResolvedorCeaps(perfis, mandatos)
