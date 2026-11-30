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
