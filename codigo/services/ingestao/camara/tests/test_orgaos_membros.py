import unittest

from camara.orgaos_membros import membros_do_csv

CAB = ('﻿"uriOrgao";"siglaOrgao";"nomeOrgao";"nomePublicacaoOrgao";"uriDeputado";"nomeDeputado";'
       '"siglaPartido";"siglaUF";"cargo";"dataInicio";"dataFim"')


def _ln(org="2003", dep="204554", cargo="Titular", ini="2023-03-07", fim=""):
    return (f'"https://x/api/v2/orgaos/{org}";"CCJC";"Comissão de Constituição e Justiça";"CCJC";'
            f'"https://x/api/v2/deputados/{dep}";"Fulana";"PSB";"SP";"{cargo}";"{ini}";"{fim}"')


class TestOrgaosMembros(unittest.TestCase):
    def test_extrai_ids_das_uris(self):
        m, d = membros_do_csv(CAB + "\n" + _ln() + "\n")
        self.assertEqual(d, 0)
        self.assertEqual((m[0]["orgao_id_fonte"], m[0]["id_parlamentar_fonte"]), ("2003", "204554"))
        self.assertIsNone(m[0]["data_fim"])

    def test_sem_data_inicio_ou_cargo_e_descartada(self):
        # Recusa: não se inventa período nem cargo.
        m, d = membros_do_csv(CAB + "\n" + _ln(ini="") + "\n" + _ln(cargo="") + "\n")
        self.assertEqual((m, d), ([], 2))

    def test_repetida_nao_duplica_e_periodos_distintos_ficam(self):
        m, _ = membros_do_csv(CAB + "\n" + _ln() + "\n" + _ln() + "\n" + _ln(ini="2025-02-01") + "\n")
        self.assertEqual(len(m), 2)


if __name__ == "__main__":
    unittest.main()
