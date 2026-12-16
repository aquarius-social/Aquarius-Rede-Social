"""Reconciliação banco × fonte oficial (arquivos anuais bulk), por ano.

Nasceu da conferência de 2026-12-04, que achou dois buracos que a coleta
incremental NÃO via: (1) proposições truncadas pelo teto de páginas (corrigido
no coletor); (2) a LISTA `/votacoes?dataInicio=…` da Câmara omite dias inteiros
na própria fonte (28/04/2021: 0 na lista, 197 no arquivo anual). Contar contra o
arquivo anual é a única forma de ver isso — "ausência concluída de amostra".

Partes (`AQUARIUS_RECONC_PARTES`, padrão todas):
  proposicoes — contagem por tipo e por id: arquivo `proposicoes-{ano}.csv` × banco;
                com reparar, grava as faltantes do próprio arquivo (renumeradas
                apresentadas antes de 2018, que nenhuma janela de coleta vê). Confere
                também a SITUAÇÃO de cada uma × `ultimoStatus` do arquivo; com
                reparar, grava a vazia e a desatualizada (nunca apaga).
  tramitacoes — Câmara: última sequência de cada proposição do ano
                (`ultimoStatus_sequencia` do arquivo) × banco; com reparar,
                rebusca a tramitação das defasadas.
  senado_tramitacoes — Senado: nº de informes do `/processo` × banco por matéria
                do ano; com reparar, regrava as que têm informes a menos.
  senado_proposicoes — matérias do Senado: busca do ano na API × banco, ids nos
                dois sentidos; com reparar, grava as faltantes e relê situação e
                tema de todas pelo detalhe (só grava valor não vazio que mudou).
  votacoes    — ids do arquivo `votacoes-{ano}.csv` × banco, nos dois sentidos
                (faltam no banco / sobram no banco, sem estar no arquivo); com
                `AQUARIUS_RECONC_REPARAR=1` busca o DETALHE (+ votos) das que
                faltam e grava (upsert, idempotente). Sobras só são listadas.
  votos       — votos nominais por votação: `votacoesVotos-{ano}.csv` × banco.
                Lista votações com menos/mais votos e as sem voto; com reparar,
                rebusca detalhe + votos das sem voto / com votos a menos.
  senado_votacoes — Senado: API /votacao (não há arquivo anual) × banco — ids nos
                dois sentidos, secreta, data e votos por votação; com reparar,
                regrava o ano da fonte (upsert).
  presencas   — Câmara: sessões deliberativas do PLENÁRIO (`eventos-{ano}.csv` +
                `eventosOrgaos`) e presentes por sessão
                (`eventosPresencaDeputados-{ano}.csv`) × sessao/presenca; com
                reparar, grava sessões faltantes e rebusca a presença (API) das
                sessões sem presença ou com presentes a menos (upsert).
  discursos / senado_discursos — não há arquivo anual: API por parlamentar, de
                TODOS os que exerceram nas legislaturas do ano × banco (ids nos
                dois sentidos, faltantes de quem não tem perfil à parte, link do
                inteiro teor publicado depois); com reparar, regrava (upsert).
  autorias / senado_autorias — autores por proposição, chave (proposição, ordem):
                `proposicoesAutores-{ano}.csv` (Câmara) e `/processo` (Senado) ×
                proposicao_autoria; nome e perfil ligado conferidos; com reparar,
                regrava (upsert). Sobras só são listadas.
  emendas     — Portal da Transparência (zip único) × emenda: chave (código, linha)
                nos dois sentidos, soma e valor por estágio, autor ligado; com
                reparar, regrava (upsert). Sobras só são listadas.
  orgaos / senado_orgaos / liderancas — participações em órgãos: Câmara ×
                `orgaosDeputados-L{leg}.csv` (no job do 1º ano da legislatura no
                recorte), Senado × `/senador/{cod}/comissoes` e lideranças ×
                `/composicao/lideranca` (só no job do ano corrente). Sobras que o
                app mostra como VIGENTES em destaque; com reparar, regrava (upsert).
  despesas    — Câmara: `Ano-{ano}.csv.zip` (linhas e soma de vlrLiquido) ×
                `reconciliacao_despesa('camara.despesas', ano)` (migration 0045).
  ceaps       — Senado: `despesa_ceaps_{ano}.csv` × banco, idem.

Ano: `AQUARIUS_RECONC_ANO` (um por job, para rodar em matriz). Só leitura,
exceto os reparos. Escreve o resumo em $GITHUB_STEP_SUMMARY se houver.
"""

from __future__ import annotations

import csv
import io
import os
import tempfile
import time
import urllib.request
import zipfile
from collections import Counter

from env_local import carregar_env

UA = {"User-Agent": "AquariusIngest/1.0", "Accept": "*/*"}
URL_PROP = "https://dadosabertos.camara.leg.br/arquivos/proposicoes/csv/proposicoes-{ano}.csv"
URL_VOT = "https://dadosabertos.camara.leg.br/arquivos/votacoes/csv/votacoes-{ano}.csv"
URL_VOTOS = "https://dadosabertos.camara.leg.br/arquivos/votacoesVotos/csv/votacoesVotos-{ano}.csv"
URL_EVENTOS = "https://dadosabertos.camara.leg.br/arquivos/eventos/csv/eventos-{ano}.csv"
URL_EVENTOS_ORGAOS = "https://dadosabertos.camara.leg.br/arquivos/eventosOrgaos/csv/eventosOrgaos-{ano}.csv"
URL_PRESENCAS = ("https://dadosabertos.camara.leg.br/arquivos/eventosPresencaDeputados/csv/"
                 "eventosPresencaDeputados-{ano}.csv")
URL_DESP = "https://www.camara.leg.br/cotas/Ano-{ano}.csv.zip"
TIPOS_FONTE = {"PL": "PL", "PLP": "PLP", "PEC": "PEC", "PDL": "PDL", "MPV": "MP"}

csv.field_size_limit(10**9)


def _baixar(url: str, destino: str, tentativas: int = 4) -> str:
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, headers=UA)
            lidos = 0
            with urllib.request.urlopen(req, timeout=300) as r, open(destino, "wb") as f:
                esperado = r.headers.get("Content-Length")
                while bloco := r.read(1 << 20):
                    f.write(bloco)
                    lidos += len(bloco)
            # Download cortado no meio vira CSV "válido" e menor — a conferência
            # concluiria ausência que não existe (2021: 88 de 957 votações).
            download_completo(esperado, lidos)
            return destino
        except Exception:  # noqa: BLE001 — rede de governo: tenta de novo
            if i == tentativas - 1:
                raise
            time.sleep(10 * (i + 1))
    return destino


def download_completo(content_length: str | None, lidos: int) -> None:
    """Recusa download menor que o Content-Length anunciado (sem o cabeçalho, não
    há como saber — aceita)."""
    if content_length and content_length.isdigit() and lidos != int(content_length):
        raise IOError(f"download incompleto: {lidos} de {content_length} bytes")


def _valor(v: str | None) -> float:
    s = (v or "").strip()
    if not s:
        return 0.0
    if "," in s:                       # formato BR: 1.234,56
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return 0.0


def _contar(raw, tabela: str, **filtros) -> int:
    q = raw.table(tabela).select("id", count="exact")
    for k, v in filtros.items():
        q = q.eq(k, v)
    return q.limit(1).execute().count or 0


# -----------------------------------------------------------------------------

def proposicoes(raw, banco_sb, ano: int, tmp: str, reparar: bool) -> list[str]:
    """Contagem por tipo E por id. A coleta busca por janela de `dataApresentacao`
    a partir de 2018; proposição numerada em `ano` mas apresentada antes (renumerada,
    ex.: PL 3520/2019 apresentado em 2000) nunca entra em janela nenhuma — eram as
    165 PL/PLP faltantes de 2018–2022. Com `reparar`, grava as faltantes a partir
    do próprio arquivo, pelo mesmo portão da coleta."""
    url = URL_PROP.format(ano=ano)
    arq = _baixar(url, f"{tmp}/prop.csv")
    linhas: list[dict] = []
    fonte: Counter = Counter()
    with open(arq, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f, delimiter=";"):
            if r.get("siglaTipo") in TIPOS_FONTE and r.get("ano") == str(ano):
                fonte[TIPOS_FONTE[r["siglaTipo"]]] += 1
                linhas.append(r)
    out = []
    for tipo in sorted(set(TIPOS_FONTE.values())):
        banco = _contar(raw, "proposicao", casa_origem="camara", ano=ano, tipo=tipo)
        out.append(_linha(f"proposição {tipo}", fonte[tipo], banco))

    ids = [r["id"] for r in linhas]
    no_banco: dict[str, dict] = {}
    for i in range(0, len(ids), 200):
        res = (raw.table("proposicao").select("id_na_fonte,tipo,numero,ano")
               .eq("casa_origem", "camara").in_("id_na_fonte", ids[i:i + 200]).execute())
        no_banco |= {x["id_na_fonte"]: x for x in res.data or []}
    faltam = [r for r in linhas if r["id"] not in no_banco]
    renum = renumeradas(no_banco, linhas)
    if not faltam and not renum:
        if reparar:
            out.append(_enriquecer_do_arquivo(raw, ano, linhas))
        out += _situacoes_camara(raw, ano, linhas, reparar)
        return out
    if faltam:
        antes = sum(1 for r in faltam if (r.get("dataApresentacao") or "")[:4] < "2018")
        out.append(f"- faltam {len(faltam)} ids ({antes} apresentados antes de 2018 — fora de "
                   f"toda janela de coleta); ex.: " + ", ".join(
                       f"{r['siglaTipo']} {r['numero']}/{r['ano']} (id {r['id']}, apres. "
                       f"{(r.get('dataApresentacao') or '?')[:10]})" for r in faltam[:5]))
    if renum:
        out.append(f"- {len(renum)} renumeradas na fonte (o banco guarda o número antigo); ex.: "
                   + ", ".join(f"{no_banco[r['id']]['tipo']} {no_banco[r['id']]['numero']}/"
                               f"{no_banco[r['id']]['ano']} → {r['siglaTipo']} {r['numero']}/{r['ano']}"
                               for r in renum[:5]))
    if reparar:
        from camara.proposicoes import FONTE, payload_do_arquivo, processar_para_prata
        from persistencia.repositorio import salvar_bronze, salvar_proposicoes
        from pipeline.camadas import RegistroBronze
        bronze = [RegistroBronze.de(FONTE, url, payload_do_arquivo(r)) for r in faltam + renum]
        prata = processar_para_prata(bronze)
        salvar_bronze(banco_sb, bronze)
        n = salvar_proposicoes(banco_sb, prata.aprovados)
        motivos = Counter(v.dimensao for _, v in prata.quarentena)
        out.append(f"- **reparo proposições:** {n} gravadas do arquivo anual; "
                   f"{len(prata.quarentena)} recusadas no portão {dict(motivos) or ''}")
        # depois de gravar: as recém-repostas também precisam de tema/inteiro teor
        out.append(_enriquecer_do_arquivo(raw, ano, linhas))
    out += _situacoes_camara(raw, ano, linhas, reparar)
    return out


def renumeradas(banco: dict[str, dict], linhas: list[dict]) -> list[dict]:
    """Linhas do arquivo cujo id está no banco com OUTRO tipo/número/ano: a Câmara
    renumera (PL 11276/2018 virou PL 1818/2022, mesmo id). O id é a identidade;
    o número que vale é o da fonte hoje."""
    out = []
    for r in linhas:
        b = banco.get(r["id"])
        if b is None:
            continue
        fonte = (TIPOS_FONTE.get(r.get("siglaTipo"), r.get("siglaTipo")),
                 str(r.get("numero")), str(r.get("ano")))
        if fonte != (b.get("tipo"), str(b.get("numero")), str(b.get("ano"))):
            out.append(r)
    return out


def situacao_da_linha(linha: dict) -> str | None:
    """Situação de uma linha do arquivo anual — a mesma regra do detalhe
    (`_situacao`: descrição da situação; sem ela, a da última tramitação)."""
    for campo in ("ultimoStatus_descricaoSituacao", "ultimoStatus_descricaoTramitacao"):
        v = (linha.get(campo) or "").strip()
        if v:
            return v
    return None


def situacoes_a_corrigir(banco: dict[str, str | None],
                         fonte: dict[str, str | None]) -> dict[str, list[tuple[str, str]]]:
    """Por id na fonte: `vazias` = banco sem situação e a fonte tem; `velhas` =
    banco com situação diferente da fonte. Fonte sem situação NUNCA apaga a do
    banco (ausência não é informação). Id que só está num dos lados fica de fora
    (é assunto da conferência de ids)."""
    vazias: list[tuple[str, str]] = []
    velhas: list[tuple[str, str]] = []
    for i, nova in sorted(fonte.items()):
        if not nova or i not in banco:
            continue
        if not banco[i]:
            vazias.append((i, nova))
        elif banco[i] != nova:
            velhas.append((i, nova))
    return {"vazias": vazias, "velhas": velhas}


def _atualizar_em_paralelo(raw, alvos: list[tuple[str, dict]]) -> tuple[int, list[str]]:
    """`alvos` = (uuid da proposição, campos). Update por linha, 8 em paralelo."""
    from concurrent.futures import ThreadPoolExecutor

    def _um(a):
        raw.table("proposicao").update(a[1]).eq("id", a[0]).execute()

    feitas, erros = 0, []
    with ThreadPoolExecutor(max_workers=8) as ex:
        for a, f in [(a, ex.submit(_um, a)) for a in alvos]:
            try:
                f.result()
                feitas += 1
            except Exception as e:  # noqa: BLE001 — uma linha não derruba o ano
                erros.append(f"{a[0]}: {type(e).__name__}")
    return feitas, erros


def _situacoes_camara(raw, ano: int, linhas: list[dict], reparar: bool) -> list[str]:
    """Situação de cada proposição do ano × `ultimoStatus` do arquivo anual. A
    situação muda com o tempo (aprovada, arquivada…) e a coleta diária só vê
    proposição nova — sem isto o app mostraria situação velha para sempre."""
    banco_linhas = list(_paginar(lambda: raw.table("proposicao")
                                 .select("id,id_na_fonte,situacao")
                                 .eq("casa_origem", "camara").eq("ano", ano)))
    uuid = {b["id_na_fonte"]: b["id"] for b in banco_linhas}
    cmp = situacoes_a_corrigir({b["id_na_fonte"]: b.get("situacao") for b in banco_linhas},
                               {r["id"]: situacao_da_linha(r) for r in linhas})
    vaz, vel = cmp["vazias"], cmp["velhas"]
    marca = "✅" if not (vaz or vel) else "⚠️"
    out = [f"- {marca} situação (Câmara {ano}): {len(vaz):,} sem situação no banco · "
           f"{len(vel):,} desatualizadas"]
    if vel:
        out.append("  - ex.: " + "; ".join(f"{i} → {n}" for i, n in vel[:3]))
    if reparar and (vaz or vel):
        feitas, erros = _atualizar_em_paralelo(
            raw, [(uuid[i], {"situacao": n}) for i, n in vaz + vel])
        txt = f"- **reparo situação:** {feitas} gravadas do arquivo anual"
        if erros:
            txt += f" · ⚠️ {len(erros)} falharam (ex.: {erros[0]})"
        out.append(txt)
    return out


def campos_a_atualizar(atual: dict, enr: dict) -> dict:
    """Do enriquecimento vindo da fonte, só o que é NÃO vazio e diferente do
    guardado. Fonte sem o campo não apaga o do banco."""
    return {k: v for k, v in enr.items() if v and atual.get(k) != v}


def senado_proposicoes(raw, banco_sb, ano: int, reparar: bool) -> list[str]:
    """Matérias do Senado apresentadas no ano: `/materia/pesquisa/lista` (a mesma
    busca da coleta, por sigla, incluindo PLS/PLC/PDS até 2019) × banco, ids nos
    dois sentidos. Com reparar: grava as faltantes e relê situação e tema de TODAS
    as matérias do ano pelo detalhe (situação muda com o tempo; a coleta diária
    só vê matéria nova). Sobras só são listadas."""
    from concurrent.futures import ThreadPoolExecutor
    from pipeline.coletor import PoliticaRetry
    from pipeline.http import ClienteHttpUrllib
    from senado.materias import (BASE, FONTE, coletar_bronze_materias,
                                 processar_materias_para_prata, siglas_para_janela)
    from run_materia_detalhe_senado import enriquecimento_da_materia

    ini = f"{ano}-01-01"
    bronze = coletar_bronze_materias(
        ClienteHttpUrllib(timeout=180), data_inicio=ini, data_fim=f"{ano}-12-31",
        siglas=siglas_para_janela(ini), politica=PoliticaRetry())
    fonte = {str(b.payload.get("Codigo")): b for b in bronze if b.payload.get("Codigo")}

    def _banco():
        return list(_paginar(lambda: raw.table("proposicao")
                             .select("id,id_na_fonte,situacao,tema")
                             .eq("casa_origem", "senado")
                             .gte("data_apresentacao", ini)
                             .lte("data_apresentacao", f"{ano}-12-31")))
    banco = _banco()
    ids_banco = {b["id_na_fonte"] for b in banco}
    faltam = sorted(set(fonte) - ids_banco)
    sobram = sorted(ids_banco - set(fonte))
    out = [_linha("matérias do Senado (ids)", len(fonte), len(banco))]
    if faltam:
        out.append(f"- faltam {len(faltam)} no banco; ex.: " + ", ".join(
            f"{fonte[c].payload.get('DescricaoIdentificacao') or c} ({c})" for c in faltam[:5]))
    if sobram:
        out.append(f"- sobram {len(sobram)} no banco sem estar na busca do ano "
                   f"(só listadas); ex.: {', '.join(sobram[:10])}")
    sem_sit = sum(1 for b in banco if not b.get("situacao"))
    out.append(f"- {'✅' if not sem_sit else '⚠️'} {sem_sit} matérias sem situação no banco")
    if not reparar:
        return out

    if faltam:
        from persistencia.repositorio import salvar_bronze, salvar_proposicoes
        novos = [fonte[c] for c in faltam]
        prata = processar_materias_para_prata(novos)
        salvar_bronze(banco_sb, novos, chave_id="Codigo")
        n = salvar_proposicoes(banco_sb, prata.aprovados, source=FONTE, source_url=BASE)
        out.append(f"- **reparo matérias:** {n} gravadas da fonte; "
                   f"{len(prata.quarentena)} recusadas no portão")
        banco = _banco()

    def _uma(b):
        return b, enriquecimento_da_materia(ClienteHttpUrllib(timeout=60), PoliticaRetry(),
                                            b["id_na_fonte"])
    alvos: list[tuple[str, dict]] = []
    preenchidas = mudaram = 0
    erros: list[str] = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        for f in [ex.submit(_uma, b) for b in banco]:
            try:
                b, enr = f.result()
            except Exception as e:  # noqa: BLE001 — sem resposta fica fora da conta
                erros.append(f"{type(e).__name__}: {str(e)[:80]}")
                continue
            campos = campos_a_atualizar(b, enr)
            if campos:
                alvos.append((b["id"], campos))
                if "situacao" in campos:
                    if b.get("situacao"):
                        mudaram += 1
                    else:
                        preenchidas += 1
    feitas, falhas = _atualizar_em_paralelo(raw, alvos)
    txt = (f"- **reparo situação/tema:** {feitas} matérias regravadas "
           f"({preenchidas} situações preenchidas, {mudaram} mudaram na fonte)")
    if falhas:
        txt += f" · ⚠️ {len(falhas)} falharam"
    out.append(txt)
    if erros:
        out.append(f"- ❌ {len(erros)} matérias sem resposta da API (fora da conta); ex.: {erros[0]}")
    return out


def _enriquecer_do_arquivo(raw, ano: int, linhas: list[dict]) -> str:
    """Preenche `tema` e `inteiro_teor_url` (e `situacao`, se vazia) das proposições
    do ano que estão SEM tema e SEM inteiro teor, a partir do arquivo anual. Na
    coleta normal esses campos vêm do detalhe, mas o run_proposicao_detalhe pula
    quem já tem situação — caso das repostas pelo arquivo. Só preenche campo vazio;
    nunca sobrescreve."""
    from camara.proposicoes import enriquecimento_do_arquivo
    vazias = []
    inicio = 0
    while True:
        lote = (raw.table("proposicao").select("id,id_na_fonte,situacao")
                .eq("casa_origem", "camara").eq("ano", ano)
                .is_("tema", "null").is_("inteiro_teor_url", "null")
                .range(inicio, inicio + 999).execute().data or [])
        vazias.extend(lote)
        if len(lote) < 1000:
            break
        inicio += 1000
    por_id = {r["id"]: r for r in linhas}
    feitas = 0
    falhas: list[str] = []
    for v in vazias:
        r = por_id.get(v["id_na_fonte"])
        if r is None:
            continue
        enr = enriquecimento_do_arquivo(r)
        if v.get("situacao"):
            enr.pop("situacao")
        enr = {k: x for k, x in enr.items() if x}
        if enr:
            try:
                raw.table("proposicao").update(enr).eq("id", v["id"]).execute()
                feitas += 1
            except Exception as e:  # noqa: BLE001 — uma linha não derruba o ano
                falhas.append(f"{v['id_na_fonte']}: {type(e).__name__}")
    txt = (f"- tema/inteiro teor do arquivo: {feitas} de {len(vazias)} proposições "
           f"sem os dois preenchidas")
    if falhas:
        txt += f" · ⚠️ {len(falhas)} falharam (ex.: {', '.join(falhas[:3])})"
    return txt


def votacoes(raw, banco_sb, ano: int, tmp: str, reparar: bool) -> list[str]:
    arq = _baixar(URL_VOT.format(ano=ano), f"{tmp}/vot.csv")
    from camara.votacoes import data_hora_do_fato
    with open(arq, encoding="utf-8-sig") as f:
        linhas = [r for r in csv.DictReader(f, delimiter=";") if r.get("id")]
    ids = [r["id"] for r in linhas]
    esperado = {r["id"]: data_hora_do_fato(r.get("data"), r.get("dataHoraRegistro"))
                for r in linhas}
    no_banco: set[str] = set()
    datas_erradas: list[tuple[str, str, str]] = []
    for i in range(0, len(ids), 200):
        lote = ids[i:i + 200]
        res = (raw.table("votacao").select("id_na_fonte,data_hora")
               .eq("casa", "camara").in_("id_na_fonte", lote).execute())
        for x in res.data or []:
            no_banco.add(x["id_na_fonte"])
            if data_hora_divergente(x.get("data_hora"), esperado.get(x["id_na_fonte"])):
                datas_erradas.append((x["id_na_fonte"], x["data_hora"],
                                      esperado[x["id_na_fonte"]]))
    faltam = [v for v in ids if v not in no_banco]
    out = [_linha("votação (ids do arquivo no banco)", len(ids), len(no_banco))]
    if faltam:
        out.append(f"- faltavam {len(faltam)}; ex.: {', '.join(faltam[:5])}")
    if datas_erradas:
        ex = ", ".join(f"{v} ({b[:10]}→{e[:10]})" for v, b, e in datas_erradas[:5])
        out.append(f"- ⚠️ {len(datas_erradas)} com data do LANÇAMENTO, não da votação; ex.: {ex}")
        if reparar:
            for v, _, e in datas_erradas:
                (raw.table("votacao").update({"data_hora": f"{_norm_ts(e)}+00:00"})
                 .eq("casa", "camara").eq("id_na_fonte", v).execute())
            out.append(f"- **reparo:** {len(datas_erradas)} datas corrigidas para a da votação")
    so_banco = sobras(set(ids), set(_ids_votacao_banco_no_ano(raw, ano)))
    if so_banco:
        out.append(f"- ⚠️ sobram {len(so_banco)} no banco (data em {ano}, fora do arquivo); "
                   f"ex.: {', '.join(so_banco[:8])}")
        estado = _estado_na_api(so_banco)
        removidas = [v for v, e in estado.items() if e == "removida"]
        out.append(f"- na API: {len(removidas)} removidas da fonte (404), "
                   f"{sum(1 for e in estado.values() if e == 'existe')} ainda existem, "
                   f"{sum(1 for e in estado.values() if e == 'indeterminado')} indeterminadas")
        if removidas:
            out.append(f"- removidas da fonte: {', '.join(removidas)}")
    if reparar and faltam:
        out.append(f"- **reparo:** {_reparar_votacoes(banco_sb, faltam)}")
    return out


def _ids_votacao_banco_no_ano(raw, ano: int) -> dict[str, str]:
    """{id_na_fonte: uuid} das votações da Câmara com data no ano. O banco guarda
    a hora LOCAL da fonte (Brasília) no campo timestamptz como se fosse UTC —
    convenção de toda a base —, então o corte de ano é em +00:00. Pagina por keyset."""
    out: dict[str, str] = {}
    ultimo = None
    while True:
        q = (raw.table("votacao").select("id,id_na_fonte").eq("casa", "camara")
             .gte("data_hora", f"{ano}-01-01T00:00:00+00:00")
             .lt("data_hora", f"{ano + 1}-01-01T00:00:00+00:00")
             .order("id").limit(1000))
        if ultimo is not None:
            q = q.gt("id", ultimo)
        linhas = q.execute().data or []
        for l in linhas:
            out[l["id_na_fonte"]] = l["id"]
        if len(linhas) < 1000:
            return out
        ultimo = linhas[-1]["id"]


def _norm_ts(v: str | None) -> str:
    """'2020-11-17 14:11:47+00' / '2019-02-20' → '2020-11-17T14:11:47' / '2019-02-20T00:00:00'."""
    t = (v or "").replace(" ", "T")[:19]
    return t + "T00:00:00"[len(t) - 10:] if len(t) < 19 else t


def data_hora_divergente(banco: str | None, esperado: str | None) -> bool:
    """O banco guarda a hora local como UTC; compara só os 19 caracteres."""
    if not esperado:
        return False
    return _norm_ts(banco) != _norm_ts(esperado)


def classificar_resposta(status: int | None) -> str:
    """404 → 'removida' (a Câmara apagou a votação); 2xx → 'existe'; resto
    (5xx, timeout, 4xx não-404) → 'indeterminado' — nunca concluir remoção."""
    if status == 404:
        return "removida"
    if status is not None and 200 <= status < 300:
        return "existe"
    return "indeterminado"


def _estado_na_api(ids: list[str], recurso: str = "votacoes") -> dict[str, str]:
    from pipeline.coletor import ErroFalha, ErroInstabilidade, PoliticaRetry, obter_com_retry
    from pipeline.http import ClienteHttpUrllib
    http, pol = ClienteHttpUrllib(), PoliticaRetry()
    out: dict[str, str] = {}
    for v in ids:
        try:
            obter_com_retry(http, f"https://dadosabertos.camara.leg.br/api/v2/{recurso}/{v}",
                            politica=pol)
            out[v] = classificar_resposta(200)
        except ErroFalha as e:
            out[v] = classificar_resposta(getattr(e, "status", None))
        except (ErroInstabilidade, Exception):  # noqa: BLE001
            out[v] = "indeterminado"
    return out


def sobras(ids_fonte: set[str], ids_banco: set[str]) -> list[str]:
    """Ids no banco que o arquivo anual oficial não tem (ordenados)."""
    return sorted(ids_banco - ids_fonte)


def contar_votos_arquivo(linhas) -> Counter:
    """Votos por `idVotacao` no `votacoesVotos-{ano}.csv` (um por deputado).
    "Artigo 17" (quem presidiu) não conta: o coletor não o grava como voto, por
    regra (Metodologia §10, `ROTULOS_PRESIDENCIA`) — contar seria apontar como
    falta o que é correto."""
    from camara.votacoes import ROTULOS_PRESIDENCIA
    c: Counter = Counter()
    vistos: set[tuple[str, str]] = set()
    for r in linhas:
        vid, dep = r.get("idVotacao"), r.get("deputado_id")
        voto = (r.get("voto") or "").strip()
        if not voto or voto in ROTULOS_PRESIDENCIA:   # vazio: fonte sem posição (ex.: 2175857-4)
            continue
        if not vid or not dep or (vid, dep) in vistos:
            continue
        vistos.add((vid, dep))
        c[vid] += 1
    return c


def comparar_votos(fonte: Counter, banco: Counter) -> dict[str, list[tuple[str, int, int]]]:
    """Por votação presente na FONTE: `sem_votos` (banco 0), `a_menos`, `a_mais`.
    Cada item: (id, fonte, banco)."""
    out: dict[str, list[tuple[str, int, int]]] = {"sem_votos": [], "a_menos": [], "a_mais": []}
    for vid in sorted(fonte):
        f, b = fonte[vid], banco.get(vid, 0)
        if b == 0:
            out["sem_votos"].append((vid, f, b))
        elif b < f:
            out["a_menos"].append((vid, f, b))
        elif b > f:
            out["a_mais"].append((vid, f, b))
    return out


def _contar_votos_banco(raw, uuid_de: dict[str, str]) -> Counter:
    """Votos gravados por votação: {id_na_fonte: n}, dado {id_na_fonte: uuid}."""
    vid_de = {u: v for v, u in uuid_de.items()}
    banco: Counter = Counter()
    uuids = list(vid_de)
    for i in range(0, len(uuids), 20):
        lote = uuids[i:i + 20]
        inicio = 0
        while True:
            linhas = (raw.table("voto_nominal").select("votacao_id")
                      .in_("votacao_id", lote).order("votacao_id").order("perfil_id")
                      .range(inicio, inicio + 999).execute().data or [])
            for l in linhas:
                banco[vid_de[l["votacao_id"]]] += 1
            if len(linhas) < 1000:
                break
            inicio += 1000
    return banco


def esperado_senado(payloads: list[dict]) -> dict[str, dict]:
    """Por votação da fonte (/votacao do Senado): secreta, data e quantos votos o
    coletor deve gravar — só os que `_mapear_voto` reconhece (presidência, 'NA' e
    o 'Votou' da secreta ficam fora por regra); secreta não grava nenhum."""
    from senado.votacoes import _como_lista, _mapear_voto
    out: dict[str, dict] = {}
    for p in payloads:
        idf = str(p.get("codigoSessaoVotacao") or "")
        if not idf:
            continue
        sec = str(p.get("votacaoSecreta") or "").upper() == "S"
        n = 0 if sec else sum(1 for v in _como_lista(p.get("votos"))
                              if _mapear_voto(v.get("siglaVotoParlamentar")) is not None)
        out[idf] = {"secreta": sec, "n": n, "data": str(p.get("dataSessao") or "")[:10]}
    return out


def senado_votacoes(raw, banco_sb, ano: int, reparar: bool) -> list[str]:
    from pipeline.http import ClienteHttpUrllib
    from senado.votacoes import coletar_bronze_votacoes_senado
    http = ClienteHttpUrllib()
    bronze = coletar_bronze_votacoes_senado(
        http, data_inicio=f"{ano}-01-01", data_fim=f"{ano}-12-31")
    esp = esperado_senado([b.payload for b in bronze])
    ids = list(esp)
    uuid_de: dict[str, str] = {}
    divergencias: list[str] = []
    for i in range(0, len(ids), 200):
        res = (raw.table("votacao").select("id,id_na_fonte,secreta,data_hora")
               .eq("casa", "senado").in_("id_na_fonte", ids[i:i + 200]).execute())
        for x in res.data or []:
            v = x["id_na_fonte"]
            uuid_de[v] = x["id"]
            if bool(x.get("secreta")) != esp[v]["secreta"]:
                divergencias.append(f"{v} secreta banco={x.get('secreta')}")
            if str(x.get("data_hora") or "")[:10] != esp[v]["data"]:
                divergencias.append(f"{v} data {str(x.get('data_hora'))[:10]}→{esp[v]['data']}")
    faltam = [v for v in ids if v not in uuid_de]
    out = [_linha("Senado votação (ids da API no banco)", len(ids), len(uuid_de))]
    if faltam:
        out.append(f"- faltam {len(faltam)}; ex.: {', '.join(faltam[:8])}")
    if divergencias:
        out.append(f"- ⚠️ {len(divergencias)} divergências de campo; ex.: {'; '.join(divergencias[:5])}")
    no_ano: set[str] = set()
    ultimo = None
    while True:
        q = (raw.table("votacao").select("id,id_na_fonte").eq("casa", "senado")
             .gte("data_hora", f"{ano}-01-01T00:00:00+00:00")
             .lt("data_hora", f"{ano + 1}-01-01T00:00:00+00:00").order("id").limit(1000))
        if ultimo is not None:
            q = q.gt("id", ultimo)
        linhas = q.execute().data or []
        no_ano |= {l["id_na_fonte"] for l in linhas}
        if len(linhas) < 1000:
            break
        ultimo = linhas[-1]["id"]
    so_banco = sobras(set(ids), no_ano)
    if so_banco:
        out.append(f"- ⚠️ sobram {len(so_banco)} no banco (data em {ano}, fora da API); "
                   f"ex.: {', '.join(so_banco[:8])}")
    fonte_votos = Counter({v: e["n"] for v, e in esp.items() if v in uuid_de and e["n"]})
    banco_votos = _contar_votos_banco(raw, uuid_de)
    out.append(_linha("Senado votos nominais (votações no banco)",
                      sum(fonte_votos.values()), sum(banco_votos.values())))
    cmp = comparar_votos(fonte_votos, banco_votos)
    for k, rot in (("sem_votos", "sem nenhum voto no banco"),
                   ("a_menos", "com votos a menos"), ("a_mais", "com votos a mais")):
        itens = cmp[k]
        if itens:
            soma = sum(f - b for _, f, b in itens)
            ex = ", ".join(f"{v} ({f}→{b})" for v, f, b in itens[:5])
            out.append(f"- {len(itens):,} votações {rot} (Δ votos {-soma:+,}); ex.: {ex}")
    secretas_com_voto = [v for v, e in esp.items() if e["secreta"] and banco_votos.get(v)]
    if secretas_com_voto:
        out.append(f"- 🔴 {len(secretas_com_voto)} secretas COM voto nominal no banco; "
                   f"ex.: {', '.join(secretas_com_voto[:5])}")
    precisa = faltam or divergencias or cmp["sem_votos"] or cmp["a_menos"]
    if reparar and precisa:
        out.append(f"- **reparo:** {_reparar_senado(banco_sb, ano)}")
    return out


def _reparar_senado(banco, ano: int) -> str:
    """Regrava o ano inteiro da fonte (upsert idempotente por votação e por voto)."""
    from persistencia.repositorio import (
        lookup_id_externo, salvar_votacoes, salvar_votos_nominais)
    from pipeline.http import ClienteHttpUrllib
    from senado.votacoes import BASE, rodada_votacoes_senado
    r = rodada_votacoes_senado(
        ClienteHttpUrllib(), data_inicio=f"{ano}-01-01", data_fim=f"{ano}-12-31",
        canario_validado=True, linha_base=None, lookup=lookup_id_externo(banco))
    if r.votacoes_prata is None:
        return f"rodada sem prata ({r.estado.name}: {r.detalhe})"
    n = salvar_votacoes(banco, r.votacoes_prata.aprovados,
                        source="senado.votacoes", source_url=BASE)
    votos = sum(salvar_votos_nominais(banco, idf, res, casa="senado")
                for idf, res in r.nominais.items())
    return (f"{n} votações e {votos} votos regravados; "
            f"{len(r.votacoes_prata.quarentena)} em quarentena")


def sessoes_plenario_do_arquivo(eventos, eventos_orgaos) -> dict[str, str]:
    """{id do evento: dataHoraInicio} das SESSÕES DELIBERATIVAS do Plenário — o
    mesmo recorte do coletor (codTipoEvento 110/204 = 'Sessão Deliberativa',
    órgão PLEN)."""
    from camara.presenca import ORGAO_PLENARIO
    plen = {r.get("idEvento") for r in eventos_orgaos if r.get("siglaOrgao") == ORGAO_PLENARIO}
    return {e["id"]: e.get("dataHoraInicio") or "" for e in eventos
            if e.get("id") and e.get("descricaoTipo") == "Sessão Deliberativa"
            and e["id"] in plen}


def presentes_do_arquivo(linhas, sessoes: set[str]) -> Counter:
    """Deputados distintos presentes por sessão (só as sessões do recorte)."""
    vistos: set[tuple[str, str]] = set()
    c: Counter = Counter()
    for r in linhas:
        ev, dep = r.get("idEvento"), r.get("idDeputado")
        if ev in sessoes and dep and (ev, dep) not in vistos:
            vistos.add((ev, dep))
            c[ev] += 1
    return c


def presencas_camara(raw, banco_sb, ano: int, tmp: str, reparar: bool) -> list[str]:
    def ler(url, nome):
        with open(_baixar(url.format(ano=ano), f"{tmp}/{nome}"), encoding="utf-8-sig") as f:
            return list(csv.DictReader(f, delimiter=";"))
    sessoes = sessoes_plenario_do_arquivo(ler(URL_EVENTOS, "ev.csv"),
                                          ler(URL_EVENTOS_ORGAOS, "evo.csv"))
    with open(_baixar(URL_PRESENCAS.format(ano=ano), f"{tmp}/pres.csv"), encoding="utf-8-sig") as f:
        fonte = presentes_do_arquivo(csv.DictReader(f, delimiter=";"), set(sessoes))
    ids = list(sessoes)
    uuid_de: dict[str, str] = {}
    for i in range(0, len(ids), 200):
        res = (raw.table("sessao").select("id,id_fonte").eq("casa", "camara")
               .in_("id_fonte", ids[i:i + 200]).execute())
        uuid_de.update({x["id_fonte"]: x["id"] for x in res.data or []})
    faltam = [v for v in ids if v not in uuid_de]
    out = [_linha("sessões deliberativas do Plenário (ids do arquivo no banco)",
                  len(ids), len(uuid_de))]
    if faltam:
        out.append(f"- faltam {len(faltam)}; ex.: {', '.join(faltam[:8])}")
    no_ano: set[str] = set()
    ultimo = None
    while True:
        q = (raw.table("sessao").select("id,id_fonte").eq("casa", "camara")
             .gte("data_hora", f"{ano}-01-01T00:00:00+00:00")
             .lt("data_hora", f"{ano + 1}-01-01T00:00:00+00:00").order("id").limit(1000))
        if ultimo is not None:
            q = q.gt("id", ultimo)
        linhas = q.execute().data or []
        no_ano |= {l["id_fonte"] for l in linhas}
        if len(linhas) < 1000:
            break
        ultimo = linhas[-1]["id"]
    so_banco = sobras(set(ids), no_ano)
    if so_banco:
        out.append(f"- ⚠️ sobram {len(so_banco)} sessões no banco (data em {ano}, fora do "
                   f"recorte do arquivo); ex.: {', '.join(so_banco[:8])}")
    vid_de = {u: v for v, u in uuid_de.items()}
    banco: Counter = Counter()
    uuids = list(vid_de)
    for i in range(0, len(uuids), 10):
        lote, inicio = uuids[i:i + 10], 0
        while True:
            linhas = (raw.table("presenca").select("sessao_id").in_("sessao_id", lote)
                      .eq("presente", True).order("sessao_id").order("perfil_id")
                      .range(inicio, inicio + 999).execute().data or [])
            for l in linhas:
                banco[vid_de[l["sessao_id"]]] += 1
            if len(linhas) < 1000:
                break
            inicio += 1000
    fonte_no_banco = Counter({v: n for v, n in fonte.items() if v in uuid_de})
    # Sessão que o ARQUIVO publica sem lista (a API tem): não é comparável — entra
    # à parte, senão os presentes que o banco tem dela viram "sobra" falsa.
    sem_lista = [v for v in ids if not fonte.get(v)]
    banco_comparavel = sum(n for v, n in banco.items() if fonte.get(v))
    out.append(_linha("presentes (sessões com lista no arquivo)",
                      sum(fonte_no_banco.values()), banco_comparavel))
    if sem_lista:
        com_banco = sum(1 for v in sem_lista if banco.get(v))
        out.append(f"- {len(sem_lista)} sessões que o arquivo publica SEM lista de presença "
                   f"({com_banco} têm a lista no banco, vinda da API); "
                   f"ex.: {', '.join(sem_lista[:5])}")
    cmp = comparar_votos(fonte_no_banco, banco)
    for k, rot in (("sem_votos", "sem nenhum presente no banco"),
                   ("a_menos", "com presentes a menos"), ("a_mais", "com presentes a mais")):
        itens = cmp[k]
        if itens:
            soma = sum(f - b for _, f, b in itens)
            ex = ", ".join(f"{v} ({f}→{b})" for v, f, b in itens[:5])
            out.append(f"- {len(itens):,} sessões {rot} (Δ {-soma:+,}); ex.: {ex}")
    rebuscar = faltam + [v for v, _, _ in cmp["sem_votos"] + cmp["a_menos"]]
    if reparar and rebuscar:
        out.append(f"- **reparo:** {_reparar_presencas(banco_sb, ano, faltam, rebuscar)}")
    return out


def _reparar_presencas(banco, ano: int, faltam: list[str], rebuscar: list[str]) -> str:
    from camara.presenca import rodada_presencas, rodada_sessoes
    from persistencia.repositorio import lookup_id_externo, salvar_presencas, salvar_sessoes
    from pipeline.coletor import PoliticaRetry
    from pipeline.http import ClienteHttpUrllib
    http, pol, lookup = ClienteHttpUrllib(), PoliticaRetry(), lookup_id_externo(banco)
    sess = 0
    if faltam:
        rs = rodada_sessoes(http, data_inicio=f"{ano}-01-01", data_fim=f"{ano}-12-31",
                            canario_validado=True, linha_base=None, politica=pol)
        alvo = [x for x in (rs.prata.aprovados if rs.prata else []) if x["id_fonte"] in set(faltam)]
        if alvo:
            salvar_sessoes(banco, alvo)
        sess = len(alvo)
    linhas = vazias = falhas = 0
    for idf in dict.fromkeys(rebuscar):
        try:
            rp = rodada_presencas(http, idf, canario_validado=True, linha_base=None, politica=pol)
            if rp.prata is None or not rp.prata.aprovados:
                vazias += 1
                continue
            linhas += salvar_presencas(banco, idf, rp.prata.aprovados, lookup)
        except Exception:  # noqa: BLE001 — uma sessão não derruba o ano
            falhas += 1
    return (f"{sess} sessões gravadas; {linhas} presenças regravadas; "
            f"{vazias} sem lista na API; {falhas} falhas")


def votos_camara(raw, banco_sb, ano: int, tmp: str, reparar: bool = False) -> list[str]:
    arq = _baixar(URL_VOTOS.format(ano=ano), f"{tmp}/votos.csv")
    with open(arq, encoding="utf-8-sig") as f:
        fonte = contar_votos_arquivo(csv.DictReader(f, delimiter=";"))
    uuid_de: dict[str, str] = {}
    ids = list(fonte)
    for i in range(0, len(ids), 200):
        res = (raw.table("votacao").select("id,id_na_fonte").eq("casa", "camara")
               .in_("id_na_fonte", ids[i:i + 200]).execute())
        uuid_de.update({x["id_na_fonte"]: x["id"] for x in res.data or []})
    banco = _contar_votos_banco(raw, uuid_de)
    sem_votacao = [v for v in fonte if v not in uuid_de]
    cmp = comparar_votos({v: n for v, n in fonte.items() if v in uuid_de}, banco)
    out = [_linha("votos nominais (votações no banco)",
                  sum(n for v, n in fonte.items() if v in uuid_de), sum(banco.values())),
           f"- votações com voto no arquivo: {len(fonte):,}; sem a votação no banco: {len(sem_votacao):,}"]
    for k, rot in (("sem_votos", "sem nenhum voto no banco"),
                   ("a_menos", "com votos a menos"), ("a_mais", "com votos a mais")):
        itens = cmp[k]
        if itens:
            soma = sum(f - b for _, f, b in itens)
            ex = ", ".join(f"{v} ({f}→{b})" for v, f, b in itens[:5])
            out.append(f"- {len(itens):,} votações {rot} (Δ votos {-soma:+,}); ex.: {ex}")
    rebuscar = [v for v, _, _ in cmp["sem_votos"] + cmp["a_menos"]]
    if reparar and rebuscar:
        # Rebusca detalhe + votos na API e regrava (upsert por votação/perfil).
        out.append(f"- **reparo de votos:** {_reparar_votacoes(banco_sb, rebuscar)}")
    return out


def _reparar_votacoes(banco, faltam: list[str]) -> str:
    from camara.votacoes import rodada_votacoes_por_ids
    from persistencia.repositorio import (
        lookup_id_externo, salvar_bronze, salvar_votacoes, salvar_votos_nominais)
    from pipeline.coletor import PoliticaRetry
    from pipeline.http import ClienteHttpUrllib

    http, politica, lookup = ClienteHttpUrllib(), PoliticaRetry(), lookup_id_externo(banco)
    gravadas = votos = sem_detalhe = 0
    for i in range(0, len(faltam), 50):
        lote = faltam[i:i + 50]
        r = rodada_votacoes_por_ids(http, lote, lookup=lookup, politica=politica)
        if r.votacoes_prata is None:
            sem_detalhe += len(lote)
            continue
        sem_detalhe += len(lote) - len(r.detalhes_bronze)
        salvar_bronze(banco, r.detalhes_bronze)
        for vid, vb in r.votos_bronze.items():
            salvar_bronze(banco, vb, id_na_fonte_de=lambda x, vid=vid: (
                f"{vid}:{(x.payload.get('deputado_') or {}).get('id')}"))
        gravadas += salvar_votacoes(banco, r.votacoes_prata.aprovados)
        for vid, rv in r.nominais.items():
            votos += salvar_votos_nominais(banco, vid, rv.resolvidos)
        print(f"  reparo: {min(i + 50, len(faltam))}/{len(faltam)} "
              f"gravadas={gravadas} votos={votos}", flush=True)
    return f"{gravadas} votações e {votos} votos gravados; {sem_detalhe} sem detalhe na fonte"


def despesas_camara(raw, ano: int, tmp: str) -> list[str]:
    arq = _baixar(URL_DESP.format(ano=ano), f"{tmp}/desp.zip")
    n = n_dep = 0
    soma = soma_dep = 0.0
    with zipfile.ZipFile(arq) as z, z.open(z.namelist()[0]) as f:
        for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"), delimiter=";"):
            v = _valor(r.get("vlrLiquido"))
            n += 1
            soma += v
            if (r.get("ideCadastro") or "").strip():   # sem ideCadastro = liderança
                n_dep += 1
                soma_dep += v
    b = raw.rpc("reconciliacao_despesa", {"p_source": "camara.despesas", "p_ano": ano}).execute().data[0]
    return [_linha("despesa Câmara (linhas, só deputados)", n_dep, b["registros"]),
            _linha_valor("despesa Câmara (R$ líquido, só deputados)", soma_dep, float(b["soma_liquido"])),
            f"- arquivo inteiro (com lideranças): {n:,} linhas, R$ {soma:,.2f}"]


def ceaps(raw, banco_sb, ano: int, reparar: bool) -> list[str]:
    from collections import defaultdict
    from pipeline.camadas import RegistroBronze
    from senado.despesas import (FONTE, URL_MODELO, _linhas_csv, _valor as valor_br,
                                 baixar_ceaps_urllib, processar_ceaps_para_prata)
    url = URL_MODELO.format(ano=ano)
    linhas = _linhas_csv(baixar_ceaps_urllib(url, timeout=300))
    soma = sum(valor_br(r.get("VALOR_REEMBOLSADO")) or 0.0 for r in linhas)
    b = raw.rpc("reconciliacao_despesa", {"p_source": "senado.ceaps", "p_ano": ano}).execute().data[0]
    out = [_linha("CEAPS antes do reparo (linhas)" if reparar else "CEAPS (linhas)", len(linhas), b["registros"]),
           _linha_valor("CEAPS antes do reparo (R$ reembolsado)" if reparar else "CEAPS (R$ reembolsado)", soma, float(b["soma_liquido"]))]

    prata = processar_ceaps_para_prata([RegistroBronze.de(FONTE, url, r) for r in linhas])
    rec_v = sum(valor_br(reg.payload.get("VALOR_REEMBOLSADO")) or 0.0 for reg, _ in prata.quarentena)
    out.append(f"- recusadas no portão: {len(prata.quarentena):,} · R$ {rec_v:,.2f}")

    from senado.resolucao_ceaps import carregar_resolvedor
    resolver = carregar_resolvedor(banco_sb)
    sem: dict[str, list] = defaultdict(lambda: [0, 0.0])
    vistos: dict[tuple, dict] = {}
    dup_ident = dup_dist = 0
    dup_perda = 0.0
    resolvidos = []
    for d in prata.aprovados:
        pid = resolver(d["senador_nome"], d.get("ano"), d.get("mes"))
        if pid is None:
            sem[d["senador_nome"]][0] += 1
            sem[d["senador_nome"]][1] += d["valor_liquido"] or 0.0
            continue
        k = (pid, d["cod_documento"], d["parcela"])
        if k in vistos:
            a = vistos[k]
            if all(a.get(c) == d.get(c) for c in ("mes", "valor_liquido", "fornecedor_cnpj_cpf", "data_documento")):
                dup_ident += 1
            else:
                dup_dist += 1
                dup_perda += a["valor_liquido"] or 0.0
        vistos[k] = d
        resolvidos.append(d)
    out.append(f"- senadores sem perfil (nome + mandato na data, todos os senadores do banco): {len(sem)} nomes · "
               f"{sum(v[0] for v in sem.values()):,} linhas · R$ {sum(v[1] for v in sem.values()):,.2f}")
    for nome, (n, v) in sorted(sem.items(), key=lambda x: -x[1][1])[:10]:
        out.append(f"  - {nome}: {n:,} linhas · R$ {v:,.2f}")
    out.append(f"- chave repetida (perfil, documento): {dup_ident:,} idênticas · {dup_dist:,} DISTINTAS "
               f"(R$ {dup_perda:,.2f} que o upsert perde)")
    if reparar and resolvidos:
        from persistencia.repositorio import salvar_despesas_senado
        n = salvar_despesas_senado(banco_sb, resolvidos, lambda _n: None, resolver_por_data=resolver)
        out.append(f"- **reparo CEAPS:** {n:,} linhas regravadas (nome + data do fato)")
        # Relê o banco: o comparativo acima é o estado ANTES do reparo (2026-12-05
        # ele mostrava −1..−7% depois de um reparo que já tinha fechado a conta).
        b2 = raw.rpc("reconciliacao_despesa", {"p_source": "senado.ceaps", "p_ano": ano}).execute().data[0]
        out.append(_linha("CEAPS após o reparo (linhas)", len(linhas), b2["registros"]))
        out.append(_linha_valor("CEAPS após o reparo (R$ reembolsado)", soma, float(b2["soma_liquido"])))
    return out


# -----------------------------------------------------------------------------


# -----------------------------------------------------------------------------
# Discursos — não há arquivo anual; a referência é a API, por parlamentar, de
# TODOS os que exerceram mandato nas legislaturas que cobrem o ano (a coleta
# diária só percorre os parlamentares em exercício — quem saiu não é relido).

def legislaturas_do_ano(ano: int) -> list[int]:
    """Legislaturas com dias no ano. A 55ª começou em 01/02/2015 e cada uma dura
    4 anos: janeiro do ano de posse ainda é da legislatura anterior."""
    atual = 55 + (ano - 2015) // 4
    return [atual - 1, atual] if (ano - 2015) % 4 == 0 else [atual]


def comparar_discursos(fonte: dict[str, dict], banco: dict[str, dict]) -> dict[str, list[str]]:
    """faltam: na fonte, não no banco. sobram: no banco, não na fonte.
    url_texto: a fonte publica o link do inteiro teor e o banco tem outro/nenhum
    (a fonte publica o link dias depois do discurso — retrato velho)."""
    faltam = sorted(k for k in fonte if k not in banco)
    sobram = sorted(k for k in banco if k not in fonte)
    url = sorted(k for k in fonte if k in banco and fonte[k].get("url_texto")
                 and fonte[k].get("url_texto") != banco[k].get("url_texto"))
    return {"faltam": faltam, "sobram": sobram, "url_texto": url}


def _json_com_retry(url: str, tentativas: int = 5):
    import json
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={**UA, "Accept": "application/json"})
            return json.load(urllib.request.urlopen(req, timeout=120))
        except Exception:  # noqa: BLE001 — 504/timeout da fonte são comuns
            if i == tentativas - 1:
                raise
            time.sleep(10 * (i + 1))


def sem_os_perfis(banco: dict[str, dict], perfis: set[str]) -> dict[str, dict]:
    """Discursos do banco que dá para conferir: tira os de parlamentares cuja
    consulta à API falhou (sem referência, ausência ≠ sobra)."""
    return {k: v for k, v in banco.items() if v.get("profile_id") not in perfis}


def _deputados_das_legislaturas(legs: list[int]) -> list[str]:
    import json
    ids: set[str] = set()
    for leg in legs:
        pagina = 1
        while True:
            dados = _json_com_retry(
                f"https://dadosabertos.camara.leg.br/api/v2/deputados?idLegislatura={leg}"
                f"&itens=100&pagina={pagina}")["dados"]
            ids |= {str(d["id"]) for d in dados}
            if len(dados) < 100:
                break
            pagina += 1
    return sorted(ids)


def _senadores_das_legislaturas(legs: list[int]) -> list[str]:
    import json
    corpo = _json_com_retry(
        f"https://legis.senado.leg.br/dadosabertos/senador/lista/legislatura/{min(legs)}/{max(legs)}")
    parl = corpo["ListaParlamentarLegislatura"]["Parlamentares"]["Parlamentar"]
    parl = parl if isinstance(parl, list) else [parl]
    return sorted({str(p["IdentificacaoParlamentar"]["CodigoParlamentar"]) for p in parl})


def _discursos_banco(raw, casa: str, ano: int) -> dict[str, dict]:
    out: dict[str, dict] = {}
    ultimo = None
    while True:
        q = (raw.table("discurso").select("id,id_fonte,url_texto,profile_id").eq("casa", casa)
             .gte("data", f"{ano}-01-01").lte("data", f"{ano}-12-31").order("id").limit(1000))
        if ultimo is not None:
            q = q.gt("id", ultimo)
        linhas = q.execute().data or []
        for l in linhas:
            out[l["id_fonte"]] = l
        if len(linhas) < 1000:
            break
        ultimo = linhas[-1]["id"]
    return out


def _identificadores(raw, sistema: str, perfis: set[str]) -> set[str]:
    ids = sorted(perfis)
    out: set[str] = set()
    for i in range(0, len(ids), 200):
        res = (raw.table("id_externo").select("identificador").eq("sistema", sistema)
               .in_("profile_id", ids[i:i + 200]).execute())
        out |= {r["identificador"] for r in res.data or []}
    return out


def discursos(raw, banco_sb, ano: int, casa: str, reparar: bool) -> list[str]:
    from concurrent.futures import ThreadPoolExecutor
    from persistencia.repositorio import lookup_id_externo, salvar_discursos
    from pipeline.http import ClienteHttpUrllib
    if casa == "camara":
        from camara.discursos import (
            BASE, coletar_bronze_discursos as coletar,
            processar_discursos_para_prata as processar)
        alvos = _deputados_das_legislaturas(legislaturas_do_ano(ano))
    else:
        from senado.discursos import (
            BASE, coletar_bronze_discursos_senado as coletar,
            processar_discursos_senado_para_prata as processar)
        alvos = _senadores_das_legislaturas(legislaturas_do_ano(ano))
    sistema = "camara" if casa == "camara" else "senado"
    banco = _discursos_banco(raw, casa, ano)
    # A lista por legislatura da fonte omite gente (José Medeiros, senador 5112,
    # tem 100 discursos em 2018 e não está na lista do Senado de 2015–2027): quem
    # já tem discurso no banco no ano também é consultado.
    extras = _identificadores(raw, sistema, {l["profile_id"] for l in banco.values()})
    alvos = sorted(set(alvos) | extras)

    def _um(pid: str):
        b = coletar(ClienteHttpUrllib(timeout=60), pid,
                    data_inicio=f"{ano}-01-01", data_fim=f"{ano}-12-31")
        return pid, processar(b, pid)

    erros: list[str] = []
    sem_resposta: set[str] = set()
    prata_de: dict[str, list[dict]] = {}
    quarentena = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        futuros = {ex.submit(_um, pid): pid for pid in alvos}
        for f, alvo in futuros.items():
            try:
                pid, r = f.result()
            except Exception as e:  # noqa: BLE001 — parlamentar que falha é listado
                erros.append(f"{type(e).__name__}: {str(e)[:80]}")
                sem_resposta.add(alvo)
                continue
            if r.aprovados:
                prata_de[pid] = r.aprovados
            quarentena += len(r.quarentena)

    fonte = {d["id_fonte"]: d for ds in prata_de.values() for d in ds}
    dono = {d["id_fonte"]: pid for pid, ds in prata_de.items() for d in ds}
    lookup = lookup_id_externo(banco_sb)
    # Quem a API não respondeu (503) não tem referência: seus discursos no banco
    # NÃO são sobra (2024: 64 falsas sobras de 6 deputados sem resposta).
    perfis_sem_resposta = {lookup(sistema, pid) for pid in sem_resposta} - {None}
    banco_conferivel = sem_os_perfis(banco, perfis_sem_resposta)
    cmp = comparar_discursos(fonte, banco_conferivel)
    sem_perfil = {pid for pid in prata_de if lookup(sistema, pid) is None}
    faltam_sem_perfil = [k for k in cmp["faltam"] if dono[k] in sem_perfil]
    faltam_com_perfil = [k for k in cmp["faltam"] if dono[k] not in sem_perfil]

    rot = "Câmara" if casa == "camara" else "Senado"
    out = [_linha(f"{rot} discursos ({len(alvos)} parlamentares: legislaturas "
                  f"{'/'.join(map(str, legislaturas_do_ano(ano)))} + quem tem discurso no banco)", len(fonte), len(banco_conferivel))]
    if erros:
        out.append(f"- ❌ {len(erros)} parlamentares sem resposta da API (fora da conta; "
                   f"{len(banco) - len(banco_conferivel)} discursos deles no banco não "
                   f"conferidos); ex.: {erros[0]}")
    if quarentena:
        out.append(f"- {quarentena} itens da fonte recusados pelo portão (sem data/id)")
    if faltam_com_perfil:
        out.append(f"- faltam {len(faltam_com_perfil)} de parlamentares COM perfil; "
                   f"ex.: {', '.join(faltam_com_perfil[:6])}")
    if faltam_sem_perfil:
        n_disc = Counter(dono[k] for k in faltam_sem_perfil)
        out.append(f"- faltam {len(faltam_sem_perfil)} de {len(n_disc)} parlamentares SEM "
                   f"perfil no banco; ex.: {', '.join(f'{p} ({n})' for p, n in n_disc.most_common(6))}")
    if cmp["sobram"]:
        out.append(f"- ⚠️ sobram {len(cmp['sobram'])} no banco (fora da API); "
                   f"ex.: {', '.join(cmp['sobram'][:6])}")
    if cmp["url_texto"]:
        out.append(f"- {len(cmp['url_texto'])} com link do inteiro teor desatualizado no banco")
    if reparar and (faltam_com_perfil or cmp["url_texto"]):
        precisa = {dono[k] for k in faltam_com_perfil + cmp["url_texto"]}
        n = sum(salvar_discursos(banco_sb, prata_de[pid], lookup,
                                 source=f"{casa}.discursos", source_url=BASE)
                for pid in sorted(precisa))
        out.append(f"- **reparo:** {n} discursos regravados ({len(precisa)} parlamentares)")
    return out



# -----------------------------------------------------------------------------
# Autorias — quem apresentou cada proposição. Câmara: `proposicoesAutores-{ano}.csv`
# (mesmo recorte do `proposicoes-{ano}.csv`). Senado: não há arquivo; `/materia` →
# `/processo/{id}` por matéria, como a carga (run_autorias.py).

def comparar_autorias(fonte: dict[tuple, dict], banco: dict[tuple, dict]) -> dict[str, list]:
    """Chave (proposição, ordem). faltam/sobram nos dois sentidos; `nome`: autor
    diferente na mesma ordem; `perfil`: o perfil ligado não é o que o id do autor
    na fonte resolve hoje (inclui parlamentar com perfil que ficou sem ligação)."""
    faltam = sorted(k for k in fonte if k not in banco)
    sobram = sorted(k for k in banco if k not in fonte)
    comuns = [k for k in fonte if k in banco]
    nome = sorted(k for k in comuns if fonte[k]["autor_nome"] != banco[k]["autor_nome"])
    perfil = sorted(k for k in comuns if fonte[k]["perfil_id"] != banco[k]["perfil_id"])
    return {"faltam": faltam, "sobram": sobram, "nome": nome, "perfil": perfil}


def _autorias_banco(raw, uuids: list[str]) -> dict[tuple, dict]:
    out: dict[tuple, dict] = {}
    for i in range(0, len(uuids), 150):
        lote = uuids[i:i + 150]
        # PostgREST corta em 1.000 linhas: proposição com muitos coautores some
        # e viraria falsa "falta" — pagina dentro do lote.
        for r in _paginar(lambda l=lote: raw.table("proposicao_autoria")
                          .select("id,proposicao_id,ordem,autor_nome,perfil_id")
                          .in_("proposicao_id", l)):
            out[(r["proposicao_id"], r["ordem"])] = r
    return out


def _uuid_de_props(raw, casa: str, ids_fonte: list[str]) -> dict[str, str]:
    out: dict[str, str] = {}
    for i in range(0, len(ids_fonte), 200):
        res = (raw.table("proposicao").select("id,id_na_fonte").eq("casa_origem", casa)
               .in_("id_na_fonte", ids_fonte[i:i + 200]).execute())
        out.update({r["id_na_fonte"]: r["id"] for r in res.data or []})
    return out


def _relatar_autorias(rot: str, fonte: dict, banco: dict, cmp: dict) -> list[str]:
    out = [_linha(f"{rot} autorias (proposições no banco)", len(fonte), len(banco))]
    for k, txt in (("faltam", "faltam no banco"), ("sobram", "⚠️ sobram no banco (fora da fonte)"),
                   ("nome", "com outro autor na mesma ordem"),
                   ("perfil", "ligadas ao perfil errado ou sem perfil")):
        if cmp[k]:
            ex = ", ".join(f"{p[:8]}#{o}" for p, o in cmp[k][:5])
            out.append(f"- {len(cmp[k]):,} {txt}; ex.: {ex}")
    return out


def autorias_camara(raw, ano: int, tmp: str, reparar: bool) -> list[str]:
    from camara.autorias import URL_ARQUIVO, autorias_do_csv
    from run_autorias import _linha as linha_autoria, _mapa_perfis, _upsert
    url = URL_ARQUIVO.format(ano=ano)
    with open(_baixar(url, os.path.join(tmp, f"autores-{ano}.csv")), encoding="utf-8") as f:
        autorias, descartadas = autorias_do_csv(f.read())
    uuid_de = _uuid_de_props(raw, "camara", sorted({a["id_proposicao_fonte"] for a in autorias}))
    perfis = _mapa_perfis(raw, "camara")
    linhas = [linha_autoria(uuid_de[a["id_proposicao_fonte"]], a, perfis, "camara.autorias", url)
              for a in autorias if a["id_proposicao_fonte"] in uuid_de]
    fonte = {(l["proposicao_id"], l["ordem"]): l for l in linhas}
    banco = _autorias_banco(raw, sorted(uuid_de.values()))
    cmp = comparar_autorias(fonte, banco)
    out = _relatar_autorias("Câmara", fonte, banco, cmp)
    # Proposição do ano no banco que o arquivo de autores não traz.
    no_ano = {r["id"] for r in _paginar(lambda: raw.table("proposicao").select("id").eq("casa_origem", "camara").eq("ano", ano))}
    sem = no_ano - set(uuid_de.values())
    if sem:
        out.append(f"- {len(sem)} proposições de {ano} no banco fora do arquivo de autores")
    if descartadas:
        out.append(f"- {descartadas} linhas do arquivo recusadas (sem proposição/ordem/nome)")
    if reparar and (cmp["faltam"] or cmp["nome"] or cmp["perfil"]):
        alvo = {k for k in cmp["faltam"] + cmp["nome"] + cmp["perfil"]}
        n = _upsert(raw, [fonte[k] for k in sorted(alvo)])
        out.append(f"- **reparo:** {n} autorias regravadas do arquivo")
    return out


def autorias_senado(raw, ano: int, reparar: bool) -> list[str]:
    from concurrent.futures import ThreadPoolExecutor
    from pipeline.coletor import PoliticaRetry, obter_com_retry
    from pipeline.http import ClienteHttpUrllib
    from run_autorias import _linha as linha_autoria, _mapa_perfis, _upsert
    from senado.autorias import BASE, autorias_do_processo
    mats = list(_paginar(lambda: raw.table("proposicao").select("id,id_na_fonte")
                         .eq("casa_origem", "senado").eq("ano", ano)))
    perfis = _mapa_perfis(raw, "senado")

    def _uma(m):
        http, pol = ClienteHttpUrllib(timeout=60), PoliticaRetry()
        det = obter_com_retry(http, f"{BASE}/materia/{m['id_na_fonte']}", politica=pol)
        idp = (((det or {}).get("DetalheMateria") or {}).get("Materia") or {}) \
            .get("IdentificacaoMateria", {}).get("IdentificacaoProcesso")
        if not idp:
            return m, None, []
        url = f"{BASE}/processo/{idp}"
        return m, url, autorias_do_processo(obter_com_retry(http, url, politica=pol))

    fonte: dict[tuple, dict] = {}
    conferidas: list[str] = []
    sem_processo = 0
    erros: list[str] = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        for f in [ex.submit(_uma, m) for m in mats]:
            try:
                m, url, autorias = f.result()
            except Exception as e:  # noqa: BLE001 — matéria sem resposta fica fora da conta
                erros.append(f"{type(e).__name__}: {str(e)[:80]}")
                continue
            if url is None:
                sem_processo += 1
                continue
            conferidas.append(m["id"])
            for a in autorias:
                l = linha_autoria(m["id"], a, perfis, "senado.autorias", url)
                fonte[(m["id"], a["ordem"])] = l
    banco = _autorias_banco(raw, conferidas)
    cmp = comparar_autorias(fonte, banco)
    out = _relatar_autorias(f"Senado ({len(mats)} matérias)", fonte, banco, cmp)
    if sem_processo:
        out.append(f"- {sem_processo} matérias sem processo na fonte (não conferidas)")
    if erros:
        out.append(f"- ❌ {len(erros)} matérias sem resposta da API (fora da conta); ex.: {erros[0]}")
    if reparar and (cmp["faltam"] or cmp["nome"] or cmp["perfil"]):
        alvo = {k for k in cmp["faltam"] + cmp["nome"] + cmp["perfil"]}
        n = _upsert(raw, [fonte[k] for k in sorted(alvo)])
        out.append(f"- **reparo:** {n} autorias regravadas da API")
    return out


def _seq_por_prop(raw, uuids: list[str]) -> dict[str, tuple[int, int]]:
    """{uuid: (nº de tramitações, maior sequência)} no banco. Lotes de 100
    proposições, paginados por id (o PostgREST corta em 1000 linhas)."""
    out: dict[str, list[int]] = {}
    for i in range(0, len(uuids), 100):
        lote = uuids[i:i + 100]
        for t in _paginar(lambda l=lote: raw.table("tramitacao")
                          .select("id,proposicao_id,sequencia").in_("proposicao_id", l)):
            out.setdefault(t["proposicao_id"], []).append(t["sequencia"] or 0)
    return {k: (len(v), max(v)) for k, v in out.items()}


def tramitacoes_defasadas(banco_max: dict[str, int], fonte_ult: dict[str, int]) -> list[str]:
    """Ids (na fonte) cuja última sequência no banco é MENOR que a da fonte — ou
    sem tramitação nenhuma no banco. Fonte sem sequência não acusa nada."""
    return sorted(i for i, ult in fonte_ult.items()
                  if ult and banco_max.get(i, 0) < ult)


def tramitacoes_camara(raw, banco_sb, ano: int, tmp: str, reparar: bool) -> list[str]:
    """Última tramitação de cada proposição do ano: `ultimoStatus_sequencia` do
    arquivo anual × maior sequência no banco. A carga de tramitação era "uma vez
    só" (pulava quem já tinha); com reparar, rebusca as defasadas na API."""
    from concurrent.futures import ThreadPoolExecutor
    from camara.tramitacoes import rodada_tramitacoes
    from contrato.canario import EstadoContrato
    from persistencia.repositorio import salvar_tramitacoes
    from pipeline.coletor import PoliticaRetry
    from pipeline.http import ClienteHttpUrllib

    arq = _baixar(URL_PROP.format(ano=ano), f"{tmp}/prop_tram.csv")
    fonte_ult: dict[str, int] = {}
    with open(arq, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f, delimiter=";"):
            if r.get("siglaTipo") in TIPOS_FONTE and r.get("ano") == str(ano):
                try:
                    fonte_ult[r["id"]] = int(r.get("ultimoStatus_sequencia") or 0)
                except ValueError:
                    fonte_ult[r["id"]] = 0
    props = list(_paginar(lambda: raw.table("proposicao").select("id,id_na_fonte")
                          .eq("casa_origem", "camara").eq("ano", ano)))
    uuid = {p["id_na_fonte"]: p["id"] for p in props}
    seq = _seq_por_prop(raw, list(uuid.values()))
    banco_max = {i: seq.get(u, (0, 0))[1] for i, u in uuid.items()}
    defas = [i for i in tramitacoes_defasadas(banco_max, fonte_ult) if i in uuid]
    sem = sum(1 for i in defas if banco_max.get(i, 0) == 0)
    marca = "✅" if not defas else "⚠️"
    out = [f"- {marca} tramitação (Câmara {ano}): {len(defas):,} de {len(uuid):,} defasadas "
           f"({sem} sem nenhuma)"]
    if not (reparar and defas):
        return out

    def _uma(id_fonte):
        rt = rodada_tramitacoes(ClienteHttpUrllib(timeout=90), id_fonte, canario_validado=True,
                                linha_base=None, politica=PoliticaRetry())
        if rt.estado in (EstadoContrato.FALHA, EstadoContrato.QUEBRA) or rt.prata is None:
            raise RuntimeError(f"contrato {rt.estado}")
        return salvar_tramitacoes(banco_sb, rt.prata.aprovados)
    feitas, linhas, erros = 0, 0, []
    with ThreadPoolExecutor(max_workers=4) as ex:
        for i, f in [(i, ex.submit(_uma, i)) for i in defas]:
            try:
                linhas += f.result()
                feitas += 1
            except Exception as e:  # noqa: BLE001 — uma proposição não derruba o ano
                erros.append(f"{i}: {type(e).__name__}")
    txt = f"- **reparo tramitação:** {feitas} proposições regravadas ({linhas:,} linhas)"
    if erros:
        txt += f" · ⚠️ {len(erros)} falharam (ex.: {erros[0]})"
    out.append(txt)
    return out


def informes_distintos(aprovados: list[dict]) -> int:
    """Nº de informes DISTINTOS da fonte. O `/processo` do Senado repete o mesmo
    informe (mesmo id, data e texto) — já visto 109 vezes numa matéria (136164).
    A sequência é o posto do id, então as cópias caem na mesma chave e o banco
    guarda uma só: comparar o total bruto acusa defasagem que não existe."""
    return len({a.get("sequencia") for a in aprovados})


def tramitacoes_senado(raw, banco_sb, ano: int, reparar: bool) -> list[str]:
    """Senado não tem arquivo anual: para cada matéria apresentada no ano, o
    `/processo` da fonte × banco (nº de informes). A sequência do Senado é o
    posto do informe por id; quando a fonte insere informe antigo, os postos
    mudam — por isso a regravação é da matéria inteira. Sobras só são listadas."""
    from concurrent.futures import ThreadPoolExecutor
    from contrato.canario import EstadoContrato
    from persistencia.repositorio import salvar_tramitacoes
    from pipeline.coletor import PoliticaRetry
    from pipeline.http import ClienteHttpUrllib
    from run_tramitacoes_senado import _id_processo
    from senado.tramitacoes import BASE, rodada_tramitacoes_senado

    mats = list(_paginar(lambda: raw.table("proposicao").select("id,id_na_fonte")
                         .eq("casa_origem", "senado")
                         .gte("data_apresentacao", f"{ano}-01-01")
                         .lte("data_apresentacao", f"{ano}-12-31")))
    seq = _seq_por_prop(raw, [m["id"] for m in mats])

    def _uma(m):
        http, pol = ClienteHttpUrllib(timeout=90), PoliticaRetry()
        idp = _id_processo(http, m["id_na_fonte"], pol)
        if not idp:
            return m, None
        rt = rodada_tramitacoes_senado(http, idp, m["id_na_fonte"], canario_validado=True,
                                       linha_base=None, politica=pol)
        if rt.estado in (EstadoContrato.FALHA, EstadoContrato.QUEBRA) or rt.prata is None:
            raise RuntimeError(f"contrato {rt.estado}")
        return m, rt.prata.aprovados

    faltam: list[tuple[dict, list]] = []
    sobram: list[str] = []
    sem_proc = 0
    erros: list[str] = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        for f in [ex.submit(_uma, m) for m in mats]:
            try:
                m, aprovados = f.result()
            except Exception as e:  # noqa: BLE001 — sem resposta fica fora da conta
                erros.append(f"{type(e).__name__}: {str(e)[:60]}")
                continue
            if aprovados is None:
                sem_proc += 1
                continue
            n_banco = seq.get(m["id"], (0, 0))[0]
            n_fonte = informes_distintos(aprovados)
            if n_fonte > n_banco:
                faltam.append((m, aprovados))
            elif n_fonte < n_banco:
                sobram.append(m["id_na_fonte"])
    marca = "✅" if not faltam else "⚠️"
    out = [f"- {marca} tramitação (Senado {ano}): {len(faltam):,} de {len(mats):,} matérias "
           f"com informes a menos no banco"
           + (f" · {sem_proc} sem processo" if sem_proc else "")]
    if sobram:
        out.append(f"- {len(sobram)} com informes a MAIS no banco (só listadas); ex.: "
                   f"{', '.join(sobram[:10])}")
    if erros:
        out.append(f"- ❌ {len(erros)} matérias sem resposta da API (fora da conta); ex.: {erros[0]}")
    if reparar and faltam:
        linhas = sum(salvar_tramitacoes(banco_sb, ap, source="senado.tramitacoes", source_url=BASE)
                     for _, ap in faltam)
        out.append(f"- **reparo tramitação:** {len(faltam)} matérias regravadas ({linhas:,} linhas)")
    return out


def _paginar(fabrica, tam: int = 1000):
    """Paginação por chave (id): `fabrica()` devolve a consulta nova a cada página."""
    ultimo = None
    while True:
        q = fabrica()
        if ultimo is not None:
            q = q.gt("id", ultimo)
        linhas = q.order("id").limit(tam).execute().data or []
        yield from linhas
        if len(linhas) < tam:
            return
        ultimo = linhas[-1]["id"]



# -----------------------------------------------------------------------------
# Emendas — download em massa do Portal da Transparência (um zip, todos os anos).
# A recarga semanal faz upsert: NUNCA tira o que a fonte deixou de publicar, e o
# agendamento pode não rodar (2026-12-09: nenhum disparo agendado na quarta).

ESTAGIOS = ("valor_empenhado", "valor_liquidado", "valor_pago",
            "valor_resto_inscrito", "valor_resto_cancelado", "valor_resto_pago")


def comparar_emendas(fonte: dict[tuple, dict], banco: dict[tuple, dict],
                     eps: float = 0.01) -> dict[str, list]:
    """Chave (codigo_emenda, chave_fonte). `valores`: algum estágio difere mais que
    um centavo (valor nulo conta como 0 — a fonte publica vazio como zero);
    `autor`: o perfil ligado não é o que o código do autor resolve hoje."""
    faltam = sorted(k for k in fonte if k not in banco)
    sobram = sorted(k for k in banco if k not in fonte)
    comuns = [k for k in fonte if k in banco]
    valores = sorted(k for k in comuns if any(
        abs(float(fonte[k].get(c) or 0) - float(banco[k].get(c) or 0)) > eps for c in ESTAGIOS))
    autor = sorted(k for k in comuns if fonte[k].get("autor_profile_id") is not None
                   and fonte[k]["autor_profile_id"] != banco[k].get("autor_profile_id"))
    return {"faltam": faltam, "sobram": sobram, "valores": valores, "autor": autor}


def _emendas_da_fonte(tmp: str) -> dict[int, list[dict]]:
    from transparencia.emendas_csv import URL_DOWNLOAD, itens_por_ano, ler_zip
    destino = os.path.join(tmp, "emendas.zip")
    if not os.path.exists(destino):
        _baixar(URL_DOWNLOAD, destino)
    with open(destino, "rb") as f:
        return itens_por_ano(ler_zip(f.read()))


def emendas(raw, banco_sb, ano: int, tmp: str, reparar: bool) -> list[str]:
    from persistencia.repositorio import lookup_id_externo, salvar_emendas
    from transparencia.emendas import transformar_emenda
    lookup = lookup_id_externo(banco_sb)
    cache: dict[str, str | None] = {}

    def _perfil(cod):
        if cod and cod not in cache:
            cache[cod] = lookup("autor_orcamentario", cod)
        return cache.get(cod) if cod else None

    fonte: dict[tuple, dict] = {}
    for item in _emendas_da_fonte(tmp).get(ano, []):
        e = transformar_emenda(item)
        if not e.get("codigo_emenda"):
            continue
        e["autor_profile_id"] = _perfil(e.get("autor_codigo"))
        fonte[(e["codigo_emenda"], e["chave_fonte"])] = e
    banco = {(r["codigo_emenda"], r["chave_fonte"] or ""): r for r in _paginar(
        lambda: raw.table("emenda").select("id,codigo_emenda,chave_fonte,autor_profile_id,"
                                           + ",".join(ESTAGIOS)).eq("ano", ano))}
    cmp = comparar_emendas(fonte, banco)
    out = [_linha("Emendas (código + chave da linha)", len(fonte), len(banco))]
    for c in ("valor_empenhado", "valor_pago"):
        out.append(_linha_valor(f"Emendas {c.replace('valor_', '')}",
                                sum(float(e.get(c) or 0) for e in fonte.values()),
                                sum(float(e.get(c) or 0) for e in banco.values())))
    for k, txt in (("faltam", "faltam no banco"), ("sobram", "⚠️ sobram no banco (fora da fonte)"),
                   ("valores", "com valor de estágio diferente da fonte"),
                   ("autor", "ligadas a perfil diferente do que o código do autor resolve")):
        if cmp[k]:
            out.append(f"- {len(cmp[k]):,} {txt}; ex.: {', '.join(c for c, _ in cmp[k][:5])}")
    sem_autor = [e for e in fonte.values() if e.get("autor_codigo") and e["autor_profile_id"] is None]
    if sem_autor:
        out.append(f"- {len(sem_autor):,} emendas com código de autor SEM perfil resolvido "
                   f"(R$ {sum(float(e.get('valor_empenhado') or 0) for e in sem_autor):,.2f} empenhados)")
    if reparar and (cmp["faltam"] or cmp["valores"] or cmp["autor"]):
        alvo = [fonte[k] for k in sorted(set(cmp["faltam"] + cmp["valores"] + cmp["autor"]))]
        n = salvar_emendas(banco_sb, alvo, lookup)   # mesma proveniência da recarga semanal
        out.append(f"- **reparo:** {n} emendas regravadas do arquivo")
    return out



# -----------------------------------------------------------------------------
# Órgãos (comissões) e lideranças. A carga faz upsert pela chave (casa, órgão,
# perfil, cargo, data_inicio) e NUNCA tira: se a fonte corrige a data de início
# ou o cargo, a linha antiga fica — e, sem data_fim, aparece como VIGENTE.
# Câmara: `orgaosDeputados-L{leg}.csv` (por legislatura — conferida no job do
# primeiro ano dela no recorte: 2018→55, 2019→56, 2023→57). Senado e lideranças
# não têm recorte por ano: só no job do ano corrente.

def legislatura_conferida_no_ano(ano: int, primeiro_ano: int = 2018) -> int | None:
    """Cada legislatura é conferida UMA vez: no ano em que começa (2019→56,
    2023→57) ou, para a que já corria no início do recorte, no primeiro ano (2018→55)."""
    if (ano - 2015) % 4 == 0 or ano == primeiro_ano:
        return 55 + (ano - 2015) // 4
    return None


def chave_membro(m: dict) -> tuple:
    return (m["orgao_id_fonte"], m["perfil_id"], m["cargo"], m["data_inicio"])


def comparar_membros(fonte: dict[tuple, dict], banco: dict[tuple, dict], hoje: str) -> dict[str, list]:
    """faltam/sobram nos dois sentidos; `fim`: data_fim diferente (a fonte encerrou
    e o banco não, ou o contrário); `sobram_vigentes`: sobra que o app mostra como
    participação ATUAL (data_fim nula ou futura) — o defeito visível."""
    faltam = sorted(k for k in fonte if k not in banco)
    sobram = sorted(k for k in banco if k not in fonte)
    fim = sorted(k for k in fonte if k in banco
                 and (fonte[k].get("data_fim") or None) != (str(banco[k].get("data_fim") or "")[:10] or None))
    vig = [k for k in sobram if not banco[k].get("data_fim") or str(banco[k]["data_fim"])[:10] >= hoje]
    return {"faltam": faltam, "sobram": sobram, "fim": fim, "sobram_vigentes": vig}


def _membros_banco(raw, casa: str, **filtro) -> dict[tuple, dict]:
    def q():
        x = raw.table("orgao_membro").select(
            "id,orgao_id_fonte,perfil_id,cargo,data_inicio,data_fim,source_url").eq("casa", casa)
        for k, v in filtro.items():
            x = x.eq(k, v)
        return x
    return {(r["orgao_id_fonte"], r["perfil_id"], r["cargo"], str(r["data_inicio"])[:10]): r
            for r in _paginar(q)}


def _relatar_membros(rot: str, fonte: dict, banco: dict, cmp: dict) -> list[str]:
    out = [_linha(f"{rot} participações em órgãos", len(fonte), len(banco))]
    for k, txt in (("faltam", "faltam no banco"), ("fim", "com data de fim diferente da fonte"),
                   ("sobram", "⚠️ sobram no banco (fora da fonte)"),
                   ("sobram_vigentes", "🔴 dessas sobras, aparecem como VIGENTES no app")):
        if cmp[k]:
            ex = ", ".join(f"{o}/{c}/{d}" for o, _, c, d in cmp[k][:4])
            out.append(f"- {len(cmp[k]):,} {txt}; ex.: {ex}")
    return out


def banco_do_arquivo(banco_todo: dict, fonte: dict, url: str) -> dict:
    """Linhas do banco que respondem por um arquivo de legislatura.

    A mesma participação (órgão, deputado, cargo, início) aparece em mais de um
    arquivo orgaosDeputados-L{n} (ex.: posse de 2019-01-09 em L55 e L56). O
    upsert grava o source_url do último arquivo lido, então filtrar o banco por
    source_url faz a linha "sumir" de uma legislatura e "faltar" de novo a cada
    reparo. Conta-se pela chave: vale a linha que tem chave do arquivo, e as que
    carimbam este arquivo mas não estão nele (sobras de verdade)."""
    return {k: r for k, r in banco_todo.items() if k in fonte or r.get("source_url") == url}


def orgaos_camara(raw, ano: int, tmp: str, reparar: bool) -> list[str]:
    from camara.orgaos_membros import URL_ARQUIVO, membros_do_csv
    from run_autorias import _mapa_perfis
    from run_orgaos import CONFLITO, _sem_repetir, _upsert
    leg = legislatura_conferida_no_ano(ano)
    if leg is None:
        return []
    url = URL_ARQUIVO.format(leg=leg)
    with open(_baixar(url, os.path.join(tmp, f"orgaos-L{leg}.csv")), encoding="utf-8") as f:
        membros, descartadas = membros_do_csv(f.read())
    perfis = _mapa_perfis(raw, "camara")
    linhas = _sem_repetir([{
        "casa": "camara", "orgao_id_fonte": m["orgao_id_fonte"], "orgao_sigla": m["orgao_sigla"],
        "orgao_nome": m["orgao_nome"], "perfil_id": perfis[m["id_parlamentar_fonte"]],
        "cargo": m["cargo"], "data_inicio": m["data_inicio"], "data_fim": m["data_fim"],
        "source": "camara.orgaos", "source_url": url}
        for m in membros if m["id_parlamentar_fonte"] in perfis])
    sem_perfil = sum(1 for m in membros if m["id_parlamentar_fonte"] not in perfis)
    fonte = {chave_membro(l): l for l in linhas}
    banco = banco_do_arquivo(_membros_banco(raw, "camara"), fonte, url)
    cmp = comparar_membros(fonte, banco, _hoje())
    out = _relatar_membros(f"Câmara L{leg}", fonte, banco, cmp)
    if sem_perfil:
        out.append(f"- {sem_perfil} linhas do arquivo de deputados sem perfil no banco")
    if descartadas:
        out.append(f"- {descartadas} linhas do arquivo recusadas (sem órgão/deputado/cargo/início)")
    if reparar and (cmp["faltam"] or cmp["fim"]):
        n = _upsert(raw, "orgao_membro", [fonte[k] for k in cmp["faltam"] + cmp["fim"]], CONFLITO)
        out.append(f"- **reparo:** {n} participações regravadas do arquivo")
    return out


def orgaos_senado(raw, ano: int, reparar: bool) -> list[str]:
    from concurrent.futures import ThreadPoolExecutor
    from pipeline.coletor import PoliticaRetry, obter_com_retry
    from pipeline.http import ClienteHttpUrllib
    from run_autorias import _mapa_perfis
    from run_orgaos import CONFLITO, _sem_repetir, _upsert
    from senado.comissoes_membros import BASE, membros_do_senador
    if ano != int(_hoje()[:4]):
        return []
    perfis = _mapa_perfis(raw, "senado")

    def _um(item):
        cod, pid = item
        url = f"{BASE}/senador/{cod}/comissoes"
        corpo = obter_com_retry(ClienteHttpUrllib(timeout=60), url, politica=PoliticaRetry())
        return pid, [{"casa": "senado", "orgao_id_fonte": m["orgao_id_fonte"],
                      "orgao_sigla": m["orgao_sigla"], "orgao_nome": m["orgao_nome"],
                      "perfil_id": pid, "cargo": m["cargo"], "data_inicio": m["data_inicio"],
                      "data_fim": m["data_fim"], "source": "senado.comissoes", "source_url": url}
                     for m in membros_do_senador(corpo)]

    linhas: list[dict] = []
    sem_resposta: set[str] = set()
    with ThreadPoolExecutor(max_workers=6) as ex:
        fut = {ex.submit(_um, it): it[1] for it in perfis.items()}
        for f, pid in fut.items():
            try:
                linhas += f.result()[1]
            except Exception:  # noqa: BLE001 — senador sem resposta fica fora da conta
                sem_resposta.add(pid)
    fonte = {chave_membro(l): l for l in _sem_repetir(linhas)}
    banco = {k: v for k, v in _membros_banco(raw, "senado", source="senado.comissoes").items()
             if k[1] not in sem_resposta}
    cmp = comparar_membros(fonte, banco, _hoje())
    out = _relatar_membros(f"Senado ({len(perfis)} senadores)", fonte, banco, cmp)
    if sem_resposta:
        out.append(f"- ❌ {len(sem_resposta)} senadores sem resposta da API (fora da conta)")
    if reparar and (cmp["faltam"] or cmp["fim"]):
        n = _upsert(raw, "orgao_membro", [fonte[k] for k in cmp["faltam"] + cmp["fim"]], CONFLITO)
        out.append(f"- **reparo:** {n} participações regravadas da API")
    return out


def liderancas_atual(raw, ano: int, reparar: bool = False) -> list[str]:
    """Fotografia: a carga já tira o que saiu. Confere ids e o perfil ligado."""
    from pipeline.coletor import PoliticaRetry, obter_com_retry
    from pipeline.http import ClienteHttpUrllib
    from run_autorias import _mapa_perfis
    from senado.liderancas import URL, liderancas, resolver_perfil
    if ano != int(_hoje()[:4]):
        return []
    lids = liderancas(obter_com_retry(ClienteHttpUrllib(timeout=60), URL, politica=PoliticaRetry()))
    perfis = {"camara": _mapa_perfis(raw, "camara"), "senado": _mapa_perfis(raw, "senado")}
    fonte = {l["codigo_fonte"]: resolver_perfil(l, perfis) for l in lids}
    banco = {r["codigo_fonte"]: r["perfil_id"] for r in _paginar(
        lambda: raw.table("lideranca").select("id,codigo_fonte,perfil_id"))}
    out = [_linha("Lideranças (fotografia atual)", len(fonte), len(banco))]
    faltam = [c for c in fonte if c not in banco]
    sobram = [c for c in banco if c not in fonte]
    perfil = [c for c in fonte if c in banco and fonte[c] != banco[c]]
    sem = [l for l in lids if fonte[l["codigo_fonte"]] is None]
    for lst, txt in ((faltam, "faltam no banco"), (sobram, "sobram no banco"),
                     (perfil, "ligadas a perfil diferente do que o id da fonte resolve")):
        if lst:
            out.append(f"- {len(lst)} {txt}; ex.: {', '.join(lst[:5])}")
    if reparar and perfil:
        from run_orgaos import carregar_liderancas
        carregar_liderancas(raw)   # fotografia inteira de novo, com a resolução corrigida
        out.append(f"- **reparo:** lideranças recarregadas ({len(perfil)} religadas)")
    if sem:
        out.append(f"- {len(sem)} líderes sem perfil no banco; ex.: "
                   f"{', '.join(l['nome_parlamentar'] + ' (' + l['casa'] + ')' for l in sem[:6])}")
    return out



# -----------------------------------------------------------------------------
# Eventos (agenda) — Câmara pelo arquivo anual `eventos-{ano}.csv` (+ órgão em
# `eventosOrgaos`); Senado pela agenda mensal das comissões. A coleta diária lê
# só uma janela curta: evento remarcado/cancelado/encerrado depois fica com a
# situação velha.

URL_AGENDA_SENADO = "https://legis.senado.leg.br/dadosabertos/comissao/agenda/mes/{mes}"


def _hora(v) -> str:
    """Compara até o minuto, sem fuso (as fontes dão hora de parede)."""
    return str(v or "").replace(" ", "T")[:16]


def comparar_eventos(fonte: dict[str, dict], banco: dict[str, dict]) -> dict[str, list[str]]:
    comuns = fonte.keys() & banco.keys()
    return {
        "faltam": sorted(fonte.keys() - banco.keys()),
        "sobram": sorted(banco.keys() - fonte.keys()),
        "situacao": sorted(k for k in comuns
                           if (fonte[k].get("situacao") or "") != (banco[k].get("situacao") or "")),
        "horario": sorted(k for k in comuns
                          if _hora(fonte[k].get("data_hora_inicio")) != _hora(banco[k].get("data_hora_inicio"))),
    }


def _eventos_banco(raw, casa: str, ano: int) -> dict[str, dict]:
    return {r["id_fonte"]: r for r in _paginar(lambda: (
        raw.table("evento").select("id,id_fonte,situacao,data_hora_inicio,data_hora_fim")
        .eq("casa", casa).gte("data_hora_inicio", f"{ano}-01-01T00:00:00")
        .lt("data_hora_inicio", f"{ano + 1}-01-01T00:00:00")))}


def _eventos_por_id(raw, casa: str, ids: list[str]) -> dict[str, dict]:
    """Eventos do arquivo que o banco guarda com data de outro ano (remarcados)."""
    out: dict[str, dict] = {}
    for i in range(0, len(ids), 200):
        res = (raw.table("evento").select("id,id_fonte,situacao,data_hora_inicio,data_hora_fim")
               .eq("casa", casa).in_("id_fonte", ids[i:i + 200]).execute())
        out.update({r["id_fonte"]: r for r in res.data or []})
    return out


TIPOS_FORA_DA_AGENDA = frozenset({"Teste do Painel Eletrônico"})


def eventos_camara_do_arquivo(eventos, eventos_orgaos) -> dict[str, dict]:
    """{id: payload no formato da API} — o mesmo que `transformar_evento` lê.
    Teste do painel eletrônico (órgão TESTECOM, ~75/ano) não é evento
    legislativo: a coleta pela API nunca o trouxe e a agenda não o mostra."""
    orgaos: dict[str, list] = {}
    for r in eventos_orgaos:
        orgaos.setdefault(r.get("idEvento"), []).append(
            {"id": r.get("idOrgao"), "sigla": r.get("siglaOrgao")})
    out = {}
    for r in eventos:
        if not r.get("id") or not r.get("dataHoraInicio"):
            continue
        if r.get("descricaoTipo") in TIPOS_FORA_DA_AGENDA:
            continue
        out[r["id"]] = {
            "id": r["id"], "uri": r.get("uri"), "dataHoraInicio": r.get("dataHoraInicio"),
            "dataHoraFim": r.get("dataHoraFim") or None, "situacao": r.get("situacao"),
            "descricao": r.get("descricao"), "descricaoTipo": r.get("descricaoTipo"),
            "localExterno": r.get("localExterno") or None,
            "localCamara": {"nome": r.get("localCamara.nome") or None},
            "orgaos": orgaos.get(r["id"], []),
        }
    return out


def separar_sobras_pela_api(sobram: list[str], estado: dict[str, str]) -> dict[str, list[str]]:
    """O arquivo anual da Câmara omite eventos que a API publica (Secretaria da
    Mulher, 'EVENTOS', testes de painel): só é sobra o que a API dá 404."""
    return {"sobram": [k for k in sobram if estado.get(k) == "removida"],
            "so_na_api": [k for k in sobram if estado.get(k) == "existe"],
            "sem_resposta": [k for k in sobram if estado.get(k) not in ("removida", "existe")]}


def _relatar_eventos(rot: str, fonte: dict, banco: dict, cmp: dict) -> list[str]:
    # Eventos que só a API publica não entram na conta contra o arquivo.
    out = [_linha(f"{rot} eventos", len(fonte),
                  len(banco) - len(cmp.get("so_na_api", [])) - len(cmp.get("sem_resposta", [])))]
    for k, txt in (("faltam", "faltam no banco"), ("situacao", "com situação diferente da fonte"),
                   ("horario", "com horário de início diferente da fonte"),
                   ("sobram", "⚠️ sobram no banco (fora da fonte)"),
                   ("so_na_api", "fora do arquivo anual, mas publicados na API (não é sobra)"),
                   ("sem_resposta", "fora do arquivo; API sem resposta (indeterminado)")):
        if cmp.get(k):
            ex = cmp[k] if k == "sobram" and len(cmp[k]) <= 60 else cmp[k][:6]
            out.append(f"- {len(cmp[k]):,} {txt}; {'ids' if ex is cmp[k] else 'ex.'}: {', '.join(ex)}")
    if cmp["situacao"]:
        par = Counter((banco[k].get("situacao"), fonte[k].get("situacao")) for k in cmp["situacao"])
        out.append("- situação banco → fonte: " + "; ".join(
            f"{a} → {b}: {n}" for (a, b), n in par.most_common(5)))
    return out


def _gravar_eventos(raw, prata: list[dict], source: str, source_url: str) -> int:
    """Upsert por (casa, id_fonte) com o órgão ligado pelo slug — em lote (o
    `salvar_eventos` da coleta faz uma consulta por evento)."""
    from run_orgaos import _upsert
    from persistencia.repositorio import _COLS_EVENTO
    slugs = sorted({e["orgao_slug"] for e in prata if e.get("orgao_slug")})
    perfil: dict[str, str] = {}
    for i in range(0, len(slugs), 200):
        res = raw.table("profiles").select("id,slug").in_("slug", slugs[i:i + 200]).execute()
        perfil.update({r["slug"]: r["id"] for r in res.data or []})
    linhas = [{**{c: e.get(c) for c in _COLS_EVENTO},
               "orgao_profile_id": perfil.get(e.get("orgao_slug")),
               "source": source, "source_url": source_url} for e in prata]
    return _upsert(raw, "evento", linhas, "casa,id_fonte")


def linhas_de_correcao(prata: list[dict], source: str) -> list[dict]:
    """Evento que já existe: só situação e horário. O arquivo anual não traz o
    nome do órgão nem o link do registro — regravar a linha inteira os apagaria."""
    return [{"casa": e["casa"], "id_fonte": e["id_fonte"], "situacao": e.get("situacao"),
             "data_hora_inicio": e.get("data_hora_inicio"), "data_hora_fim": e.get("data_hora_fim"),
             "source": source} for e in prata]


def _reparar_eventos(raw, payloads: dict, cmp: dict, transformar, source: str, url_de) -> str:
    from run_orgaos import _upsert
    faltam = cmp["faltam"]
    corrigir = sorted(set(cmp["situacao"]) | set(cmp["horario"]))
    n = 0
    for u in sorted({url_de(k) for k in faltam}):
        n += _gravar_eventos(raw, [transformar(payloads[k]) for k in faltam if url_de(k) == u],
                             source, u)
    if corrigir:
        n += _upsert(raw, "evento", linhas_de_correcao(
            [transformar(payloads[k]) for k in corrigir], source), "casa,id_fonte")
    return f"- **reparo:** {len(faltam)} eventos inseridos, {len(corrigir)} com situação/horário corrigidos" if n else ""


def eventos_camara(raw, ano: int, tmp: str, reparar: bool) -> list[str]:
    from camara.eventos import transformar_evento

    def ler(url, nome):
        with open(_baixar(url.format(ano=ano), f"{tmp}/{nome}"), encoding="utf-8-sig") as f:
            return list(csv.DictReader(f, delimiter=";"))
    payloads = eventos_camara_do_arquivo(ler(URL_EVENTOS, "ev.csv"), ler(URL_EVENTOS_ORGAOS, "evo.csv"))
    fonte = {k: {"situacao": p["situacao"], "data_hora_inicio": p["dataHoraInicio"]}
             for k, p in payloads.items()}
    banco = _eventos_banco(raw, "camara", ano)
    banco.update(_eventos_por_id(raw, "camara", sorted(fonte.keys() - banco.keys())))
    cmp = comparar_eventos(fonte, banco)
    cmp.update(separar_sobras_pela_api(cmp["sobram"], _estado_na_api(cmp["sobram"], "eventos")))
    out = _relatar_eventos(f"Câmara {ano}", fonte, banco, cmp)
    if reparar:
        out.append(_reparar_eventos(raw, payloads, cmp, transformar_evento, "camara.eventos",
                                    lambda k: URL_EVENTOS.format(ano=ano)))
    return [l for l in out if l]


def eventos_senado(raw, ano: int, reparar: bool) -> list[str]:
    from senado.eventos import _como_lista, transformar_evento_senado
    ultimo_mes = 12 if ano < int(_hoje()[:4]) else int(_hoje()[5:7])
    payloads: dict[str, dict] = {}
    url_de: dict[str, str] = {}
    for m in range(1, ultimo_mes + 1):
        url = URL_AGENDA_SENADO.format(mes=f"{ano}{m:02d}")
        ag = (_json_com_retry(url) or {}).get("AgendaReuniao") or {}
        for r in _como_lista((ag.get("reunioes") or {}).get("reuniao")):
            if r.get("codigo") and r.get("dataInicio"):
                payloads[str(r["codigo"])] = r
                url_de[str(r["codigo"])] = url
    fonte = {k: {"situacao": p.get("situacao"), "data_hora_inicio": p.get("dataInicio")}
             for k, p in payloads.items()}
    banco = _eventos_banco(raw, "senado", ano)
    if ultimo_mes < 12:   # o mês corrente da fonte não fecha o ano: futuro fica fora
        banco = {k: v for k, v in banco.items()
                 if str(v.get("data_hora_inicio"))[:7] <= f"{ano}-{ultimo_mes:02d}"}
    banco.update(_eventos_por_id(raw, "senado", sorted(fonte.keys() - banco.keys())))
    cmp = comparar_eventos(fonte, banco)
    out = _relatar_eventos(f"Senado {ano} (comissões)", fonte, banco, cmp)
    if reparar:
        out.append(_reparar_eventos(raw, payloads, cmp, transformar_evento_senado,
                                    "senado.eventos", url_de.__getitem__))
    return [l for l in out if l]



# -----------------------------------------------------------------------------
# Identidade — a mesma pessoa como deputado e senador num perfil só (0062). A
# chave é nome civil + nascimento (o nome parlamentar tem homônimos: Bebeto,
# Pedro Chaves). Só lista: fundir mexe em tudo o que referencia o perfil, então
# é migration conferida, nunca reparo automático.

URL_DEPUTADOS = "https://dadosabertos.camara.leg.br/arquivos/deputados/csv/deputados.csv"


def _nome_chave(s) -> str:
    import re
    import unicodedata
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z ]", " ", s).split())


def pares_partidos(deputados: dict[str, dict], senadores: dict[str, dict]) -> list[tuple[str, str]]:
    """[(perfil do senador, perfil do deputado)] com nome civil e nascimento
    iguais e perfis diferentes. Entrada: {perfil: {nome_civil, data_nascimento}}."""
    por_chave: dict[tuple, list[str]] = {}
    for pid, d in deputados.items():
        if d.get("nome_civil") and d.get("data_nascimento"):
            por_chave.setdefault((_nome_chave(d["nome_civil"]), str(d["data_nascimento"])[:10]), []).append(pid)
    out = []
    for sid, s in senadores.items():
        if not (s.get("nome_civil") and s.get("data_nascimento")):
            continue
        for did in por_chave.get((_nome_chave(s["nome_civil"]), str(s["data_nascimento"])[:10]), []):
            if did != sid:
                out.append((sid, did))
    return sorted(out)


def candidatos_sem_nascimento(deputados: dict[str, dict], senadores: dict[str, dict]) -> list[tuple[str, str]]:
    """Senador SEM data de nascimento (a fonte não publica para suplente que
    nunca assumiu) com o mesmo nome civil completo de um deputado. Só nome não
    prova identidade: exige 3+ nomes e vai para conferência manual (0063 foi
    conferida pelo estado do mandato), nunca para fusão automática."""
    por_nome: dict[str, list[str]] = {}
    for pid, d in deputados.items():
        k = _nome_chave(d.get("nome_civil"))
        if len(k.split()) >= 3:
            por_nome.setdefault(k, []).append(pid)
    return sorted((sid, did) for sid, s in senadores.items() if not s.get("data_nascimento")
                  for did in por_nome.get(_nome_chave(s.get("nome_civil")), []) if did != sid)


def biografia_a_preencher(perfil: dict, linha_csv: dict) -> dict:
    """Campos vazios do perfil que o deputados.csv oficial preenche."""
    mapa = {"nome_civil": "nomeCivil", "data_nascimento": "dataNascimento",
            "naturalidade_uf": "ufNascimento", "naturalidade_municipio": "municipioNascimento"}
    return {c: linha_csv[k].strip() for c, k in mapa.items()
            if perfil.get(c) in (None, "") and (linha_csv.get(k) or "").strip()}


def identidade(raw, ano: int, tmp: str, reparar: bool) -> list[str]:
    if ano != int(_hoje()[:4]):
        return []
    with open(_baixar(URL_DEPUTADOS, f"{tmp}/deputados.csv"), encoding="utf-8-sig") as f:
        csv_dep = {r["uri"].rsplit("/", 1)[1]: r for r in csv.DictReader(f, delimiter=";")}
    ids = list(_paginar(lambda: raw.table("id_externo").select("id,profile_id,sistema,identificador")
                        .in_("sistema", ["camara", "senado"])))
    perfil_de = {(r["sistema"], r["identificador"]): r["profile_id"] for r in ids}
    cols = "id,nome,nome_civil,data_nascimento,naturalidade_uf,naturalidade_municipio"
    perfis = {r["id"]: r for r in _paginar(lambda: raw.table("profiles").select(cols)
                                           .eq("tipo", "parlamentar"))}
    out = []
    preencher = []
    for (sis, ident), pid in perfil_de.items():
        if sis == "camara" and ident in csv_dep and pid in perfis:
            novo = biografia_a_preencher(perfis[pid], csv_dep[ident])
            if novo:
                preencher.append((pid, novo))
                perfis[pid] = {**perfis[pid], **novo}
    if preencher:
        out.append(f"- {len(preencher):,} perfis de deputado sem nome civil/nascimento que o deputados.csv tem")
        if reparar:
            for pid, novo in preencher:
                raw.table("profiles").update(novo).eq("id", pid).execute()
            out.append(f"- **reparo:** {len(preencher):,} perfis completados")
    dep = {pid: perfis[pid] for (sis, _), pid in perfil_de.items() if sis == "camara" and pid in perfis}
    sen = {pid: perfis[pid] for (sis, _), pid in perfil_de.items() if sis == "senado" and pid in perfis}
    pares = pares_partidos(dep, sen)
    out.insert(0, f"- {'✅' if not pares else '⚠️'} identidade: {len(pares)} pessoa(s) com perfil de deputado e "
                  f"outro de senador (nome civil + nascimento iguais)")
    for s_id, d_id in pares[:20]:
        out.append(f"  - {perfis[s_id]['nome']} (senador {s_id}) = {perfis[d_id]['nome']} (deputado {d_id})")
    cand = candidatos_sem_nascimento(dep, sen)
    if cand:
        out.append(f"- {len(cand)} senador(es) sem nascimento com o nome civil de um deputado — conferir o estado à mão")
        for s_id, d_id in cand[:20]:
            out.append(f"  - {perfis[s_id]['nome_civil']} (senador {s_id}) ? deputado {d_id}")
    return out


def _hoje() -> str:
    from datetime import date
    return date.today().isoformat()


def _linha(rotulo: str, fonte: int, banco: int) -> str:
    d = banco - fonte
    pct = (100.0 * d / fonte) if fonte else 0.0
    marca = "✅" if abs(pct) < 0.5 else ("⚠️" if abs(pct) < 3 else "🔴")
    return f"- {marca} {rotulo}: fonte {fonte:,} · banco {banco:,} · Δ {d:+,} ({pct:+.1f}%)"


def _linha_valor(rotulo: str, fonte: float, banco: float) -> str:
    d = banco - fonte
    pct = (100.0 * d / fonte) if fonte else 0.0
    marca = "✅" if abs(pct) < 0.5 else ("⚠️" if abs(pct) < 3 else "🔴")
    return f"- {marca} {rotulo}: fonte R$ {fonte:,.2f} · banco R$ {banco:,.2f} · Δ {pct:+.2f}%"


def main() -> None:
    carregar_env()
    from supabase import create_client
    from persistencia.supabase_adapter import BancoSupabase

    raw = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    ano = int(os.environ["AQUARIUS_RECONC_ANO"])
    partes = os.environ.get("AQUARIUS_RECONC_PARTES", "proposicoes,senado_proposicoes,tramitacoes,senado_tramitacoes,votacoes,votos,presencas,senado_votacoes,discursos,senado_discursos,autorias,senado_autorias,emendas,orgaos,senado_orgaos,liderancas,eventos,senado_eventos,identidade,despesas,ceaps").split(",")
    reparar = os.environ.get("AQUARIUS_RECONC_REPARAR") == "1"
    # Proposições faltantes vêm do próprio arquivo oficial (upsert idempotente pelo
    # portão) — reparo seguro o bastante para a rodada mensal agendada.
    reparar_prop = reparar or os.environ.get("AQUARIUS_RECONC_REPARAR_PROPOSICOES") == "1"
    # Presença: a coleta grava a lista no dia da sessão e nunca mais a relê; quem
    # registra presença depois fica de fora (85597: 315 no banco, 495 na fonte).
    # Rebuscar é upsert da própria fonte — seguro para a rodada mensal.
    reparar_pres = reparar or os.environ.get("AQUARIUS_RECONC_REPARAR_PRESENCAS") == "1"

    # Discursos: upsert da própria fonte (faltantes de quem tem perfil e link do
    # inteiro teor que a fonte publicou depois) — seguro para a rodada mensal.
    reparar_disc = reparar or os.environ.get("AQUARIUS_RECONC_REPARAR_DISCURSOS") == "1"

    reparar_aut = reparar or os.environ.get("AQUARIUS_RECONC_REPARAR_AUTORIAS") == "1"

    reparar_emd = reparar or os.environ.get("AQUARIUS_RECONC_REPARAR_EMENDAS") == "1"

    reparar_org = reparar or os.environ.get("AQUARIUS_RECONC_REPARAR_ORGAOS") == "1"

    reparar_evt = reparar or os.environ.get("AQUARIUS_RECONC_REPARAR_EVENTOS") == "1"

    saida = [f"### Reconciliação {ano}"]
    with tempfile.TemporaryDirectory() as tmp:
        for parte in (p.strip() for p in partes if p.strip()):
            try:
                if parte == "proposicoes":
                    saida += proposicoes(raw, BancoSupabase(raw), ano, tmp, reparar_prop)
                elif parte == "senado_proposicoes":
                    saida += senado_proposicoes(raw, BancoSupabase(raw), ano, reparar_prop)
                elif parte == "tramitacoes":
                    saida += tramitacoes_camara(raw, BancoSupabase(raw), ano, tmp, reparar_prop)
                elif parte == "senado_tramitacoes":
                    saida += tramitacoes_senado(raw, BancoSupabase(raw), ano, reparar_prop)
                elif parte == "votacoes":
                    saida += votacoes(raw, BancoSupabase(raw), ano, tmp, reparar)
                elif parte == "votos":
                    saida += votos_camara(raw, BancoSupabase(raw), ano, tmp, reparar)
                elif parte == "presencas":
                    saida += presencas_camara(raw, BancoSupabase(raw), ano, tmp, reparar_pres)
                elif parte == "senado_votacoes":
                    saida += senado_votacoes(raw, BancoSupabase(raw), ano, reparar)
                elif parte in ("discursos", "senado_discursos"):
                    saida += discursos(raw, BancoSupabase(raw), ano,
                                       "camara" if parte == "discursos" else "senado",
                                       reparar_disc)
                elif parte == "autorias":
                    saida += autorias_camara(raw, ano, tmp, reparar_aut)
                elif parte == "senado_autorias":
                    saida += autorias_senado(raw, ano, reparar_aut)
                elif parte == "emendas":
                    saida += emendas(raw, BancoSupabase(raw), ano, tmp, reparar_emd)
                elif parte == "orgaos":
                    saida += orgaos_camara(raw, ano, tmp, reparar_org)
                elif parte == "senado_orgaos":
                    saida += orgaos_senado(raw, ano, reparar_org)
                elif parte == "liderancas":
                    saida += liderancas_atual(raw, ano, reparar_org)
                elif parte == "eventos":
                    saida += eventos_camara(raw, ano, tmp, reparar_evt)
                elif parte == "senado_eventos":
                    saida += eventos_senado(raw, ano, reparar_evt)
                elif parte == "identidade":
                    saida += identidade(raw, ano, tmp, reparar_org)
                elif parte == "despesas":
                    saida += despesas_camara(raw, ano, tmp)
                elif parte == "ceaps":
                    saida += ceaps(raw, BancoSupabase(raw), ano, reparar)
            except Exception as e:  # noqa: BLE001 — uma parte não derruba as outras
                saida.append(f"- ❌ {parte}: erro {type(e).__name__}: {e}")
            print("\n".join(saida[-4:]), flush=True)

    texto = "\n".join(saida) + "\n"
    print(texto)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(texto)
    if any("❌" in l for l in saida):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
