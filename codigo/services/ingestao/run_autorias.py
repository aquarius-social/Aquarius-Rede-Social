"""Carga de AUTORIA de proposições (tabela `proposicao_autoria`, migration 0041).

    AQUARIUS_AUTORIA_CASA=camara|senado   (padrão: camara)
    AQUARIUS_AUTORIA_ANO=2023              (padrão: 2018–ano corrente)

Câmara: baixa `proposicoesAutores-{ano}.csv` (1 download por ano) e grava as
autorias das proposições que EXISTEM no banco (o arquivo traz também REQ, INC…,
fora do escopo). Senado: para cada matéria do ano, `/materia/{codigo}` → id do
processo → `/processo/{id}` → autoria. RESUMÍVEL no Senado (pula matéria que já
tem autoria) e IDEMPOTENTE nas duas casas (upsert por proposicao_id+ordem).

Autor parlamentar → perfil pelo id_externo da casa (§6); demais autores ficam
com o nome publicado e `perfil_id` nulo.
"""
from __future__ import annotations

import os
import time
import traceback
import urllib.request
from datetime import datetime, timezone

from env_local import carregar_env
from camara.autorias import URL_ARQUIVO, autorias_do_csv
from pipeline.coletor import PoliticaRetry, obter_com_retry
from pipeline.http import ClienteHttpUrllib
from senado.autorias import BASE as BASE_SENADO, autorias_do_processo

LOTE = 500


def _todas(raw, tabela: str, colunas: str, filtros: dict, ordem: str, tam: int = 1000) -> list[dict]:
    out: list[dict] = []
    inicio = 0
    while True:
        q = raw.table(tabela).select(colunas)
        for k, v in filtros.items():
            q = q.eq(k, v)
        linhas = q.order(ordem).range(inicio, inicio + tam - 1).execute().data
        out.extend(linhas)
        if len(linhas) < tam:
            return out
        inicio += tam


def _mapa_perfis(raw, sistema: str) -> dict[str, str]:
    return {r["identificador"]: r["profile_id"]
            for r in _todas(raw, "id_externo", "identificador,profile_id", {"sistema": sistema}, "identificador")
            if r.get("profile_id")}


def _upsert(raw, linhas: list[dict]) -> int:
    from persistencia.supabase_adapter import _com_retry
    for i in range(0, len(linhas), LOTE):
        lote = linhas[i:i + LOTE]
        _com_retry(lambda l=lote: raw.table("proposicao_autoria")
                   .upsert(l, on_conflict="proposicao_id,ordem").execute())
    return len(linhas)


def _linha(prop_uuid: str, a: dict, perfis: dict[str, str], source: str, url: str) -> dict:
    return {
        "proposicao_id": prop_uuid, "ordem": a["ordem"],
        "perfil_id": perfis.get(a["id_autor_fonte"]) if a["id_autor_fonte"] else None,
        "autor_nome": a["autor_nome"], "tipo_autor": a["tipo_autor"],
        "partido_sigla_na_epoca": a["partido_sigla_na_epoca"], "uf": a["uf"],
        "proponente": a["proponente"], "source": source, "source_url": url,
    }


def rodar_camara(raw, ano: int) -> None:
    url = URL_ARQUIVO.format(ano=ano)
    with urllib.request.urlopen(url, timeout=600) as r:
        texto = r.read().decode("utf-8")
    autorias, descartadas = autorias_do_csv(texto)
    props = {p["id_na_fonte"]: p["id"] for p in
             _todas(raw, "proposicao", "id,id_na_fonte", {"casa_origem": "camara"}, "id_na_fonte")}
    perfis = _mapa_perfis(raw, "camara")
    linhas = [_linha(props[a["id_proposicao_fonte"]], a, perfis, "camara.autorias", url)
              for a in autorias if a["id_proposicao_fonte"] in props]
    _upsert(raw, linhas)
    com_perfil = sum(1 for l in linhas if l["perfil_id"])
    props_cobertas = len({l["proposicao_id"] for l in linhas})
    print(f"    OK camara {ano}: autorias={len(linhas)} proposicoes={props_cobertas} "
          f"com_perfil={com_perfil} fora_do_escopo={len(autorias) - len(linhas)} "
          f"descartadas={descartadas}", flush=True)


def _ja_tem_autoria(raw, uuids: list[str]) -> set[str]:
    feitos: set[str] = set()
    for i in range(0, len(uuids), 200):
        r = raw.table("proposicao_autoria").select("proposicao_id").in_("proposicao_id", uuids[i:i + 200]).execute()
        feitos.update(x["proposicao_id"] for x in r.data)
    return feitos


def rodar_senado(raw, ano: int) -> None:
    http = ClienteHttpUrllib()
    politica = PoliticaRetry()
    perfis = _mapa_perfis(raw, "senado")
    mats = _todas(raw, "proposicao", "id,id_na_fonte", {"casa_origem": "senado", "ano": ano}, "id_na_fonte")
    feitos = _ja_tem_autoria(raw, [m["id"] for m in mats])
    gravadas = sem_processo = sem_autoria = falhas = 0
    inicio = time.time()
    buffer: list[dict] = []
    for i, m in enumerate(mats):
        if m["id"] in feitos:
            continue
        try:
            det = obter_com_retry(http, f"{BASE_SENADO}/materia/{m['id_na_fonte']}", politica=politica)
            idp = (((det or {}).get("DetalheMateria") or {}).get("Materia") or {}) \
                .get("IdentificacaoMateria", {}).get("IdentificacaoProcesso")
            if not idp:
                sem_processo += 1
                continue
            url = f"{BASE_SENADO}/processo/{idp}"
            autorias = autorias_do_processo(obter_com_retry(http, url, politica=politica))
            if not autorias:
                sem_autoria += 1
                continue
            buffer.extend(_linha(m["id"], a, perfis, "senado.autorias", url) for a in autorias)
        except Exception:  # noqa: BLE001 — uma matéria não derruba o ano
            falhas += 1
            traceback.print_exc()
        if len(buffer) >= LOTE:
            gravadas += _upsert(raw, buffer); buffer = []
        if (i + 1) % 200 == 0:
            print(f"    … {i + 1}/{len(mats)} matérias ({time.time() - inicio:.0f}s)", flush=True)
    if buffer:
        gravadas += _upsert(raw, buffer)
    print(f"    OK senado {ano}: materias={len(mats)} ja_feitas={len(feitos)} autorias={gravadas} "
          f"sem_processo={sem_processo} sem_autoria={sem_autoria} falhas={falhas}", flush=True)


def main() -> None:
    carregar_env()
    from supabase import create_client
    raw = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    casa = os.environ.get("AQUARIUS_AUTORIA_CASA", "camara").strip().lower()
    ano_env = os.environ.get("AQUARIUS_AUTORIA_ANO")
    anos = [int(ano_env)] if ano_env else list(range(2018, datetime.now(timezone.utc).year + 1))
    print(f"=== AUTORIA {casa} {anos[0]}–{anos[-1]} ===", flush=True)
    for ano in anos:
        print(f">>> {ano}", flush=True)
        try:
            (rodar_camara if casa == "camara" else rodar_senado)(raw, ano)
        except Exception:  # noqa: BLE001
            print(f"    ERRO no ano {ano}:")
            traceback.print_exc()


if __name__ == "__main__":
    main()
