import unittest

from senado.comissoes_membros import membros_do_senador
from senado.liderancas import liderancas, resolver_perfil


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

    def test_senador_ex_deputado_resolve_pelo_senado(self):
        # Plínio Valério: líder no SF, traz o codigoDeputado antigo (sem perfil).
        l = liderancas([{"codigo": 4, "casa": "SF", "codigoParlamentar": 5502, "codigoDeputado": 172711,
                         "nomeParlamentar": "Plínio Valério", "descricaoTipoLideranca": "Líder do Senado Federal"}])
        perfis = {"camara": {}, "senado": {"5502": "p-plinio"}}
        self.assertEqual(resolver_perfil(l[0], perfis), "p-plinio")

    def test_congresso_cai_para_o_senado_quando_a_camara_nao_tem_perfil(self):
        l = liderancas([{"codigo": 5, "casa": "CN", "codigoParlamentar": 631, "codigoDeputado": 3540,
                         "nomeParlamentar": "Magno Malta", "descricaoTipoLideranca": "Vice-líder do Congresso Nacional"}])
        self.assertEqual(resolver_perfil(l[0], {"camara": {}, "senado": {"631": "p-magno"}}), "p-magno")

    def test_deputado_na_camara_prefere_o_perfil_de_deputado(self):
        l = liderancas([{"codigo": 6, "casa": "CD", "codigoParlamentar": 5112, "codigoDeputado": 204472,
                         "nomeParlamentar": "José Medeiros", "descricaoTipoLideranca": "Vice-líder da Câmara dos Deputados"}])
        perfis = {"camara": {"204472": "p-dep"}, "senado": {"5112": "p-sen"}}
        self.assertEqual(resolver_perfil(l[0], perfis), "p-dep")

    def test_sem_perfil_em_nenhuma_casa_fica_nulo(self):
        l = liderancas([{"codigo": 7, "casa": "SF", "codigoParlamentar": 6174,
                         "nomeParlamentar": "X", "descricaoTipoLideranca": "Vice-líder do Senado Federal"}])
        self.assertIsNone(resolver_perfil(l[0], {"camara": {}, "senado": {}}))


if __name__ == "__main__":
    unittest.main()
