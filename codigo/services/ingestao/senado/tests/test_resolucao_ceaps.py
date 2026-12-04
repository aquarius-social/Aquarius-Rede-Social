"""Resolução do senador da CEAPS por nome na data do fato. Aceita e recusa (§5.2)."""

import unittest

from senado.resolucao_ceaps import ResolvedorCeaps, chave

PERFIS = [
    {"id": "WEV", "nome": "Weverton", "nome_civil": "Weverton Rocha Marques de Sousa"},
    {"id": "JPP", "nome": "Jean-Paul Prates", "nome_civil": "Jean Paul Terra Prates"},
    {"id": "SAM", "nome": "Dr. Samuel Araújo", "nome_civil": "Samuel Pereira de Araujo"},
    {"id": "ELI", "nome": "Maria Eliza", "nome_civil": "Maria Eliza de Aguiar e Silva"},
    {"id": "PC_GO", "nome": "Pedro Chaves", "nome_civil": "Pedro Pinheiro Chaves"},
    {"id": "PC_MS", "nome": "Pedro Chaves", "nome_civil": "Pedro Chaves dos Santos Filho"},
]
MANDATOS = [
    {"profile_id": "WEV", "vigencia": "[2019-02-01,2027-01-31)"},
    {"profile_id": "PC_GO", "vigencia": "[2025-07-01,2025-10-29)"},
    {"profile_id": "PC_MS", "vigencia": "[2016-05-17,2019-01-31)"},
]
R = ResolvedorCeaps(PERFIS, MANDATOS)


class TestExato(unittest.TestCase):
    def test_hifen_e_titulo_nao_atrapalham(self):
        self.assertEqual(R("JEAN PAUL PRATES", 2020, 5), "JPP")
        self.assertEqual(R("SAMUEL ARAUJO", 2023, 1), "SAM")
        self.assertEqual(chave("Dr. Samuel Araújo"), ("samuel", "araujo"))

    def test_nome_civil_completo(self):
        self.assertEqual(R("MARIA ELIZA DE AGUIAR E SILVA", 2021, 10), "ELI")
        self.assertEqual(R("PEDRO CHAVES DOS SANTOS FILHO", 2018, 3), "PC_MS")

    def test_homonimo_decidido_pela_data_do_fato(self):
        self.assertEqual(R("PEDRO CHAVES", 2025, 8), "PC_GO")
        self.assertEqual(R("PEDRO CHAVES", 2018, 8), "PC_MS")

    def test_homonimo_sem_mandato_no_mes_recusa(self):
        self.assertIsNone(R("PEDRO CHAVES", 2022, 6))


class TestVigencia(unittest.TestCase):
    def test_intervalo_vazio_nao_quebra_nem_cobre(self):
        r = ResolvedorCeaps(PERFIS, MANDATOS + [{"profile_id": "PC_MS", "vigencia": "empty"}])
        self.assertEqual(r("PEDRO CHAVES", 2025, 8), "PC_GO")
        self.assertIsNone(r("PEDRO CHAVES", 2022, 6))


class TestParcial(unittest.TestCase):
    def test_nome_curto_dentro_do_civil_com_mandato(self):
        self.assertEqual(R("WEVERTON ROCHA", 2024, 3), "WEV")

    def test_parcial_sem_mandato_no_mes_recusa(self):
        self.assertIsNone(R("WEVERTON ROCHA", 2018, 3))

    def test_desconhecido_recusa(self):
        self.assertIsNone(R("FULANO DE TAL", 2024, 3))

    def test_um_token_so_nao_basta(self):
        self.assertIsNone(R("PEDRO", 2025, 8))


if __name__ == "__main__":
    unittest.main()
