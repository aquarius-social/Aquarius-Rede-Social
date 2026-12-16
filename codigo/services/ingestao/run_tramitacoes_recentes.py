"""Tramitações NOVAS de proposições que já estão no banco — rodada diária.

Os backfills de tramitação são "uma vez só": pulam a proposição que já tem
tramitação. Resultado (amostra de 2026-12-16): 20% das proposições da Câmara e
metade das matérias do Senado com tramitação defasada — o PL avançou na fonte e
o banco parou no dia da primeira carga.

Aqui a pergunta é a fonte quem responde: "quem tramitou nos últimos N dias?"
  • Câmara: `/proposicoes?dataInicio&dataFim` filtra por data de TRAMITAÇÃO
    (não de apresentação) — ~2 mil proposições por semana.
  • Senado: `/materia/atualizadas?numdias=N` (lista já traz o idProcesso).
    A fonte marca o serviço como depreciado; se ele parar de responder, a parte
    do Senado é pulada com aviso e a reconciliação mensal (`senado_tramitacoes`)
    segue cobrindo.
Para cada uma que existe no banco, regrava a tramitação inteira (upsert por
proposicao_id, sequencia). Proposição que não está no banco fica de fora: quem
a traz é a coleta de proposições, não esta.

Env: AQUARIUS_TRAM_DIAS (padrão 3 — cobre atraso do cron e um dia de falha).
"""

from __future__ import annotations

import os
import traceback
from datetime import date, timedelta

from env_local import carregar_env

TIPOS_CAMARA = "PL,PEC,PLP,PDL,MPV"
CAMARA = "https://dadosabertos.camara.leg.br/api/v2"
SENADO = "https://legis.senado.leg.br/dadosabertos"


def _como_lista(v) -> list:
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def materias_atualizadas(corpo: dict) -> dict[str, str | None]:
    """Resposta de `/materia/atualizadas` → {código da matéria: idProcesso}."""
    lista = (corpo or {}).get("ListaMateriasAtualizadas") or {}
    out: dict[str, str | None] = {}
    for m in _como_lista((lista.get("Materias") or {}).get("Materia")):
        ident = (m or {}).get("IdentificacaoMateria") or {}
        cod = ident.get("CodigoMateria")
        if cod:
            idp = ident.get("IdentificacaoProcesso")
            out[str(cod)] = str(idp) if idp else None
    return out


def _uuids(raw, casa: str, ids_fonte: list[str]) -> dict[str, str]:
    """{id na fonte: uuid} das que existem no banco."""
    out: dict[str, str] = {}
    for i in range(0, len(ids_fonte), 200):
        res = (raw.table("proposicao").select("id,id_na_fonte")
               .eq("casa_origem", casa).in_("id_na_fonte", ids_fonte[i:i + 200]).execute())
        out |= {x["id_na_fonte"]: x["id"] for x in res.data or []}
    return out


def camara(raw, banco, http, politica, dias: int) -> str:
    from camara.tramitacoes import rodada_tramitacoes
    from contrato.canario import EstadoContrato
    from persistencia.repositorio import salvar_tramitacoes
    from pipeline.coletor import obter_com_retry

    fim = date.today()
    url = (f"{CAMARA}/proposicoes?dataInicio={(fim - timedelta(days=dias)).isoformat()}"
           f"&dataFim={fim.isoformat()}&siglaTipo={TIPOS_CAMARA}&itens=100")
    ids: list[str] = []
    while url:
        corpo = obter_com_retry(http, url, politica=politica) or {}
        ids += [str(p["id"]) for p in corpo.get("dados") or []]
        url = next((l["href"] for l in corpo.get("links") or [] if l.get("rel") == "next"), None)
    no_banco = _uuids(raw, "camara", sorted(set(ids)))
    feitas = falhas = linhas = 0
    for id_fonte in sorted(no_banco):
        try:
            rt = rodada_tramitacoes(http, id_fonte, canario_validado=True,
                                    linha_base=None, politica=politica)
            if rt.estado in (EstadoContrato.FALHA, EstadoContrato.QUEBRA) or rt.prata is None:
                falhas += 1
                continue
            linhas += salvar_tramitacoes(banco, rt.prata.aprovados)
            feitas += 1
        except Exception:  # noqa: BLE001 — uma proposição não derruba a rodada
            falhas += 1
            traceback.print_exc()
    return (f"Câmara: {len(set(ids))} tramitaram em {dias} dias · {len(no_banco)} no banco · "
            f"{feitas} regravadas ({linhas} linhas) · {falhas} falhas")


def senado(raw, banco, http, politica, dias: int) -> str:
    from contrato.canario import EstadoContrato
    from persistencia.repositorio import salvar_tramitacoes
    from pipeline.coletor import obter_com_retry
    from senado.tramitacoes import rodada_tramitacoes_senado

    try:
        corpo = obter_com_retry(http, f"{SENADO}/materia/atualizadas?numdias={dias}",
                                politica=politica)
    except Exception as e:  # noqa: BLE001 — serviço depreciado: pula com aviso
        return f"Senado: ⚠️ /materia/atualizadas sem resposta ({type(e).__name__}) — pulado"
    atualizadas = materias_atualizadas(corpo)
    no_banco = _uuids(raw, "senado", sorted(atualizadas))
    feitas = falhas = sem_proc = linhas = 0
    for cod in sorted(no_banco):
        idp = atualizadas[cod]
        if not idp:
            sem_proc += 1
            continue
        try:
            rt = rodada_tramitacoes_senado(http, idp, cod, canario_validado=True,
                                           linha_base=None, politica=politica)
            if rt.estado in (EstadoContrato.FALHA, EstadoContrato.QUEBRA) or rt.prata is None:
                falhas += 1
                continue
            linhas += salvar_tramitacoes(banco, rt.prata.aprovados,
                                         source="senado.tramitacoes", source_url=SENADO)
            feitas += 1
        except Exception:  # noqa: BLE001
            falhas += 1
            traceback.print_exc()
    return (f"Senado: {len(atualizadas)} atualizadas em {dias} dias · {len(no_banco)} no banco · "
            f"{feitas} regravadas ({linhas} linhas) · {sem_proc} sem processo · {falhas} falhas")


def main() -> None:
    carregar_env()
    from supabase import create_client
    from persistencia.supabase_adapter import BancoSupabase
    from pipeline.coletor import PoliticaRetry
    from pipeline.http import ClienteHttpUrllib

    raw = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    banco = BancoSupabase(raw)
    dias = int(os.environ.get("AQUARIUS_TRAM_DIAS", "3"))
    http, pol = ClienteHttpUrllib(timeout=90), PoliticaRetry()
    for parte in (camara, senado):
        try:
            print(parte(raw, banco, http, pol, dias), flush=True)
        except Exception:  # noqa: BLE001 — uma casa não derruba a outra
            traceback.print_exc()


if __name__ == "__main__":
    main()
