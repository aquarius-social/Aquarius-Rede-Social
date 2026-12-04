"""Votações a partir de ids do arquivo anual (achado 2026-12-04).

A lista `/votacoes?dataInicio=…` omite dias inteiros na própria fonte; o reparo
parte dos ids do arquivo bulk e busca o DETALHE de cada um. Aceita e recusa
(Metodologia §5.2).
"""

import unittest

from camara.votacoes import rodada_votacoes_por_ids
from contrato.canario import EstadoContrato
from pipeline.coletor import PoliticaRetry
from run_reconciliar import _linha, _valor

BASE = "https://dadosabertos.camara.leg.br/api/v2"
SEM_ESPERA = PoliticaRetry(tentativas_max=1, base_segundos=0.0)


class _Resp:
    def __init__(self, status, corpo):
        self.status = status
        self.corpo = corpo

    def texto(self):
        return str(self.corpo)


class _Fonte:
    def __init__(self, detalhes: dict, votos: dict):
        self.detalhes = detalhes
        self.votos = votos

    def get(self, url, params=None):
        vid = url.split("/votacoes/")[1]
        if vid.endswith("/votos"):
            return _Resp(200, {"dados": self.votos.get(vid[:-6], []), "links": []})
        if vid in self.detalhes:
            return _Resp(200, {"dados": self.detalhes[vid]})
        return _Resp(404, {"erro": "não encontrada"})


def _detalhe(vid, desc="Aprovado. Sim: 2; Não: 0"):
    return {"id": vid, "data": "2021-04-28", "dataHoraRegistro": "2021-04-28T09:20:54",
            "descricao": desc, "aprovacao": 1,
            "proposicoesAfetadas": [{"id": vid.split("-")[0], "siglaTipo": "PEC"}]}


def _voto(dep):
    return {"tipoVoto": "Sim", "deputado_": {"id": dep, "nome": f"D{dep}", "siglaPartido": "X"}}


def _lookup(sistema, ident):
    return f"perfil-{ident}"


class TestPorIds(unittest.TestCase):
    def test_detalhe_existente_vira_prata_com_materia_e_votos(self):
        f = _Fonte({"2262083-159": _detalhe("2262083-159")},
                   {"2262083-159": [_voto(1), _voto(2)]})
        r = rodada_votacoes_por_ids(f, ["2262083-159"], lookup=_lookup, politica=SEM_ESPERA)
        self.assertEqual(r.estado, EstadoContrato.OK)
        self.assertEqual(len(r.votacoes_prata.aprovados), 1)
        v = r.votacoes_prata.aprovados[0]
        self.assertEqual(v["proposicao_id_fonte"], "2262083")   # vínculo do detalhe (§10)
        self.assertEqual(len(r.nominais["2262083-159"].resolvidos), 2)
        self.assertEqual(len(r.detalhes_bronze), 1)              # sem buscar detalhe 2x

    def test_id_sem_detalhe_e_pulado_nao_inventado(self):
        f = _Fonte({"1-1": _detalhe("1-1")}, {})
        r = rodada_votacoes_por_ids(f, ["1-1", "9-9"], lookup=_lookup, politica=SEM_ESPERA)
        ids = [v["id_fonte"] for v in r.votacoes_prata.aprovados]
        self.assertEqual(ids, ["1-1"])

    def test_nenhum_detalhe_e_falha(self):
        r = rodada_votacoes_por_ids(_Fonte({}, {}), ["9-9"], lookup=_lookup, politica=SEM_ESPERA)
        self.assertEqual(r.estado, EstadoContrato.FALHA)
        self.assertIsNone(r.votacoes_prata)


class TestRelatorio(unittest.TestCase):
    def test_valor_aceita_ponto_e_formato_br(self):
        self.assertEqual(_valor("1234.56"), 1234.56)
        self.assertEqual(_valor("1.234,56"), 1234.56)
        self.assertEqual(_valor(""), 0.0)

    def test_marca_ok_so_dentro_da_tolerancia(self):
        self.assertIn("✅", _linha("x", 1000, 1000))
        self.assertIn("🔴", _linha("x", 6543, 3321))     # o buraco de 2025
        self.assertIn("🔴", _linha("x", 9998, 9644))     # votações 2021 (-3,5%)
        self.assertIn("⚠️", _linha("x", 1000, 985))


if __name__ == "__main__":
    unittest.main()
