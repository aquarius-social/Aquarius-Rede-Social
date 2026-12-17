"""Post de votação por modelo de texto — cada regra com um caso que aceita e um
que recusa (Metodologia §5.2)."""

import unittest

from posts.votacao import (
    GERADOR, eh_votacao_de_merito, montar_post, placar, source_url, turno)

VOT = {"id": "v-1", "casa": "camara", "id_na_fonte": "2119881-454",
       "titulo": "Aprovada, em segundo turno, a Proposta de Emenda à Constituição nº 26, de 2026.",
       "resultado": "aprovada", "synced_at": "2026-12-12T00:00:00Z",
       "data_hora": "2026-12-11T12:55:30Z"}
PROP = {"identificador": "PEC 26/2026", "id_na_fonte": "2119881",
        "ementa": "Altera o art. 1º da Constituição."}


class SelecaoTest(unittest.TestCase):
    def test_texto_principal_vira_post(self):
        for t in ("Aprovado o Substitutivo ao Projeto de Lei nº 6.155, de 2026, adotado pelo relator",
                  "Votação nominal da Proposta de Emenda à Constituição nº 26, de 2026 (2º Turno).",
                  "Votação nominal da Emenda nº 75 (Substitutivo) ao PLP nº 299/2026, nos termos do parecer"):
            self.assertTrue(eh_votacao_de_merito(t), t)

    def test_procedimento_e_destaque_nao_viram_post(self):
        for t in ("Aprovado o Requerimento de Urgência (Art. 155 do RICD). Sim: 318",
                  "Mantido o texto. Sim: 342; Não: 145",
                  "Votação nominal da Emenda nº 40 ao Projeto de Lei Complementar nº 299, de 2026, destacada.",
                  "Votação nominal da Emenda nº 85 à Proposta de Emenda à Constituição nº 18, de 2025",
                  "Votação nominal do Art. 6º do Substitutivo ao Projeto de Lei Complementar nº 299",
                  "Aprovada a Preferência. Sim: 339", "", None):
            self.assertFalse(eh_votacao_de_merito(t), t)


class TurnoTest(unittest.TestCase):
    def test_turno_declarado_no_titulo(self):
        self.assertEqual(turno("Votação nominal da PEC nº 26, de 2026, nos termos do parecer (1º Turno)."), "1º turno")
        self.assertEqual(turno("Aprovada, em segundo turno, a Proposta de Emenda à Constituição nº 26"), "2º turno")
        self.assertEqual(turno("Votação nominal das Emendas, em turno suplementar"), "turno suplementar")

    def test_sem_turno_no_titulo_nao_inventa(self):
        self.assertIsNone(turno("Votação nominal do Projeto de Lei nº 6.155, de 2026"))
        self.assertIsNone(turno(None))


class PlacarTest(unittest.TestCase):
    def test_conta_posicoes_e_ignora_ausencia(self):
        self.assertEqual(placar(["sim", "sim", "nao", "ausente", "obstrucao"]),
                         {"sim": 2, "nao": 1, "abstencao": 0, "obstrucao": 1})


class MontarPostTest(unittest.TestCase):
    def test_post_cita_fonte_e_vai_para_revisao(self):
        out = montar_post(VOT, PROP, [{"perfil_id": "a", "voto": "sim"}], [])["post"]
        self.assertEqual(out["source_url"], "https://dadosabertos.camara.leg.br/api/v2/votacoes/2119881-454")
        self.assertIsNone(out["confianca_ia"])          # modelo de texto: confiança nula
        self.assertEqual(out["status"], "revisao")
        self.assertEqual(out["gerador"], GERADOR)
        self.assertEqual(out["titulo"], "Votação nominal na Câmara · PEC 26/2026 · 2º turno")
        self.assertIn("1 voto sim, 0 votos não", out["corpo"])
        self.assertIn("Ementa: Altera o art. 1º", out["corpo"])
        self.assertNotIn("Ementa da", out["corpo"])

    def test_sem_proposicao_recusa(self):
        with self.assertRaises(ValueError):
            montar_post(VOT, {"identificador": None}, [], [])

    def test_senado_aponta_para_a_materia(self):
        self.assertEqual(source_url("senado", "7128", "170139"),
                         "https://legis.senado.leg.br/dadosabertos/votacao?codigoMateria=170139")

    def test_papeis_autoria_primeiro_e_ausente_fora(self):
        perfis = montar_post(VOT, PROP, [
            {"perfil_id": "a", "voto": "sim"}, {"perfil_id": "b", "voto": "nao"},
            {"perfil_id": "c", "voto": "abstencao"}, {"perfil_id": "d", "voto": "ausente"},
            {"perfil_id": None, "voto": "sim"}],
            [{"perfil_id": "x", "ordem": 2}, {"perfil_id": None, "ordem": 1}])["perfis"]
        self.assertEqual([(p["perfil_id"], p["papel"]) for p in perfis],
                         [("x", "autoria"), ("a", "votou_a_favor"), ("b", "votou_contra"),
                          ("c", "absteve_se")])
        self.assertEqual([p["ordem"] for p in perfis], [0, 1, 2, 3])

    def test_sem_resultado_nao_inventa_linha(self):
        corpo = montar_post({**VOT, "resultado": None}, PROP, [], [])["post"]["corpo"]
        self.assertNotIn("Resultado", corpo)


if __name__ == "__main__":
    unittest.main()
