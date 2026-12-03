import unittest

from senado.comissoes_membros import membros_do_senador
from senado.liderancas import liderancas


def _com(cod="34", cargo="Titular", ini="2023-02-15", fim=None):
    return {"IdentificacaoComissao": {"CodigoComissao": cod, "SiglaComissao": "CCJ", "NomeComissao": "Constituição e Justiça",
                                      "SiglaCasaComissao": "SF"}, "DescricaoParticipacao": cargo, "DataInicio": ini, "DataFim": fim}


class TestComissoesSenado(unittest.TestCase):
    def test_lista_e_objeto_unico(self):
        corpo = {"MembroComissaoParlamentar": {"Parlamentar": {"MembroComissoes": {"Comissao": _com()}}}}
        self.assertEqual(membros_do_senador(corpo)[0]["orgao_sigla"], "CCJ")

    def test_sem_inicio_descartada(self):
        corpo = {"MembroComissaoParlamentar": {"Parlamentar": {"MembroComissoes": {"Comissao": [_com(ini=None), _com()]}}}}
        self.assertEqual(len(membros_do_senador(corpo)), 1)


class TestLiderancas(unittest.TestCase):
    def test_deputado_usa_id_da_camara(self):
        l = liderancas([{"codigo": 1, "casa": "CD", "codigoDeputado": 160553, "codigoParlamentar": 5221,
                         "nomeParlamentar": "Antonio Brito", "descricaoTipoLideranca": "Líder da Câmara dos Deputados",
                         "siglaPartido": "PSD", "numeroOrdemViceLider": 15}])
        self.assertEqual((l[0]["sistema"], l[0]["id_parlamentar_fonte"], l[0]["sigla_unidade"]), ("camara", "160553", "PSD"))

    def test_senador_usa_codigo_parlamentar_e_sem_tipo_e_recusado(self):
        l = liderancas([{"codigo": 2, "casa": "SF", "codigoParlamentar": 5012, "nomeParlamentar": "Randolfe",
                         "descricaoTipoLideranca": "Líder do Senado Federal"},
                        {"codigo": 3, "casa": "SF", "nomeParlamentar": "X"}])
        self.assertEqual(len(l), 1)
        self.assertEqual((l[0]["sistema"], l[0]["id_parlamentar_fonte"]), ("senado", "5012"))


if __name__ == "__main__":
    unittest.main()
