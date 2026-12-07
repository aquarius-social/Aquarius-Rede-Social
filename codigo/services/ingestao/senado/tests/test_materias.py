"""Testes do coletor de matérias do Senado (proposições, Área B bicameral).

Campos conferidos contra a fonte viva (2026-07-31, PL 2024). Produz a mesma
prata que a Câmara (casa_origem='senado') — reusa `salvar_proposicoes`.
"""

import unittest

from contrato.canario import EstadoContrato
from pipeline.camadas import RegistroBronze
from senado.materias import (
    _aaaammdd,
    extrair_enriquecimento_materia,
    situacao_do_processo,
    processar_materias_para_prata,
    rodada_materias,
    transformar_materia,
)

BASE = "https://legis.senado.leg.br/dadosabertos"
URL = f"{BASE}/materia/pesquisa/lista"


class TestEnriquecimentoMateria(unittest.TestCase):
    def test_extrai_situacao_e_tema(self):
        det = {"DetalheMateria": {"Materia": {"DadosBasicosMateria": {
            "IndexacaoMateria": " CRIAÇÃO ,  LEI FEDERAL ;\n MILITAR "}}}}
        # Situacao aninhada (pode vir lista) — o extrator acha em qualquer nível
        sit = {"SituacaoAtualMateria": {"Materia": {"Situacao": [
            {"DescricaoSituacao": "AGUARDANDO DESIGNAÇÃO DO RELATOR"}]}}}
        e = extrair_enriquecimento_materia(det, sit)
        self.assertEqual(e["situacao"], "AGUARDANDO DESIGNAÇÃO DO RELATOR")
        self.assertEqual(e["tema"], "CRIAÇÃO , LEI FEDERAL , MILITAR")  # ; -> , e espaços colapsados

    def test_ausente_vira_none(self):  # §1
        e = extrair_enriquecimento_materia({}, {})
        self.assertEqual(e, {"situacao": None, "tema": None})

    # Forma real de /processo/7354152 (PLS 7/2018), conferida em 2026-12-07:
    # situacaoatual devolvia só o local (COARQ), sem DescricaoSituacao.
    PROC = {"autuacoes": [{"situacoes": [
        {"descricao": "AGUARDANDO RECEBIMENTO DE EMENDAS", "inicio": "2018-02-05", "fim": "2018-02-19"},
        {"descricao": "ARQUIVADA AO FINAL DA LEGISLATURA", "inicio": "2022-12-22", "fim": "2024-07-11"},
        {"descricao": "AUDIÊNCIA PÚBLICA", "inicio": "2019-04-24", "fim": "2022-12-22"},
    ]}]}

    def test_arquivada_cai_para_o_processo(self):
        sit = {"SituacaoAtualMateria": {"Materias": {"Materia": [{"SituacaoAtual": {
            "Autuacoes": {"Autuacao": [{"LocalAdministrativo": {"SiglaLocal": "COARQ"}}]}}}]}}}
        e = extrair_enriquecimento_materia({}, sit, self.PROC)
        self.assertEqual(e["situacao"], "ARQUIVADA AO FINAL DA LEGISLATURA")

    def test_endpoint_antigo_com_situacao_tem_precedencia(self):
        sit = {"x": {"DescricaoSituacao": "PRONTA PARA A PAUTA"}}
        e = extrair_enriquecimento_materia({}, sit, self.PROC)
        self.assertEqual(e["situacao"], "PRONTA PARA A PAUTA")

    def test_situacao_aberta_vence_fechada_mais_recente(self):
        proc = {"autuacoes": [{"situacoes": [
            {"descricao": "MATÉRIA COM A RELATORIA", "inicio": "2020-01-01", "fim": None},
            {"descricao": "FECHADA DEPOIS", "inicio": "2021-01-01", "fim": "2021-02-01"}]}]}
        self.assertEqual(situacao_do_processo(proc), "MATÉRIA COM A RELATORIA")

    def test_processo_sem_situacao_recusa_vira_none(self):  # §1
        self.assertIsNone(situacao_do_processo({"autuacoes": [{"situacoes": []}]}))
        self.assertIsNone(situacao_do_processo({}))
        self.assertIsNone(situacao_do_processo({"autuacoes": [{"situacoes": [{"descricao": None, "inicio": "2020-01-01"}]}]}))


class _Resp:
    def __init__(self, status, corpo):
        self.status = status
        self.corpo = corpo
    def texto(self):
        return str(self.corpo)


class ClienteFake:
    """Fila por sigla (o coletor consulta uma vez por sigla)."""
    def __init__(self, por_sigla):
        self.por_sigla = por_sigla
        self.siglas_consultadas = []
    def get(self, url, params=None):
        sigla = (params or {}).get("sigla")
        self.siglas_consultadas.append(sigla)
        return _Resp(200, self.por_sigla.get(sigla, {}))


def _materia(cod="161856", sigla="PL", numero="00001", ano="2024",
             ementa="Altera a Lei; dispõe sobre\nalgo.", data="2024-01-02"):
    return {"Codigo": cod, "DescricaoIdentificacao": f"{sigla} {int(numero)}/{ano}",
            "Sigla": sigla, "Numero": numero, "Ano": ano, "Ementa": ementa,
            "Autor": "Senador X (PP/SE)", "Data": data,
            "UrlDetalheMateria": f"http://x/materia/{cod}"}


def _wrap(materias):
    return {"PesquisaBasicaMateria": {"Materias": {"Materia": materias}}}


def _bronze(item):
    return RegistroBronze.de("senado.materias", "u", item)


class TestFormatoData(unittest.TestCase):
    def test_iso_vira_aaaammdd(self):
        self.assertEqual(_aaaammdd("2024-06-01"), "20240601")


class TestTransformacao(unittest.TestCase):
    def test_shape_e_limpeza_de_ementa(self):
        p = transformar_materia(_materia())
        self.assertEqual(p["casa_origem"], "senado")
        self.assertEqual(p["id_fonte"], "161856")
        self.assertEqual(p["tipo"], "PL")
        self.assertEqual(p["numero"], 1)      # "00001" → 1
        self.assertEqual(p["ano"], 2024)
        self.assertEqual(p["identificador"], "PL 1/2024")
        # ; vira , e a quebra de linha some (§3.2)
        self.assertNotIn(";", p["ementa"])
        self.assertNotIn("\n", p["ementa"])
        self.assertEqual(p["data_apresentacao"], "2024-01-02")


class TestPortao(unittest.TestCase):
    def test_valido_passa(self):
        r = processar_materias_para_prata([_bronze(_materia())])
        self.assertEqual(len(r.aprovados), 1)

    def test_tipo_nao_suportado_vai_para_quarentena(self):
        """RQS (requerimento, procedural) não está no enum → quarentena honesta,
        não erro. (aceita/recusa: PL passa, RQS não.)"""
        r = processar_materias_para_prata([_bronze(_materia(sigla="RQS"))])
        self.assertEqual(r.aprovados, [])
        self.assertTrue(len(r.quarentena) == 1)


class TestRodada(unittest.TestCase):
    def test_rodada_consulta_por_sigla_e_agrega(self):
        cli = ClienteFake({
            "PL": _wrap([_materia(cod="1", sigla="PL")]),
            "PEC": _wrap([_materia(cod="2", sigla="PEC", numero="7")]),
            "PLP": _wrap([]),
            "PDL": _wrap([]),
        })
        r = rodada_materias(cli, data_inicio="2024-06-01", data_fim="2024-06-30",
                            canario_validado=True, linha_base=None)
        self.assertIs(r.estado, EstadoContrato.OK)
        self.assertEqual(len(r.prata.aprovados), 2)
        self.assertEqual(cli.siglas_consultadas, ["PL", "PEC", "PLP", "PDL"])

    def test_janela_vazia_e_ok(self):
        cli = ClienteFake({s: _wrap([]) for s in ("PL", "PEC", "PLP", "PDL")})
        r = rodada_materias(cli, data_inicio="2024-01-01", data_fim="2024-01-02",
                            canario_validado=True, linha_base=None)
        self.assertIs(r.estado, EstadoContrato.OK)
        self.assertEqual(r.prata.aprovados, [])


class TestSiglasLegadas(unittest.TestCase):
    """Antes de 2019 o Senado usava PLS/PLC/PDS. Sem elas, 2018 ficava com 21
    matérias (só PECs) contra ~877 na fonte."""

    def test_pls_vira_pl_e_preserva_identificador(self):
        p = transformar_materia(_materia(sigla="PLS", ano="2018"))
        self.assertEqual(p["tipo"], "PL")
        self.assertTrue(p["identificador"].startswith("PLS "))

    def test_pds_vira_pdl_e_plc_vira_pl(self):
        self.assertEqual(transformar_materia(_materia(sigla="PDS"))["tipo"], "PDL")
        self.assertEqual(transformar_materia(_materia(sigla="PLC"))["tipo"], "PL")

    def test_legadas_passam_no_portao(self):
        r = processar_materias_para_prata([_bronze(_materia(sigla="PLS", ano="2018"))])
        self.assertEqual(len(r.aprovados), 1)

    def test_rodada_2018_consulta_as_legadas(self):
        sig = ("PL", "PEC", "PLP", "PDL", "PLS", "PLC", "PDS")
        cli = ClienteFake({s: _wrap([]) for s in sig})
        cli.por_sigla["PLS"] = _wrap([_materia(cod="9", sigla="PLS", ano="2018")])
        r = rodada_materias(cli, data_inicio="2017-12-30", data_fim="2018-12-31",
                            canario_validado=True, linha_base=None)
        self.assertEqual(cli.siglas_consultadas, list(sig))
        self.assertEqual(len(r.prata.aprovados), 1)

    def test_janela_recente_nao_paga_consultas_legadas(self):
        # Recusa do caso oposto: a ingestão diária não ganha chamadas extras.
        cli = ClienteFake({s: _wrap([]) for s in ("PL", "PEC", "PLP", "PDL")})
        rodada_materias(cli, data_inicio="2026-11-01", data_fim="2026-11-30",
                        canario_validado=True, linha_base=None)
        self.assertEqual(cli.siglas_consultadas, ["PL", "PEC", "PLP", "PDL"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
