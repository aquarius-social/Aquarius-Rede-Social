"""Fatiamento do ano no backfill (janelas_do_ano)."""
import unittest
from datetime import date, timedelta

from run_backfill import janelas_do_ano


def _intervalos(ano, fatias):
    return [(fim - timedelta(days=d), fim) for fim, d in janelas_do_ano(ano, fatias)]


class TestJanelasDoAno(unittest.TestCase):
    def test_uma_fatia_preserva_comportamento_historico(self):
        self.assertEqual(janelas_do_ano(2025, 1), [(date(2025, 12, 31), 366)])

    def test_fatias_cobrem_o_ano_sem_buraco_nem_sobreposicao(self):
        for fatias in (2, 3, 4, 6, 12):
            for ano in (2024, 2025):  # bissexto e não bissexto
                iv = _intervalos(ano, fatias)
                self.assertEqual(len(iv), fatias)
                self.assertEqual(iv[0][0], date(ano, 1, 1))
                self.assertEqual(iv[-1][1], date(ano, 12, 31))
                for (_, fim_a), (ini_b, _) in zip(iv, iv[1:]):
                    self.assertEqual(ini_b, fim_a + timedelta(days=1))

    def test_fatia_que_nao_divide_12_e_recusada(self):
        with self.assertRaises(ValueError):
            janelas_do_ano(2025, 5)


if __name__ == "__main__":
    unittest.main()


class TestLegislaturas(unittest.TestCase):
    def test_legislatura_do_ano(self):
        from run_backfill import legislatura_do_ano
        self.assertEqual([legislatura_do_ano(a) for a in (2018, 2019, 2022, 2023, 2026, 2027)],
                         [55, 56, 56, 57, 57, 58])

    def test_ano_de_troca_consulta_a_legislatura_que_encerra(self):
        # janeiro de 2019 vive sob a 55ª (verificado ao vivo, 2026-12-04)
        from run_backfill import legislatura_que_encerra
        self.assertEqual(legislatura_que_encerra(2019), 55)
        self.assertEqual(legislatura_que_encerra(2023), 56)
        self.assertEqual(legislatura_que_encerra(2027), 57)

    def test_ano_comum_nao_consulta_outra(self):
        from run_backfill import legislatura_que_encerra
        for ano in (2018, 2020, 2021, 2022, 2024, 2025, 2026):
            self.assertIsNone(legislatura_que_encerra(ano), ano)
