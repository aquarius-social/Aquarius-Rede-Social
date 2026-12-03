import unittest

from senado.autorias import autorias_do_processo


def _autor(nome="Ana Amélia", ordem=1, cod=4988):
    return {"autor": nome, "ordem": ordem, "codigoParlamentar": cod, "uf": "RS",
            "siglaPartido": "PP", "cargo": "Senadora", "descricaoTipo": "SENADOR"}


class TestAutoriasSenado(unittest.TestCase):
    def test_extrai_de_documento_autoria(self):
        a = autorias_do_processo({"documento": {"autoria": [_autor(), _autor("Paulo Paim", 2, 825)]}})
        self.assertEqual([x["id_autor_fonte"] for x in a], ["4988", "825"])
        self.assertTrue(a[0]["proponente"])
        self.assertFalse(a[1]["proponente"])

    def test_autor_orgao_sem_codigo(self):
        a = autorias_do_processo({"documento": {"autoria": [_autor("Comissão Diretora", 1, None)]}})
        self.assertIsNone(a[0]["id_autor_fonte"])

    def test_sem_autoria_ou_ordem_invalida(self):
        # Recusa: sem documento → vazio; ordem inválida é descartada.
        self.assertEqual(autorias_do_processo({}), [])
        self.assertEqual(autorias_do_processo({"documento": {"autoria": [_autor(ordem="x")]}}), [])

    def test_resposta_em_lista(self):
        self.assertEqual(len(autorias_do_processo([{"documento": {"autoria": [_autor()]}}])), 1)


if __name__ == "__main__":
    unittest.main()
