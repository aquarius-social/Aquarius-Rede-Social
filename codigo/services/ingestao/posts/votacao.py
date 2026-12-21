"""Feed, fase A — post de votação nominal de plenário, por MODELO DE TEXTO.

Sem IA: o texto é montado só com campos da fonte (título oficial da votação,
resultado, votos nominais, ementa). Nada é inferido, resumido ou adjetivado —
neutralidade em terceira pessoa por construção (princípio 2). `confianca_ia`
fica NULA, então todo post passa pela revisão editorial (princípio 5).

Seleção (o que vira post): votação de MÉRITO, em PLENÁRIO, com votos nominais.
  • Plenário: Senado — o `/votacao` só traz plenário. Câmara — a tabela mistura
    comissões (ex.: 578904-79, CCJC, 35 votos); o órgão é gravado na ingestão
    (`votacao.orgao_sigla == 'PLEN'`, 0065), conferido por quem chama.
  • Mérito: o título fala do texto da proposição (projeto, PEC, MP, substitutivo).
    Ficam de fora requerimentos (retirada de pauta, urgência, adiamento),
    destaques ("Mantido/Suprimido o texto", "matéria destacada", votação de um
    dispositivo), recursos, impugnações, admissibilidade, preferência e emendas
    avulsas — são dezenas por sessão e só
    fazem sentido dentro da votação principal.
"""

from __future__ import annotations

import re
from typing import Any

GERADOR = "modelo:votacao_v2"  # v2: "Ementa:" e turno no título (filtro não muda o texto)

CAMARA_API = "https://dadosabertos.camara.leg.br/api/v2"
SENADO_API = "https://legis.senado.leg.br/dadosabertos"

_NA_CASA = {"camara": "na Câmara", "senado": "no Senado"}

_TEXTO_PRINCIPAL = re.compile(
    r"\b(projeto de lei|proposta de emenda|medida provis[óo]ria|substitutiv[oa]|"
    r"subemenda substitutiva|pec\b|plp\b|pl\b|mpv?\b|plv\b|projeto de decreto|"
    r"projeto de resolu)", re.IGNORECASE)

_PROCEDIMENTO = re.compile(
    r"(requerimento|\brqs\b|prefer[êe]ncia|mantido o texto|suprimido o texto|"
    r"mat[ée]ria destacada|\bdestacad[oa]s?\b|emendas? de plen[áa]rio|"
    r"emendas?, subemenda e adequa|\brecurso\b|impugna[çc][ãa]o|admissibilidade|minuta)",
    re.IGNORECASE)

# Votação de UM DISPOSITIVO (destaque de artigo, parágrafo, inciso…): o objeto
# votado é o dispositivo, não o texto. Só conta quando o dispositivo é o objeto
# do verbo ("Votação do art. 10…", "Rejeitados os §§ 6º e 7º…"). Menção a artigo
# dentro da votação do texto ("Aprovado o Substitutivo…, exceto a parte em que
# suprime o artigo primeiro", "nos termos do § 3º do art. 5º da CF") NÃO exclui:
# a v2 excluía qualquer "artigo" e perdeu o PL 2.720/2023 (Câmara, 410 × 19).
_DISPOSITIVO = re.compile(
    r"\b(?:vota[çc][ãa]o(?:\s+nominal)?|aprovad[oa]s?|rejeitad[oa]s?)\s+(?:d?[oa]s?\s+)?"
    r"(?:§|arts?\.|artigos?\b|par[áa]grafos?\b|incisos?\b|caput\b|al[íi]neas?\b|ementa\b)",
    re.IGNORECASE)

# Emenda avulsa ("Emenda nº 40 ao PLP…"); a emenda SUBSTITUTIVA é o texto todo.
_EMENDA_AVULSA = re.compile(r"\bemendas?\s+n[ºo°]?\s*\d+(?!\d)(?!\s*\(substitutivo\))", re.IGNORECASE)

_TURNO = re.compile(
    r"\((\d)\s*[ºo°]\s*turno\)|\bem\s+(primeiro|segundo)\s+turno|\bturno\s+suplementar",
    re.IGNORECASE)


def turno(titulo: str | None) -> str | None:
    """Turno da votação, quando o título oficial o declara. Nunca inferido."""
    m = _TURNO.search(titulo or "")
    if not m:
        return None
    if m.group(1):
        return f"{m.group(1)}º turno"
    if m.group(2):
        return "1º turno" if m.group(2).lower() == "primeiro" else "2º turno"
    return "turno suplementar"


PAPEL_DO_VOTO = {"sim": "votou_a_favor", "nao": "votou_contra", "abstencao": "absteve_se"}


def eh_votacao_de_merito(titulo: str | None) -> bool:
    """Título oficial da votação → é a votação do texto principal?"""
    t = (titulo or "").strip()
    if not t or _PROCEDIMENTO.search(t) or _DISPOSITIVO.search(t) or _EMENDA_AVULSA.search(t):
        return False
    return bool(_TEXTO_PRINCIPAL.search(t))


def placar(votos: list[str]) -> dict[str, int]:
    """Contagem dos votos nominais registrados. Ausência não é voto."""
    out = {"sim": 0, "nao": 0, "abstencao": 0, "obstrucao": 0}
    for v in votos:
        if v in out:
            out[v] += 1
    return out


def _plural(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def source_url(casa: str, votacao_id_fonte: str, proposicao_id_fonte: str | None) -> str:
    """URL oficial que devolve ESTA votação (conferida ao vivo em 2026-12-16)."""
    if casa == "camara":
        return f"{CAMARA_API}/votacoes/{votacao_id_fonte}"
    return f"{SENADO_API}/votacao?codigoMateria={proposicao_id_fonte}"


def montar_post(votacao: dict, proposicao: dict, votos: list[dict],
                autores: list[dict]) -> dict[str, Any]:
    """Monta o post e os perfis vinculados. Não decide seleção (quem chama já
    filtrou mérito e plenário). Recusa sem proposição: post sem objeto não sai."""
    if not proposicao or not proposicao.get("identificador"):
        raise ValueError(f"votação {votacao.get('id')} sem proposição identificada")
    casa = votacao["casa"]
    ident = proposicao["identificador"]
    p = placar([v["voto"] for v in votos])

    linhas = [(votacao.get("titulo") or "").strip()]
    if votacao.get("resultado"):
        linhas.append(f"Resultado registrado na fonte: {votacao['resultado'].strip().capitalize()}.")
    contagem = [_plural(p["sim"], "voto sim", "votos sim"),
                _plural(p["nao"], "voto não", "votos não")]
    if p["abstencao"]:
        contagem.append(_plural(p["abstencao"], "abstenção", "abstenções"))
    if p["obstrucao"]:
        contagem.append(_plural(p["obstrucao"], "obstrução", "obstruções"))
    linhas.append("Votos nominais registrados: " + ", ".join(contagem) + ".")
    if proposicao.get("ementa"):
        # "Ementa:" serve a qualquer tipo (o PL, a PEC) — sem errar o gênero.
        linhas.append(f"Ementa: {proposicao['ementa'].strip()}")

    perfis: list[dict] = []
    vistos: set[tuple[str, str]] = set()
    for a in sorted(autores, key=lambda a: a.get("ordem") or 0):
        if a.get("perfil_id") and (a["perfil_id"], "autoria") not in vistos:
            vistos.add((a["perfil_id"], "autoria"))
            perfis.append({"perfil_id": a["perfil_id"], "papel": "autoria", "ordem": len(perfis)})
    for v in votos:
        papel = PAPEL_DO_VOTO.get(v["voto"])
        if papel and v.get("perfil_id") and (v["perfil_id"], papel) not in vistos:
            vistos.add((v["perfil_id"], papel))
            perfis.append({"perfil_id": v["perfil_id"], "papel": papel, "ordem": len(perfis)})

    return {
        "post": {
            "tipo": "votacao",
            "titulo": " · ".join(x for x in (f"Votação nominal {_NA_CASA[casa]}", ident,
                                              turno(votacao.get("titulo"))) if x),
            "corpo": "\n\n".join(linhas),
            "origem_tipo": "votacao",
            "origem_id": votacao["id"],
            "status": "revisao",
            "confianca_ia": None,
            "gerador": GERADOR,
            "source": f"{casa}.votacoes",
            "source_url": source_url(casa, votacao["id_na_fonte"], proposicao.get("id_na_fonte")),
            "synced_at": votacao["synced_at"],
            "data_fato": votacao["data_hora"],
        },
        "perfis": perfis,
    }
