"""Carga das despesas da Câmara a partir do ARQUIVO ANUAL (ver camara/despesas_arquivo.py).

Um ano por execução (`AQUARIUS_DESP_ANO`), para rodar em matriz. Passos:
  1. baixa `Ano-{ano}.csv.zip`, valida o cabeçalho (contrato);
  2. por deputado: payload → mesmo portão do coletor da API (identidade de valor,
     código sintético p/ documento 0) → upsert por (perfil, documento, parcela);
  3. PODA (só com `AQUARIUS_DESP_PODAR=1`): o arquivo é a verdade do ano; linhas do
     banco (source camara.despesas, mesmo ano, deputados presentes no arquivo) cuja
     chave NÃO está no arquivo são obsoletas — cod_documento NULL do bug antigo,
     cópias, sintéticos calculados sobre o sinal invertido da API. Sem a flag, só
     RELATA quantas e quanto (ensaio). Trava: não poda se passar de 20% do ano.

Saída: resumo no stdout e em $GITHUB_STEP_SUMMARY.
"""

from __future__ import annotations

import os
import time
import urllib.request
from collections import defaultdict

from env_local import carregar_env

UA = {"User-Agent": "AquariusIngest/1.0", "Accept": "*/*"}
LIMITE_PODA = 0.20
_CAMPOS_COMPARAR = ("ano", "mes", "valor_documento", "valor_glosa", "valor_liquido",
                    "fornecedor_cnpj_cpf", "num_documento", "data_documento", "tipo_despesa")


def _baixar(url: str, tentativas: int = 4) -> bytes:
    for i in range(tentativas):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                return r.read()
        except Exception:  # noqa: BLE001
            if i == tentativas - 1:
                raise
            time.sleep(15 * (i + 1))
    raise RuntimeError("inalcançável")


def _linhas_do_banco(raw, ano: int, perfis) -> list[dict]:
    """Linhas do ano no banco, deputado a deputado. Usa o índice
    despesa_perfil_idx (perfil_id, ano, mes); o filtro por source+ano ordenado
    por id varria a tabela e estourava o statement_timeout (2026-12-04)."""
    out: list[dict] = []
    for perfil in perfis:
        inicio = 0
        while True:
            lote = (raw.table("despesa")
                    .select("id,perfil_id,cod_documento,parcela,variante,valor_liquido")
                    .eq("perfil_id", perfil).eq("ano", ano).eq("source", "camara.despesas")
                    .range(inicio, inicio + 999).execute().data or [])
            out.extend(lote)
            if len(lote) < 1000:
                break
            inicio += 1000
    return out


def main() -> None:
    carregar_env()
    from supabase import create_client

    from camara.despesas import atribuir_variantes, processar_despesas_para_prata
    from camara.despesas_arquivo import FONTE, URL_ARQUIVO, abrir_zip, linhas_do_csv, para_payload_api
    from persistencia.repositorio import lookup_id_externo, salvar_despesas
    from persistencia.supabase_adapter import BancoSupabase
    from pipeline.camadas import RegistroBronze

    raw = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    banco = BancoSupabase(raw)
    ano = int(os.environ["AQUARIUS_DESP_ANO"])
    podar = os.environ.get("AQUARIUS_DESP_PODAR") == "1"
    url = URL_ARQUIVO.format(ano=ano)

    print(f"=== DESPESAS Câmara {ano} — arquivo anual ===", flush=True)
    por_dep: dict[str, list] = defaultdict(list)
    liderancas = 0
    for linha in linhas_do_csv(abrir_zip(_baixar(url))):
        dep, payload = para_payload_api(linha)
        if dep is None:
            liderancas += 1
            continue
        por_dep[dep].append(RegistroBronze.de(FONTE, url, payload))
    n_arquivo = sum(len(v) for v in por_dep.values())
    print(f"  arquivo: {n_arquivo:,} linhas de {len(por_dep)} deputados "
          f"(+{liderancas:,} de lideranças, fora do escopo)", flush=True)

    lookup = lookup_id_externo(banco)
    chaves: set[tuple] = set()
    primeira: dict[tuple, dict] = {}
    dup: dict[str, int] = defaultdict(int)
    dup_soma: dict[str, float] = defaultdict(float)
    dup_ex: list[dict] = []
    neg_arquivo = 0
    multi = 0
    perfis_no_arquivo: set[str] = set()
    salvas = recusadas = sem_perfil = 0
    soma = 0.0
    motivos: dict[str, int] = defaultdict(int)
    for i, (dep, bronze) in enumerate(por_dep.items(), 1):
        perfil = lookup("camara", dep)
        if perfil is None:
            sem_perfil += len(bronze)
            continue
        perfis_no_arquivo.add(perfil)
        prata = processar_despesas_para_prata(bronze, dep)
        atribuir_variantes(prata.aprovados)
        multi += sum(1 for d in prata.aprovados if d["variante"])
        recusadas += len(prata.quarentena)
        for _, v in prata.quarentena:
            motivos[v.dimensao] += 1
        for d in prata.aprovados:
            k = (perfil, d["cod_documento"], d["parcela"], d["variante"])
            if k in primeira:
                # Mesma chave de upsert (com variante) duas vezes no arquivo: o
                # gravador fica com a ÚLTIMA. Idêntica = cópia inofensiva; distinta
                # = dinheiro some (com a variante, deve ser 0).
                a = primeira[k]
                ident = all(a.get(c) == d.get(c) for c in _CAMPOS_COMPARAR)
                dup["identicas" if ident else "distintas"] += 1
                # O upsert mantém a última: perde-se o valor da anterior.
                dup_soma["identicas" if ident else "distintas"] += a["valor_liquido"] or 0.0
                if not ident and len(dup_ex) < 5:
                    dup_ex.append({c: (a.get(c), d.get(c)) for c in _CAMPOS_COMPARAR
                                   if a.get(c) != d.get(c)})
            primeira[k] = d
            chaves.add(k)
            soma += d["valor_liquido"] or 0.0
            if (d["valor_liquido"] or 0) < 0:
                neg_arquivo += 1
        salvas += salvar_despesas(banco, prata.aprovados, lookup)
        if i % 100 == 0:
            print(f"  {i}/{len(por_dep)} deputados · {salvas:,} gravadas", flush=True)

    resumo = [f"### Despesas Câmara {ano} (arquivo anual)",
              f"- arquivo: {n_arquivo:,} linhas de deputados · {liderancas:,} de lideranças (fora)",
              f"- gravadas (upsert): {salvas:,} · soma líquida R$ {soma:,.2f}",
              f"- recusadas no portão: {recusadas:,} {dict(motivos) or ''}",
              f"- sem perfil no banco (deputado não ingerido): {sem_perfil:,}",
              f"- chave repetida no arquivo: {dup['identicas']:,} idênticas · "
              f"{dup['distintas']:,} DISTINTAS (R$ {dup_soma['distintas']:,.2f} que o upsert perde)",
              f"- linhas negativas no próprio arquivo (aprovadas): {neg_arquivo:,}",
              f"- linhas de documento com vários lançamentos (preservadas pela variante): {multi:,}"]
    for e in dup_ex:
        resumo.append(f"  - ex. distinta: {e}")

    banco_linhas = _linhas_do_banco(raw, ano, sorted(perfis_no_arquivo))
    def _k(r):
        return (r["perfil_id"], r["cod_documento"], r["parcela"], r.get("variante") or "")
    obsoletas = [r for r in banco_linhas if _k(r) not in chaves]
    soma_obs = sum(float(r["valor_liquido"] or 0) for r in obsoletas)
    # Linhas do ano de deputados AUSENTES do arquivo (a poda não as vê).
    tot = (raw.rpc("reconciliacao_despesa", {"p_source": "camara.despesas", "p_ano": ano})
           .execute().data or [{}])[0]
    fora_n = int(tot.get("registros") or 0) - len(banco_linhas)
    fora_v = float(tot.get("soma_liquido") or 0) - sum(float(r["valor_liquido"] or 0) for r in banco_linhas)
    resumo.append(f"- banco: deputados FORA do arquivo: {fora_n:,} linhas · R$ {fora_v:,.2f} (não podadas)")
    neg_mantidas = [r for r in banco_linhas if (r["valor_liquido"] or 0) < 0
                    and _k(r) in chaves]
    resumo.append(f"- banco: negativas com chave do arquivo (ficam após a poda): {len(neg_mantidas):,} · "
                  f"R$ {sum(float(r['valor_liquido']) for r in neg_mantidas):,.2f}")
    frac = len(obsoletas) / max(1, len(banco_linhas))
    resumo.append(f"- obsoletas no banco (fora do arquivo): {len(obsoletas):,} "
                  f"({frac:.1%} do ano) · R$ {soma_obs:,.2f}")
    if podar:
        if frac > LIMITE_PODA:
            resumo.append(f"- ❌ PODA RECUSADA: {frac:.1%} > {LIMITE_PODA:.0%} — revisar à mão")
        else:
            ids = [r["id"] for r in obsoletas]
            for j in range(0, len(ids), 200):
                raw.table("despesa").delete().in_("id", ids[j:j + 200]).execute()
            resumo.append(f"- ✂️ podadas: {len(ids):,}")
    else:
        resumo.append("- (ensaio: nada apagado; AQUARIUS_DESP_PODAR=1 apaga)")

    texto = "\n".join(resumo) + "\n"
    print(texto, flush=True)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(texto)
    if salvas == 0 or "❌" in texto:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
