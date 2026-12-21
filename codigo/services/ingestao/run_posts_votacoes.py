"""Feed, fase A — gera posts das votações nominais de mérito em plenário.

Roda depois da ingestão. Para cada votação dos últimos N dias (por `data_hora`)
que tem votos nominais e ainda não tem post:
  1. título é de mérito (`posts.votacao.eh_votacao_de_merito`);
  2. Câmara: órgão da votação na API é o Plenário (`siglaOrgao == 'PLEN'`);
  3. monta o post por modelo de texto e grava com status 'revisao'.
O post NÃO é publicado aqui: confiança nula → fila da Revisão editorial no admin
(o banco recusa publicar sem aprovação — trigger da migration 0064).

Idempotente: um post por votação (unique origem_tipo, origem_id); votação que já
tem post é pulada, então o texto revisado nunca é sobrescrito.

Env: AQUARIUS_POSTS_DIAS (padrão 7, de 1 a 90). Backfill: workflow
`backfill-posts.yml` com janela maior.

A consulta do órgão na Câmara usa timeout curto (20 s): votação que falha por
lentidão da API não vira post agora, mas é tentada de novo na próxima rodada
enquanto estiver na janela — melhor que travar a rodada ~12 min por votação.
"""

from __future__ import annotations

import os
import traceback
from datetime import datetime, timedelta, timezone

from env_local import carregar_env
from posts.votacao import CAMARA_API, eh_votacao_de_merito, montar_post


def _todas(fabrica, tam: int = 1000) -> list[dict]:
    """Pagina por offset (consultas pequenas e ordenadas)."""
    out: list[dict] = []
    while True:
        lote = fabrica().range(len(out), len(out) + tam - 1).execute().data or []
        out += lote
        if len(lote) < tam:
            return out


def orgao_camara(http, politica, id_fonte: str) -> str | None:
    from pipeline.coletor import obter_com_retry
    corpo = obter_com_retry(http, f"{CAMARA_API}/votacoes/{id_fonte}", politica=politica) or {}
    return (corpo.get("dados") or {}).get("siglaOrgao")


DIAS_MAX = 90


def janela_dias(valor: str | None) -> int:
    """Lê AQUARIUS_POSTS_DIAS; recusa o que não for inteiro entre 1 e DIAS_MAX."""
    dias = int((valor or "7").strip())
    if not 1 <= dias <= DIAS_MAX:
        raise ValueError(f"AQUARIUS_POSTS_DIAS fora de 1..{DIAS_MAX}: {dias}")
    return dias


def main() -> None:
    carregar_env()
    from supabase import create_client
    from pipeline.coletor import PoliticaRetry
    from pipeline.http import ClienteHttpUrllib

    raw = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    http, pol = ClienteHttpUrllib(timeout=20), PoliticaRetry()
    dias = janela_dias(os.environ.get("AQUARIUS_POSTS_DIAS"))
    desde = (datetime.now(timezone.utc) - timedelta(days=dias)).isoformat()

    votacoes = _todas(lambda: raw.table("votacao")
                      .select("id,casa,id_na_fonte,proposicao_id,titulo,resultado,data_hora,synced_at")
                      .gte("data_hora", desde).order("data_hora"))
    ja = {p["origem_id"] for p in _todas(lambda: raw.table("post").select("origem_id")
                                         .eq("origem_tipo", "votacao").gte("data_fato", desde))}
    cont = {"votacoes": len(votacoes), "ja_tinham": 0, "sem_merito": 0, "sem_votos": 0,
            "comissao": 0, "sem_proposicao": 0, "gerados": 0, "falhas": 0}

    for v in votacoes:
        if v["id"] in ja:
            cont["ja_tinham"] += 1
            continue
        if not eh_votacao_de_merito(v.get("titulo")):
            cont["sem_merito"] += 1
            continue
        try:
            votos = _todas(lambda: raw.table("voto_nominal").select("perfil_id,voto")
                           .eq("votacao_id", v["id"]).order("perfil_id"))
            if not votos:
                cont["sem_votos"] += 1
                continue
            if v["casa"] == "camara" and orgao_camara(http, pol, v["id_na_fonte"]) != "PLEN":
                cont["comissao"] += 1
                continue
            if not v.get("proposicao_id"):
                cont["sem_proposicao"] += 1
                continue
            prop = (raw.table("proposicao").select("identificador,id_na_fonte,ementa")
                    .eq("id", v["proposicao_id"]).limit(1).execute().data or [None])[0]
            autores = (raw.table("proposicao_autoria").select("perfil_id,ordem")
                       .eq("proposicao_id", v["proposicao_id"]).execute().data or [])
            try:
                novo = montar_post(v, prop, votos, autores)
            except ValueError:
                cont["sem_proposicao"] += 1
                continue
            post = raw.table("post").insert(novo["post"]).execute().data[0]
            linhas = [{**p, "post_id": post["id"]} for p in novo["perfis"]]
            try:
                for i in range(0, len(linhas), 500):
                    raw.table("post_perfil").insert(linhas[i:i + 500]).execute()
            except Exception:
                # Post sem perfis não pode ficar: a próxima rodada o pularia.
                raw.table("post").delete().eq("id", post["id"]).execute()
                raise
            cont["gerados"] += 1
            print(f"+ {post['titulo']} ({len(linhas)} perfis)", flush=True)
        except Exception:  # noqa: BLE001 — uma votação não derruba a rodada
            cont["falhas"] += 1
            traceback.print_exc()

    print(" · ".join(f"{k}: {n}" for k, n in cont.items()), flush=True)


if __name__ == "__main__":
    main()
