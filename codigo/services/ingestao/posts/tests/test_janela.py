import unittest

from run_posts_votacoes import DIAS_MAX, janela_dias, orgao_da_camara


class JanelaDiasTest(unittest.TestCase):
    def test_ausente_usa_padrao_de_7(self):
        self.assertEqual(janela_dias(None), 7)
        self.assertEqual(janela_dias(""), 7)

    def test_aceita_inteiro_na_faixa(self):
        self.assertEqual(janela_dias("14"), 14)
        self.assertEqual(janela_dias(" 1 "), 1)
        self.assertEqual(janela_dias(str(DIAS_MAX)), DIAS_MAX)

    def test_recusa_fora_da_faixa(self):
        for v in ("0", "-3", str(DIAS_MAX + 1)):
            with self.subTest(v=v), self.assertRaises(ValueError):
                janela_dias(v)

    def test_recusa_nao_inteiro(self):
        for v in ("14 dias", "7.5", "abc; rm -rf /"):
            with self.subTest(v=v), self.assertRaises(ValueError):
                janela_dias(v)


class OrgaoDaCamaraTest(unittest.TestCase):
    def test_plenario_e_comissao_vem_do_banco(self):
        self.assertEqual(orgao_da_camara({"orgao_sigla": "PLEN"}), "PLEN")
        self.assertEqual(orgao_da_camara({"orgao_sigla": "CCJC"}), "CCJC")

    def test_nulo_ou_vazio_nao_e_inferido(self):
        for v in ({}, {"orgao_sigla": None}, {"orgao_sigla": "  "}):
            with self.subTest(v=v):
                self.assertIsNone(orgao_da_camara(v))


if __name__ == "__main__":
    unittest.main()
