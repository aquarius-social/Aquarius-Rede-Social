"""Testes do adaptador ModeloClaude com um cliente Anthropic FAKE (sem rede/chave).

Cobre o caminho que mais pode derrubar o chat em produção: o par de fall-back
não estar em `allowed_fallback_models` do modelo principal (API devolve 400).
"""
import os
import unittest
from types import SimpleNamespace

from modelo import BETA_FALLBACK, ModeloClaude


class _Erro400(Exception):
    status_code = 400


class _Erro500(Exception):
    status_code = 500


def _resp(texto="ok"):
    return SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="text", text=texto)],
    )


class _Cliente:
    def __init__(self, falhar_com_fallback=None):
        self.chamadas = []
        self._falhar = falhar_com_fallback
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.chamadas.append(kw)
        if "fallbacks" in kw and self._falhar is not None:
            raise self._falhar
        return _resp()


def _conversar(m):
    return m.conversar(system="s", mensagens=[{"role": "user", "content": "x"}],
                       ferramentas=[])


class TestModeloClaude(unittest.TestCase):
    def test_envia_fallback_quando_configurado(self):
        cli = _Cliente()
        m = ModeloClaude(cliente=cli, modelo="m1", fallback="m2")
        self.assertEqual(_conversar(m).texto, "ok")
        self.assertEqual(cli.chamadas[0]["fallbacks"], [{"model": "m2"}])
        self.assertEqual(cli.chamadas[0]["betas"], [BETA_FALLBACK])

    def test_400_no_fallback_degrada_e_nao_repete(self):
        cli = _Cliente(falhar_com_fallback=_Erro400("fallback not allowed"))
        m = ModeloClaude(cliente=cli, modelo="m1", fallback="m2")
        self.assertEqual(_conversar(m).texto, "ok")      # respondeu mesmo assim
        self.assertNotIn("fallbacks", cli.chamadas[1])
        _conversar(m)                                    # próxima: já sem fall-back
        self.assertEqual(len(cli.chamadas), 3)
        self.assertNotIn("fallbacks", cli.chamadas[2])

    def test_erro_que_nao_e_400_sobe(self):
        # Recusa do caso oposto: 5xx não pode ser engolido como "par inválido".
        cli = _Cliente(falhar_com_fallback=_Erro500("boom"))
        m = ModeloClaude(cliente=cli, modelo="m1", fallback="m2")
        with self.assertRaises(_Erro500):
            _conversar(m)

    def test_fallback_vazio_desliga(self):
        cli = _Cliente()
        m = ModeloClaude(cliente=cli, modelo="m1", fallback="")
        _conversar(m)
        self.assertNotIn("fallbacks", cli.chamadas[0])

    def test_modelo_por_env(self):
        os.environ["PROMETEUS_MODELO"] = "m-env"
        try:
            cli = _Cliente()
            m = ModeloClaude(cliente=cli, fallback="")
            _conversar(m)
            self.assertEqual(cli.chamadas[0]["model"], "m-env")
        finally:
            del os.environ["PROMETEUS_MODELO"]


if __name__ == "__main__":
    unittest.main()
