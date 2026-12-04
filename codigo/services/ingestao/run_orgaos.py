"""Carga de COMISSÕES de cada parlamentar e LIDERANÇAS (migration 0042).

    AQUARIUS_ORGAOS_PARTES=camara,senado,liderancas   (padrão: as três)
    AQUARIUS_ORGAOS_LEGISLATURAS=55,56,57             (Câmara; padrão: 55–57; `vigente` = a da data)

Câmara: `orgaosDeputados-L{leg}.csv` (1 download por legislatura). Senado:
`/senador/{codigo}/comissoes` para cada senador com id_externo. Lideranças:
fotografia atual (`/composicao/lideranca`), recarregada inteira. Membro cujo
parlamentar não está no banco é contado e pulado (não se cria perfil aqui).
Idempotente (upsert pela chave única).
"""
from __future__ import annotations

import os
import traceback
import urllib.request

from env_local import carregar_env
from camara.orgaos_membros import URL_ARQUIVO, membros_do_csv
from pipeline.coletor import PoliticaRetry, obter_com_retry
from pipeline.http import ClienteHttpUrllib
from senado.comissoes_membros import BASE as BASE_SENADO, membros_do_senador
from senado.liderancas import URL as URL_LIDERANCA, liderancas
from run_autorias import _mapa_perfis

LOTE = 500
CONFLITO = "casa,orgao_id_fonte,perfil_id,cargo,data_inicio"


def _upsert(raw, tabela: str, linhas: list[dict], conflito: str) -> int:
    from persistencia.supabase_adapter import _com_retry
    for i in range(0, len(linhas), LOTE):
        lote = linhas[i:i + LOTE]
        _com_retry(lambda l=lote: raw.table(tabela).upsert(l, on_conflict=conflito).execute())
    return len(linhas)


def _sem_repetir(linhas: list[dict]) -> list[dict]:
    """Dois ids de fonte podem apontar o MESMO perfil (§17) → mesma chave no lote."""
    vistas, out = set(), []
    for l in linhas:
        k = (l["casa"], l["orgao_id_fonte"], l["perfil_id"], l["cargo"], l["data_inicio"])
        if k not in vistas:
            vistas.add(k); out.append(l)
    return out


def carregar_camara(raw, legislaturas: list[int]) -> None:
    perfis = _mapa_perfis(raw, "camara")
    for leg in legislaturas:
        url = URL_ARQUIVO.format(leg=leg)
        with urllib.request.urlopen(url, timeout=600) as r:
            membros, descartadas = membros_do_csv(r.read().decode("utf-8"))
        linhas = [{"casa": "camara", "orgao_id_fonte": m["orgao_id_fonte"], "orgao_sigla": m["orgao_sigla"],
                   "orgao_nome": m["orgao_nome"], "perfil_id": perfis[m["id_parlamentar_fonte"]],
                   "cargo": m["cargo"], "data_inicio": m["data_inicio"], "data_fim": m["data_fim"],
                   "source": "camara.orgaos", "source_url": url}
                  for m in membros if m["id_parlamentar_fonte"] in perfis]
        n = _upsert(raw, "orgao_membro", _sem_repetir(linhas), CONFLITO)
        print(f"    OK camara L{leg}: membros={n} sem_perfil={len(membros) - len(linhas)} "
              f"descartadas={descartadas}", flush=True)


def carregar_senado(raw) -> None:
    http, politica = ClienteHttpUrllib(), PoliticaRetry()
    perfis = _mapa_perfis(raw, "senado")
    linhas, falhas = [], 0
    for cod, pid in perfis.items():
        url = f"{BASE_SENADO}/senador/{cod}/comissoes"
        try:
            for m in membros_do_senador(obter_com_retry(http, url, politica=politica)):
                linhas.append({"casa": "senado", "orgao_id_fonte": m["orgao_id_fonte"], "orgao_sigla": m["orgao_sigla"],
                               "orgao_nome": m["orgao_nome"], "perfil_id": pid, "cargo": m["cargo"],
                               "data_inicio": m["data_inicio"], "data_fim": m["data_fim"],
                               "source": "senado.comissoes", "source_url": url})
        except Exception:  # noqa: BLE001 — um senador não derruba a carga
            falhas += 1
            traceback.print_exc()
    n = _upsert(raw, "orgao_membro", _sem_repetir(linhas), CONFLITO)
    print(f"    OK senado: senadores={len(perfis)} membros={n} falhas={falhas}", flush=True)


def carregar_liderancas(raw) -> None:
    http = ClienteHttpUrllib()
    lids = liderancas(obter_com_retry(http, URL_LIDERANCA, politica=PoliticaRetry()))
    if not lids:
        raise RuntimeError("fonte de lideranças voltou vazia — fotografia anterior mantida")
    perfis = {"camara": _mapa_perfis(raw, "camara"), "senado": _mapa_perfis(raw, "senado")}
    linhas = []
    for l in lids:
        linha = {k: v for k, v in l.items() if k not in ("sistema", "id_parlamentar_fonte")}
        linha.update(perfil_id=perfis[l["sistema"]].get(l["id_parlamentar_fonte"]),
                     source="senado.liderancas", source_url=URL_LIDERANCA)
        linhas.append(linha)
    # Fotografia: grava a nova e remove o que saiu da composição atual.
    _upsert(raw, "lideranca", linhas, "codigo_fonte")
    atuais = [l["codigo_fonte"] for l in linhas]
    raw.table("lideranca").delete().not_.in_("codigo_fonte", atuais).execute()
    print(f"    OK liderancas: {len(linhas)} sem_perfil={sum(1 for l in linhas if not l['perfil_id'])}", flush=True)


def main() -> None:
    carregar_env()
    from supabase import create_client
    raw = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    partes = [p.strip() for p in os.environ.get("AQUARIUS_ORGAOS_PARTES", "camara,senado,liderancas").split(",") if p.strip()]
    legs_env = os.environ.get("AQUARIUS_ORGAOS_LEGISLATURAS", "55,56,57")
    if legs_env.strip() == "vigente":
        from datetime import datetime, timezone
        from pipeline.legislatura import legislatura_vigente
        legs = [legislatura_vigente(datetime.now(timezone.utc).date())]
    else:
        legs = [int(x) for x in legs_env.split(",") if x.strip()]
    print(f"=== ÓRGÃOS/LIDERANÇAS: {partes} ===", flush=True)
    for parte in partes:
        try:
            if parte == "camara":
                carregar_camara(raw, legs)
            elif parte == "senado":
                carregar_senado(raw)
            elif parte == "liderancas":
                carregar_liderancas(raw)
        except Exception:  # noqa: BLE001
            print(f"    ERRO em {parte}:")
            traceback.print_exc()


if __name__ == "__main__":
    main()
