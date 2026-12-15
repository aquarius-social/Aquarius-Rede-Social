"""Enriquecimento de MATÉRIA do Senado pelo DETALHE — preenche `situacao` e `tema`
(o par do enriquecimento de proposição da Câmara, para a mesma tabela `proposicao`
com `casa_origem='senado'`).

A pesquisa-lista de matérias não traz situação nem indexação; elas vivem em
`/materia/{codigo}` (tema = IndexacaoMateria) e `/materia/situacaoatual/{codigo}`
(situacao = DescricaoSituacao). Duas chamadas por matéria (a API do Senado não
sofre o throttle da Câmara). Fatiável por ano (`AQUARIUS_PROP_ANO`), RESUMÍVEL
(pula matéria que já tem `situacao`; `AQUARIUS_PROP_FORCAR=1` regrava), ISOLADO por matéria, IDEMPOTENTE.
"""

from __future__ import annotations

import os
import time
import traceback

from env_local import carregar_env
from senado.materias import _achar_primeiro, extrair_enriquecimento_materia
from pipeline.coletor import PoliticaRetry, obter_com_retry
from pipeline.http import ClienteHttpUrllib

BASE = "https://legis.senado.leg.br/dadosabertos"


def _tem_situacao(sit) -> bool:
    return bool(_achar_primeiro(sit or {}, "DescricaoSituacao"))


def enriquecimento_da_materia(http, politica, cod: str) -> dict:
    """Situação e tema de UMA matéria, pela fonte (2 ou 3 chamadas). Usado aqui
    e na reconciliação mensal (`senado_proposicoes`)."""
    det = obter_com_retry(http, f"{BASE}/materia/{cod}", politica=politica)
    sit = obter_com_retry(http, f"{BASE}/materia/situacaoatual/{cod}", politica=politica)
    proc = None
    if not _tem_situacao(sit):
        # Arquivada: o endpoint antigo (desativado em 2026-02-01) não traz
        # DescricaoSituacao; o substituto /processo/{idProcesso} traz.
        idp = _achar_primeiro(det or {}, "IdentificacaoProcesso")
        if idp:
            proc = obter_com_retry(http, f"{BASE}/processo/{idp}", politica=politica)
    return extrair_enriquecimento_materia(det or {}, sit or {}, proc)


def _materias(raw, ano: int | None) -> list[dict]:
    out: list[dict] = []
    inicio = 0
    while True:
        q = (raw.table("proposicao").select("id,id_na_fonte,situacao")
             .eq("casa_origem", "senado"))
        if ano is not None:
            q = q.eq("ano", ano)
        linhas = q.order("id_na_fonte").range(inicio, inicio + 999).execute().data
        out.extend(linhas)
        if len(linhas) < 1000:
            return out
        inicio += 1000


def main() -> None:
    carregar_env()
    url = os.environ["SUPABASE_URL"]
    key = os.environ["SUPABASE_SERVICE_KEY"]
    ano = int(os.environ["AQUARIUS_PROP_ANO"]) if os.environ.get("AQUARIUS_PROP_ANO") else None
    limite = int(os.environ["AQUARIUS_PROP_LIMITE"]) if os.environ.get("AQUARIUS_PROP_LIMITE") else None
    # FORÇAR: não pula quem já tem situação — regrava os campos do detalhe (recoleta
    # pós-0044: sobrescrever o que esteve exposto a escrita).
    forcar = os.environ.get("AQUARIUS_PROP_FORCAR") == "1"

    from supabase import create_client
    raw = create_client(url, key)
    http = ClienteHttpUrllib()
    politica = PoliticaRetry()

    mats = _materias(raw, ano)
    print(f"=== MATÉRIA DETALHE SENADO ({ano or 'TODAS'}) — {len(mats)} matérias ===",
          flush=True)

    feitas = puladas = vazias = falhas = 0
    inicio = time.time()
    for i, m in enumerate(mats):
        if limite is not None and (feitas + vazias + falhas) >= limite:  # só as buscadas
            break
        if m.get("situacao") and not forcar:
            puladas += 1
            continue
        cod = m["id_na_fonte"]
        try:
            enr = enriquecimento_da_materia(http, politica, cod)
            enr = {k: v for k, v in enr.items() if v}  # vazio da fonte não apaga
            if not enr:
                vazias += 1
                continue
            raw.table("proposicao").update(enr).eq("id", m["id"]).execute()
            feitas += 1
        except Exception:  # noqa: BLE001 — uma matéria não derruba o lote
            falhas += 1
            traceback.print_exc()
        if (i + 1) % 500 == 0:
            dt = time.time() - inicio
            print(f"  {i+1}/{len(mats)} feitas={feitas} puladas={puladas} "
                  f"vazias={vazias} falhas={falhas} ({dt/60:.1f} min)", flush=True)

    print(f"=== FIM ({ano or 'TODAS'}): feitas={feitas} puladas={puladas} "
          f"vazias={vazias} falhas={falhas} ===", flush=True)


if __name__ == "__main__":
    main()
