"""Backfill histórico — ingere um intervalo de anos (default 2018–2026).

É o MESMO código do `run_ingestao.py`, mas ITERA ano a ano, ligando TODAS as
áreas (as duas casas) e mapeando cada ano à sua legislatura. Cada `ingerir` de
um ano usa uma janela de ~1 ano terminando em 31/dez daquele ano.

Estratégia (conversada com o usuário): construir a base dos ÚLTIMOS MANDATOS
primeiro (2018–2026 ≈ legislaturas 55/56/57), barato, cobrindo a memória política
viva; o legado mais antigo entra depois, estendendo o intervalo — MUDANÇA DE
CONFIG, não de código.

Idempotente (tudo é upsert): pode rerodar, pode interromper (Ctrl+C) e continuar
— cada ANO é um checkpoint. Anos rodam em ordem crescente de propósito: os
deputados de uma legislatura mais antiga já estão no banco quando os fatos do
ano seguinte precisam resolvê-los.

⚠️ É PESADO — horas e centenas de milhares de chamadas de API (tramitações são
uma consulta por proposição; despesas/discursos uma por parlamentar por ano).
COMECE por um ano só para medir o tempo:

    $env:SUPABASE_URL="..."; $env:SUPABASE_SERVICE_KEY="..."
    $env:AQUARIUS_BACKFILL_INICIO="2025"; $env:AQUARIUS_BACKFILL_FIM="2025"
    py run_backfill.py

Depois solte o intervalo inteiro (INICIO=2018, FIM=2026). Emendas só entram com
`AQUARIUS_TRANSPARENCIA_KEY`; CEAPS e o resto não precisam de chave.
"""

from __future__ import annotations

import os
import traceback
from datetime import date, timedelta

from env_local import carregar_env
from orquestracao.orquestrador import ingerir
from persistencia.supabase_adapter import criar_banco_supabase
from pipeline.coletor import JanelaMovel
from pipeline.http import ClienteHttpUrllib
from senado.despesas import baixar_ceaps_urllib
from transparencia.autores import abrir_mapa_padrao


def legislatura_do_ano(ano: int) -> int:
    """Mapeia um ano-calendário à legislatura predominante (para saber QUAIS
    parlamentares ingerir). 55ª: 2015–2019 · 56ª: 2019–2023 · 57ª: 2023–2027."""
    # Legislaturas de 4 anos a partir de 2015 (55ª). Fórmula geral: 2027 → 58ª.
    return 55 + (max(ano, 2015) - 2015) // 4


def legislatura_que_encerra(ano: int) -> int | None:
    """Legislatura que TERMINA em janeiro deste ano (troca em 1º/fev), ou None.

    Achado 2026-12-04: a despesa de JANEIRO do ano de troca fica sob o
    `idLegislatura` ANTERIOR — para todos, inclusive reeleitos (verificado ao
    vivo: deputado 62881, jan/2019 → 27 linhas na 55ª, 0 na 56ª). Consultar só a
    legislatura do ano perdia janeiro inteiro (2019: 625 linhas em jan contra
    ~24 mil nos outros meses; −R$ 14 mi).
    """
    if ano >= 2019 and (ano - 2015) % 4 == 0:
        return legislatura_do_ano(ano) - 1
    return None


def janelas_do_ano(ano: int, fatias: int = 1) -> list[tuple[date, int]]:
    """Divide um ano em `fatias` janelas (ate, dias) consecutivas, sem buraco.

    fatias=1 preserva o comportamento histórico (366 dias até 31/dez). Com mais
    fatias, cada pedaço GRAVA ao terminar — um ano pesado (ex.: votações da
    Câmara 2025, ~16 mil chamadas, que só gravavam no fim e estouravam as 6h do
    runner) não perde tudo se o job cair no meio."""
    if fatias == 1:
        return [(date(ano, 12, 31), 366)]
    if fatias not in (2, 3, 4, 6, 12):
        raise ValueError(f"fatias deve dividir 12 meses: {fatias}")
    passo = 12 // fatias
    out: list[tuple[date, int]] = []
    for i in range(fatias):
        ini = date(ano, 1 + i * passo, 1)
        mes_fim = (i + 1) * passo
        fim = (date(ano + 1, 1, 1) if mes_fim == 12 else date(ano, mes_fim + 1, 1)) - timedelta(days=1)
        out.append((fim, (fim - ini).days))   # JanelaMovel: [fim - dias, fim]
    return out


def main() -> None:
    carregar_env()  # segredos do .env local (padrão); não sobrescreve o ambiente
    url = os.environ["SUPABASE_URL"]
    key = os.environ["SUPABASE_SERVICE_KEY"]
    inicio = int(os.environ.get("AQUARIUS_BACKFILL_INICIO", "2018"))
    fim = int(os.environ.get("AQUARIUS_BACKFILL_FIM", "2026"))
    fatias = int(os.environ.get("AQUARIUS_BACKFILL_FATIAS", "1"))

    http = ClienteHttpUrllib()
    banco = criar_banco_supabase(url, key)

    # Emendas exigem a chave da Transparência; sem ela, a área é pulada.
    chave_transp = os.environ.get("AQUARIUS_TRANSPARENCIA_KEY")
    cliente_transp = (
        ClienteHttpUrllib(headers_extra={"chave-api-dados": chave_transp})
        if chave_transp else None)
    def _flag(nome: str, padrao: bool = True) -> bool:
        v = os.environ.get(nome)
        if v is None:
            return padrao
        return v.strip().lower() not in ("0", "false", "nao", "não", "off", "no", "")

    # Emendas pelo DOWNLOAD EM MASSA (sem chave): AQUARIUS_EMENDAS_CSV=1 baixa o
    # zip oficial uma vez e serve as páginas da "API" a partir dele.
    if _flag("AQUARIUS_EMENDAS_CSV", padrao=False):
        import urllib.request
        from transparencia.emendas_csv import (
            URL_DOWNLOAD, ClienteCsvEmendas, itens_por_ano, ler_zip)
        print(">>> Baixando emendas (download em massa do Portal)...", flush=True)
        with urllib.request.urlopen(URL_DOWNLOAD, timeout=300) as r:
            cliente_transp = ClienteCsvEmendas(itens_por_ano(ler_zip(r.read())))

    # ÁREAS por env (padrão LIGADO). Para caber no Free e priorizar dinheiro
    # público, desligue as grandes: AQUARIUS_BRONZE=0 (o maior peso — o app lê da
    # camada ouro, não do bronze), AQUARIUS_PROPOSICOES=0, AQUARIUS_VOTACOES=0,
    # AQUARIUS_DISCURSOS=0, AQUARIUS_EVENTOS=0, AQUARIUS_SENADO=0. Mantenha
    # AQUARIUS_DESPESAS=1 (e a chave da Transparência para emendas).
    # AQUARIUS_TRAMITACOES=0 desliga a cauda cara (1 chamada/proposição, ~14,7h/ano)
    # — use no backfill de ATIVIDADE na nuvem para caber em <6h/job; as tramitações
    # entram numa passada própria depois.

    print(f"=== BACKFILL {inicio}–{fim} — PESADO (horas). "
          "Ctrl+C pausa; rerodar continua (idempotente). ===")

    for ano in range(inicio, fim + 1):
        for ate_fatia, dias_fatia in janelas_do_ano(ano, fatias):
            leg = legislatura_do_ano(ano)
            print(f"\n>>> Ano {ano} (legislatura {leg}) até {ate_fatia} — ingerindo...", flush=True)
            try:
                r = ingerir(
                    http, banco,
                    ate=ate_fatia,
                    janela=JanelaMovel(dias=dias_fatia),
                    id_legislatura=leg,
                    legislatura_senado=leg,
                    enriquecer_deputados=_flag("AQUARIUS_ENRIQUECER"),
                    coletar_historico=_flag("AQUARIUS_HISTORICO"),
                    coletar_despesas=_flag("AQUARIUS_DESPESAS"),
                    ano_despesas=ano,
                    cliente_transparencia=cliente_transp,
                    anos_emendas=[ano],
                    coletar_senado=_flag("AQUARIUS_SENADO"),
                    coletar_despesas_senado=_flag("AQUARIUS_CEAPS"),
                    coletar_discursos=_flag("AQUARIUS_DISCURSOS"),
                    coletar_eventos=_flag("AQUARIUS_EVENTOS"),
                    persistir_bronze=_flag("AQUARIUS_BRONZE"),
                    coletar_proposicoes=_flag("AQUARIUS_PROPOSICOES"),
                    coletar_votacoes=_flag("AQUARIUS_VOTACOES"),
                    coletar_votacoes_camara=_flag("AQUARIUS_VOTACOES_CAMARA"),
                    coletar_tramitacoes=_flag("AQUARIUS_TRAMITACOES"),
                    baixar_ceaps=baixar_ceaps_urllib,
                    anos_ceaps=[ano],
                    abrir_mapa_autores=abrir_mapa_padrao,
                )
                print(
                    f"    OK {ano}: perfis={r.perfis_salvos} "
                    f"proposicoes={r.proposicoes_salvas} votos={r.votos_salvos} "
                    f"despesas={r.despesas_salvas} discursos={r.discursos_salvos} "
                    f"eventos={r.eventos_salvos} emendas={r.emendas_salvas} "
                    f"autores_nome={r.autores_emenda_por_nome} "
                    f"materias_sen={r.materias_senado_salvas} "
                    f"votacoes={r.votacoes_salvas} votacoes_sen={r.votacoes_senado_salvas} "
                    f"votos_sen={r.votos_senado_salvos} despesas_sen={r.despesas_senado_salvas} "
                    f"bronze={r.bronze_salvo}",
                    flush=True)
            except KeyboardInterrupt:
                print(f"\n[pausado no ano {ano}. Rerodar continua daqui.]")
                raise
            except Exception:  # noqa: BLE001 — um ano que falha não derruba o backfill
                print(f"    ERRO no ano {ano} — pulando (reveja depois):")
                traceback.print_exc()

        # Janeiro do ano de troca: despesas sob a legislatura que encerra.
        anterior = legislatura_que_encerra(ano)
        if anterior is not None and _flag("AQUARIUS_DESPESAS"):
            print(f"\n>>> Ano {ano}: despesas de janeiro sob a legislatura {anterior}...",
                  flush=True)
            try:
                r = ingerir(
                    http, banco, ate=date(ano, 12, 31), janela=JanelaMovel(dias=366),
                    id_legislatura=anterior, legislatura_senado=anterior,
                    enriquecer_deputados=False, coletar_historico=False,
                    coletar_despesas=True, ano_despesas=ano,
                    cliente_transparencia=None, anos_emendas=[],
                    coletar_senado=False, coletar_despesas_senado=False,
                    coletar_discursos=False, coletar_eventos=False,
                    persistir_bronze=_flag("AQUARIUS_BRONZE"),
                    coletar_proposicoes=False, coletar_votacoes=False,
                    coletar_votacoes_camara=False, coletar_tramitacoes=False,
                    baixar_ceaps=None, anos_ceaps=[],
                    abrir_mapa_autores=abrir_mapa_padrao,
                )
                print(f"    OK {ano} (leg {anterior}): despesas={r.despesas_salvas}", flush=True)
            except Exception:  # noqa: BLE001
                print(f"    ERRO no ano {ano} (legislatura {anterior}) — reveja:")
                traceback.print_exc()

    print("\n=== BACKFILL concluído ===")


if __name__ == "__main__":
    main()
