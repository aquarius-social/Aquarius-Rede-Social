"""Carga das despesas pelo arquivo anual (achados 2026-12-04). Aceita e recusa (§5.2)."""

import io
import unittest

from camara.despesas import atribuir_variantes, processar_despesas_para_prata, transformar_despesa
from camara.despesas_arquivo import (
    COLUNAS_EXIGIDAS, CabecalhoInesperado, linhas_do_csv, para_payload_api)
from pipeline.camadas import RegistroBronze

CAB = ["txNomeParlamentar", "cpf", "ideCadastro", "ideDocumento", "numParcela", "numAno",
       "numMes", "txtDescricao", "indTipoDocumento", "txtNumero", "datEmissao",
       "vlrDocumento", "vlrGlosa", "vlrLiquido", "txtFornecedor", "txtCNPJCPF",
       "numLote", "numRessarcimento", "urlDocumento"]


def _csv(*linhas, cabecalho=CAB):
    out = io.StringIO()
    out.write(";".join(cabecalho) + "\n")
    for l in linhas:
        out.write(";".join(str(l.get(c, "")) for c in cabecalho) + "\n")
    out.seek(0)
    return out


def _linha(**kw):
    base = {"ideCadastro": "74374", "ideDocumento": "6698325", "numParcela": "0",
            "numAno": "2018", "numMes": "11", "txtDescricao": "DIVULGAÇÃO DA ATIVIDADE PARLAMENTAR.",
            "indTipoDocumento": "0", "txtNumero": "20", "datEmissao": "2018-11-05T00:00:00",
            "vlrDocumento": "55899.55", "vlrGlosa": "0", "vlrLiquido": "55899.55",
            "txtFornecedor": "F. F. VIEIRA", "txtCNPJCPF": "00000000000191",
            "numLote": "1", "numRessarcimento": "", "urlDocumento": ""}
    base.update(kw)
    return base


class TestContrato(unittest.TestCase):
    def test_cabecalho_completo_aceita(self):
        self.assertEqual(len(list(linhas_do_csv(_csv(_linha())))), 1)

    def test_coluna_ausente_quebra_alto(self):
        cab = [c for c in CAB if c != "vlrLiquido"]
        with self.assertRaises(CabecalhoInesperado):
            list(linhas_do_csv(_csv(_linha(), cabecalho=cab)))

    def test_contrato_cobre_o_que_o_carregador_le(self):
        self.assertTrue(COLUNAS_EXIGIDAS <= set(CAB))


class TestConversao(unittest.TestCase):
    def test_linha_do_arquivo_vira_despesa_positiva_e_passa_no_portao(self):
        dep, p = para_payload_api(_linha())
        self.assertEqual(dep, "74374")
        r = processar_despesas_para_prata([RegistroBronze.de("camara.despesas", "u", p)], dep)
        self.assertEqual(len(r.aprovados), 1)
        d = r.aprovados[0]
        self.assertEqual(d["valor_liquido"], 55899.55)      # o que a API publicou como −55.899,55
        self.assertEqual(d["cod_documento"], 6698325)
        self.assertEqual(d["data_documento"], "2018-11-05")
        self.assertEqual(d["tipo_documento"], "Nota Fiscal")

    def test_lideranca_sem_ide_cadastro_fica_fora(self):
        dep, _ = para_payload_api(_linha(ideCadastro=""))
        self.assertIsNone(dep)

    def test_documento_zero_ganha_sintetico(self):
        dep, p = para_payload_api(_linha(ideDocumento="0", txtNumero="6482243"))
        self.assertLess(transformar_despesa(p, dep)["cod_documento"], 0)

    def test_tipo_documento_desconhecido_nao_inventa(self):
        _, p = para_payload_api(_linha(indTipoDocumento="9"))
        self.assertIsNone(p["tipoDocumento"])

    def test_sinal_invertido_no_arquivo_tambem_e_recusado(self):
        dep, p = para_payload_api(_linha(vlrLiquido="-55899.55"))
        r = processar_despesas_para_prata([RegistroBronze.de("camara.despesas", "u", p)], dep)
        self.assertEqual(r.aprovados, [])


class TestVariante(unittest.TestCase):
    """Achado 2026-12-05: documento+parcela com várias linhas legítimas."""
    def _aprovados(self, *linhas):
        bronze = []
        for kw in linhas:
            dep, p = para_payload_api(_linha(**kw))
            bronze.append(RegistroBronze.de("camara.despesas", "u", p))
        return processar_despesas_para_prata(bronze, dep).aprovados

    def test_documento_unico_mantem_chave_de_sempre(self):
        a = self._aprovados({})
        atribuir_variantes(a)
        self.assertEqual(a[0]["variante"], "")

    def test_original_e_estorno_coexistem(self):
        a = self._aprovados(
            {"numMes": "11", "vlrDocumento": "1386.5", "vlrLiquido": "1386.5"},
            {"numMes": "12", "vlrDocumento": "-1318.71", "vlrLiquido": "-1318.71",
             "datEmissao": "2019-12-20T00:00:00"})
        atribuir_variantes(a)
        self.assertEqual(len({d["variante"] for d in a}), 2)
        self.assertTrue(all(d["variante"] for d in a))
        self.assertAlmostEqual(sum(d["valor_liquido"] for d in a), 67.79, places=2)

    def test_variante_independe_da_ordem(self):
        x = {"vlrDocumento": "80", "vlrLiquido": "80"}
        y = {"vlrDocumento": "2007.3", "vlrLiquido": "2007.3"}
        a, b = self._aprovados(x, y), self._aprovados(y, x)
        atribuir_variantes(a); atribuir_variantes(b)
        self.assertEqual({d["variante"] for d in a}, {d["variante"] for d in b})

    def test_copia_identica_continua_colapsando(self):
        """Recusa: duas linhas iguais não viram duas despesas."""
        a = self._aprovados({}, {})
        atribuir_variantes(a)
        self.assertEqual(a[0]["variante"], a[1]["variante"])


if __name__ == "__main__":
    unittest.main()
