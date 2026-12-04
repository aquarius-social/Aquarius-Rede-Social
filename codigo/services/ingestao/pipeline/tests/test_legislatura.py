"""Calendário legislativo. Aceita e recusa (§5.2)."""

import unittest
from datetime import date

from pipeline.legislatura import anos_abertos, legislatura_vigente


class TestLegislaturaVigente(unittest.TestCase):
    def test_posse_em_primeiro_de_fevereiro(self):
        self.assertEqual(legislatura_vigente(date(2027, 1, 31)), 57)
        self.assertEqual(legislatura_vigente(date(2027, 2, 1)), 58)
        self.assertEqual(legislatura_vigente(date(2019, 1, 31)), 55)
        self.assertEqual(legislatura_vigente(date(2019, 2, 1)), 56)

    def test_janeiro_fora_do_ano_de_troca_nao_muda(self):
        self.assertEqual(legislatura_vigente(date(2025, 1, 10)), 57)
        self.assertEqual(legislatura_vigente(date(2026, 12, 4)), 57)

    def test_antes_da_55a_recusa(self):
        with self.assertRaises(ValueError):
            legislatura_vigente(date(2015, 1, 31))


class TestAnosAbertos(unittest.TestCase):
    def test_inicio_do_ano_inclui_o_anterior(self):
        self.assertEqual(anos_abertos(date(2027, 1, 5)), [2026, 2027])
        self.assertEqual(anos_abertos(date(2027, 3, 31)), [2026, 2027])

    def test_depois_da_carencia_so_o_corrente(self):
        self.assertEqual(anos_abertos(date(2027, 4, 1)), [2027])
        self.assertEqual(anos_abertos(date(2026, 12, 4)), [2026])


if __name__ == "__main__":
    unittest.main()
