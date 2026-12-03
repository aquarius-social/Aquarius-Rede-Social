import unittest

from camara.autorias import autorias_do_csv, transformar_autor_camara

CAB = ('﻿"idProposicao";"uriProposicao";"idDeputadoAutor";"uriAutor";"codTipoAutor";'
       '"tipoAutor";"nomeAutor";"siglaPartidoAutor";"uriPartidoAutor";"siglaUFAutor";'
       '"ordemAssinatura";"proponente"')


def _ln(prop="2345", dep="204554", nome="Tabata Amaral", ordem="1", prop1="1", tipo="Deputado(a)"):
    return (f'"{prop}";"u";"{dep}";"u";"10000";"{tipo}";"{nome}";"PSB";"";"SP";"{ordem}";"{prop1}"')


class TestAutoriasCamara(unittest.TestCase):
    def test_deputado_proponente(self):
        a, desc = autorias_do_csv(CAB + "\n" + _ln() + "\n")
        self.assertEqual(desc, 0)
        self.assertEqual(a[0]["id_autor_fonte"], "204554")
        self.assertTrue(a[0]["proponente"])
        self.assertEqual(a[0]["ordem"], 1)

    def test_autor_nao_deputado_fica_sem_id(self):
        a, _ = autorias_do_csv(CAB + "\n" + _ln(dep="", nome="Poder Executivo", tipo="Órgão do Poder Executivo") + "\n")
        self.assertIsNone(a[0]["id_autor_fonte"])
        self.assertEqual(a[0]["autor_nome"], "Poder Executivo")

    def test_sem_nome_ou_ordem_e_descartado(self):
        # Recusa: não se inventa autor nem posição.
        a, desc = autorias_do_csv(CAB + "\n" + _ln(nome="") + "\n" + _ln(ordem="0") + "\n")
        self.assertEqual(a, [])
        self.assertEqual(desc, 2)

    def test_mesma_proposicao_e_ordem_nao_duplica(self):
        a, _ = autorias_do_csv(CAB + "\n" + _ln() + "\n" + _ln(nome="Outro") + "\n")
        self.assertEqual(len(a), 1)

    def test_coautor_nao_e_proponente(self):
        self.assertFalse(transformar_autor_camara(
            {"idProposicao": "1", "ordemAssinatura": "2", "nomeAutor": "X", "proponente": "0"})["proponente"])


if __name__ == "__main__":
    unittest.main()
