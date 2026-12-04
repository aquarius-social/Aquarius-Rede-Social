"""Testes do coletor de despesas / CEAP (Área A, §8).

O coração é a identidade §5.2: documento - glosa = líquido, com um caso que
aceita e um que recusa.
"""

import unittest
from typing import Any

from camara.despesas import (
    coletar_bronze_despesas,
    processar_despesas_para_prata,
    rodada_despesas,
    transformar_despesa,
)
from contrato.canario import EstadoContrato
from pipeline.camadas import RegistroBronze


class _Resp:
    def __init__(self, status, corpo):
        self.status = status
        self.corpo = corpo
    def texto(self):
        return str(self.corpo)


class ClienteFake:
    def __init__(self, por_url):
        self.por_url = {k: list(v) for k, v in por_url.items()}
    def get(self, url, params=None):
        fila = self.por_url.get(url)
        if fila is None:
            raise AssertionError(f"sem resposta para {url}")
        return fila.pop(0)


def _despesa(doc=2000.0, glosa=0.0, liq=2000.0, cod=123, parcela=0):
    return {"ano": 2025, "mes": 12, "tipoDespesa": "DIVULGAÇÃO",
            "tipoDocumento": "Nota Fiscal", "codDocumento": cod, "codLote": 9,
            "numDocumento": "NF-1", "numRessarcimento": "R1", "parcela": parcela,
            "dataDocumento": "2025-12-15", "valorDocumento": doc,
            "valorGlosa": glosa, "valorLiquido": liq,
            "nomeFornecedor": "Fornecedor X", "cnpjCpfFornecedor": "00000000000191",
            "urlDocumento": "http://x"}


def _bronze(payload):
    return RegistroBronze.de("camara.despesas", "https://x", payload)


class _ClienteCaptura:
    """Captura os params de cada GET, para checar a query montada."""
    def __init__(self, corpo):
        self.corpo = corpo
        self.chamadas: list[tuple[str, Any]] = []
    def get(self, url, params=None):
        self.chamadas.append((url, params))
        return _Resp(200, self.corpo)


class TestQueryDespesa(unittest.TestCase):
    def test_inclui_idlegislatura_quando_fornecida(self):
        # A API exige idLegislatura; sem ele volta 200 vazio (§21 modo 1). O
        # coletor DEVE mandá-lo — senão o backfill traz zero em silêncio.
        cli = _ClienteCaptura({"dados": [_despesa()], "links": []})
        coletar_bronze_despesas(cli, "204379", ano=2018, id_legislatura=55)
        _, params = cli.chamadas[0]
        self.assertEqual(params.get("idLegislatura"), 55)
        self.assertEqual(params.get("ano"), 2018)

    def test_omite_idlegislatura_quando_ausente(self):
        cli = _ClienteCaptura({"dados": [], "links": []})
        coletar_bronze_despesas(cli, "204379", ano=2018)
        _, params = cli.chamadas[0]
        self.assertNotIn("idLegislatura", params)


class TestTransformacaoDespesa(unittest.TestCase):
    def test_shape(self):
        p = transformar_despesa(_despesa(cod=123), "204379")
        self.assertEqual(p["deputado_id_fonte"], "204379")
        self.assertEqual(p["ano"], 2025)
        self.assertEqual(p["cod_documento"], 123)
        self.assertEqual(p["valor_liquido"], 2000.0)


class TestCodigoSintetico(unittest.TestCase):
    """codDocumento 0 = muitas linhas distintas (SIGEPA, ramal, Correios), achado
    na reconciliação 2026-12-04. Nunca None: None colapsava no lote e duplicava
    entre coletas."""

    def _linha(self, num, liq=-8.58, doc=8.58):
        d = _despesa(cod=0, doc=doc, glosa=0, liq=liq)
        d["numDocumento"] = num
        return d

    def test_cod_zero_vira_negativo_nunca_none(self):
        p = transformar_despesa(self._linha("6482243"), "178929")
        self.assertIsNotNone(p["cod_documento"])
        self.assertLess(p["cod_documento"], 0)
        self.assertLess(abs(p["cod_documento"]), 2**63)    # cabe no bigint

    def test_estavel_entre_coletas(self):   # mesma linha → mesmo código → upsert, não cópia
        a = transformar_despesa(self._linha("6482243"), "178929")["cod_documento"]
        b = transformar_despesa(self._linha("6482243"), "178929")["cod_documento"]
        self.assertEqual(a, b)

    def test_linhas_distintas_nao_colapsam(self):
        codigos = {transformar_despesa(self._linha(str(n)), "178929")["cod_documento"]
                   for n in range(6482243, 6482243 + 82)}
        self.assertEqual(len(codigos), 82)

    def test_passagem_e_estorno_sao_linhas_diferentes(self):
        ida = transformar_despesa(self._linha("1272154934368", 2008.01, 2008.01), "1")
        volta = transformar_despesa(self._linha("1272154934368", -2008.01, -2008.01), "1")
        self.assertNotEqual(ida["cod_documento"], volta["cod_documento"])

    def test_codigo_real_da_fonte_e_preservado(self):
        self.assertEqual(transformar_despesa(_despesa(cod=7001), "1")["cod_documento"], 7001)


class TestIdentidadeValor(unittest.TestCase):
    def test_identidade_coerente_passa(self):
        r = processar_despesas_para_prata(
            [_bronze(_despesa(doc=2000, glosa=50, liq=1950))], "1")
        self.assertEqual(len(r.aprovados), 1)

    def test_identidade_violada_vai_para_quarentena(self):
        r = processar_despesas_para_prata(
            [_bronze(_despesa(doc=2000, glosa=50, liq=1900))], "1")  # 1950 != 1900
        self.assertEqual(r.aprovados, [])
        self.assertEqual(r.quarentena[0][1].dimensao, "precisao")

    def test_sinal_invertido_recusa(self):
        # API 2026-12-04: documento 55.899,55, líquido −55.899,55 (deputado 74374).
        # O arquivo anual soma positivo; aceitar gravou negativos sobre os corretos.
        r = processar_despesas_para_prata(
            [_bronze(_despesa(doc=55899.55, glosa=0, liq=-55899.55))], "74374")
        self.assertEqual(r.aprovados, [])

    def test_sinal_invertido_com_modulo_errado_recusa(self):
        r = processar_despesas_para_prata(
            [_bronze(_despesa(doc=8.58, glosa=0, liq=-9.00, cod=0))], "178929")
        self.assertEqual(r.aprovados, [])

    def test_estorno_negativo_coerente_passa(self):
        """Achado da fonte viva: estorno (valor negativo) é legítimo e satisfaz
        a identidade — deve PASSAR, não ir à quarentena. Recusar por sinal
        descartaria reembolsos reais (ex.: passagem aérea cancelada)."""
        r = processar_despesas_para_prata(
            [_bronze(_despesa(doc=-3121.6, glosa=0.0, liq=-3121.6))], "1")
        self.assertEqual(len(r.aprovados), 1)
        self.assertEqual(r.quarentena, [])


class TestRodadaDespesas(unittest.TestCase):
    _URL = "https://dadosabertos.camara.leg.br/api/v2/deputados/204379/despesas"

    def test_rodada_feliz(self):
        cli = ClienteFake({self._URL: [_Resp(200, {"dados": [
            _despesa(cod=1), _despesa(cod=2, doc=100, glosa=0, liq=100)],
            "links": []})]})
        r = rodada_despesas(cli, "204379", ano=2025, canario_validado=True,
                            linha_base=None)
        self.assertIs(r.estado, EstadoContrato.OK)
        self.assertEqual(len(r.prata.aprovados), 2)

    def test_falha(self):
        cli = ClienteFake({self._URL: [_Resp(404, "x")]})
        r = rodada_despesas(cli, "204379", ano=2025, canario_validado=True,
                            linha_base=None)
        self.assertIs(r.estado, EstadoContrato.FALHA)
        self.assertIsNone(r.prata)


if __name__ == "__main__":
    unittest.main(verbosity=2)
