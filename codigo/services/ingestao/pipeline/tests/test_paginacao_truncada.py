"""Teto de páginas NUNCA trunca em silêncio (achado da reconciliação 2026-12-04).

Proposições da Câmara 2023–2026 perderam até metade dos PLs: a fatia de 60 dias
tinha ~21 mil itens (todos os tipos) e o teto era 100 páginas × 100. O laço
parava no teto e devolvia o que tinha como se fosse tudo. Cada regra abaixo tem
o caso que aceita e o que recusa (Metodologia §5.2).
"""

import unittest
from datetime import date

from camara.proposicoes import SIGLAS_NA_FONTE, coletar_bronze
from camara.votacoes import coletar_bronze_votacoes
from pipeline.coletor import ErroFalha, ErroPaginacaoTruncada, JanelaMovel, exigir_paginacao_completa
from transparencia.emendas import coletar_bronze_emendas


class _Resp:
    def __init__(self, status, corpo):
        self.status = status
        self.corpo = corpo

    def texto(self):
        return str(self.corpo)


class _Paginador:
    """Fonte com `total` páginas encadeadas por `links.next`."""

    def __init__(self, total):
        self.total = total
        self.servidas = 0
        self.params: list[dict | None] = []

    def get(self, url, params=None):
        self.params.append(params)
        self.servidas += 1
        links = ([{"rel": "next", "href": f"https://fonte/p{self.servidas + 1}"}]
                 if self.servidas < self.total else [])
        item = {"id": self.servidas, "siglaTipo": "PL", "numero": 1, "ano": 2025,
                "ementa": "x", "dataApresentacao": "2025-03-01"}
        return _Resp(200, {"dados": [item], "links": links})


class TestHelper(unittest.TestCase):
    def test_sem_proxima_pagina_aceita(self):
        exigir_paginacao_completa(None, "u", 10)  # não levanta

    def test_proxima_pendente_recusa(self):
        with self.assertRaises(ErroPaginacaoTruncada):
            exigir_paginacao_completa("https://fonte/p11", "u", 10)

    def test_e_falha_nao_recuperavel(self):
        # Subclasse de ErroFalha: o orquestrador já trata como falha da área,
        # sem retry cego e sem marcar a rodada como completa.
        self.assertTrue(issubclass(ErroPaginacaoTruncada, ErroFalha))


class TestProposicoes(unittest.TestCase):
    def test_fonte_cabe_no_teto_aceita(self):
        c = _Paginador(3)
        b = coletar_bronze(c, date(2025, 3, 10), JanelaMovel(dias=5), limite_paginas=3)
        self.assertEqual(len(b), 3)

    def test_fonte_maior_que_o_teto_recusa(self):
        c = _Paginador(5)
        with self.assertRaises(ErroPaginacaoTruncada):
            coletar_bronze(c, date(2025, 3, 10), JanelaMovel(dias=5), limite_paginas=3)

    def test_filtra_tipos_na_fonte(self):
        c = _Paginador(1)
        coletar_bronze(c, date(2025, 3, 10), JanelaMovel(dias=5))
        self.assertEqual(c.params[0]["siglaTipo"], "MPV,PDL,PEC,PL,PLP")
        self.assertNotIn("MP", SIGLAS_NA_FONTE)   # a fonte publica MPV, não MP
        self.assertNotIn("REQ", SIGLAS_NA_FONTE)


class TestVotacoes(unittest.TestCase):
    def test_cabe_aceita(self):
        b = coletar_bronze_votacoes(_Paginador(2), data_inicio="2025-03-01",
                                    data_fim="2025-03-10", limite_paginas=2)
        self.assertEqual(len(b), 2)

    def test_excede_recusa(self):
        with self.assertRaises(ErroPaginacaoTruncada):
            coletar_bronze_votacoes(_Paginador(3), data_inicio="2025-03-01",
                                    data_fim="2025-03-10", limite_paginas=2)


class _PaginasNumeradas:
    """API por número de página: acaba na primeira página vazia."""

    def __init__(self, cheias):
        self.cheias = cheias

    def get(self, url, params=None):
        pg = params["pagina"]
        return _Resp(200, [{"codigoEmenda": str(pg)}] if pg <= self.cheias else [])


class TestEmendas(unittest.TestCase):
    def test_pagina_vazia_antes_do_teto_aceita(self):
        b = coletar_bronze_emendas(_PaginasNumeradas(3), 2024, limite_paginas=4)
        self.assertEqual(len(b), 3)

    def test_teto_sem_pagina_vazia_recusa(self):
        with self.assertRaises(ErroPaginacaoTruncada):
            coletar_bronze_emendas(_PaginasNumeradas(9), 2024, limite_paginas=4)


if __name__ == "__main__":
    unittest.main()
