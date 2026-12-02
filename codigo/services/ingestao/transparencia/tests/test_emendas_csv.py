"""Adaptador do download em massa (CSV) → shape da API de emendas."""
import io
import unittest
import zipfile

from transparencia.emendas import rodada_emendas
from transparencia.emendas_csv import (
    LOCALIDADE_MULTIPLA, ClienteCsvEmendas, _br, itens_por_ano, ler_csv, ler_zip)

CAB = ('"Código da Emenda";"Ano da Emenda";"Tipo de Emenda";"Código do Autor da Emenda";'
       '"Nome do Autor da Emenda";"Número da emenda";"Localidade de aplicação do recurso";'
       '"Nome Função";"Nome Subfunção";"Valor Empenhado";"Valor Liquidado";"Valor Pago";'
       '"Valor Restos A Pagar Inscritos";"Valor Restos A Pagar Cancelados";'
       '"Valor Restos A Pagar Pagos"')


def _linha(cod="202140340001", ano="2021", loc="LONDRINA - PR", emp="1.000,00",
           liq="1.000,00", pago="500,00"):
    return (f'"{cod}";"{ano}";"Emenda Individual";"4034";"LUISA CANZIANI";"0001";'
            f'"{loc}";"Saúde";"Atenção básica";"{emp}";"{liq}";"{pago}";'
            '"0,00";"0,00";"0,00"')


def _itens(*linhas):
    return itens_por_ano(ler_csv(CAB + "\n" + "\n".join(linhas) + "\n"))


class TestAdaptadorCsv(unittest.TestCase):
    def test_formato_br_ida_e_volta(self):
        self.assertEqual(_br(1234567.5), "1.234.567,50")
        self.assertEqual(_br(0), "0,00")

    def test_uma_linha_vira_um_item_no_shape_da_api(self):
        it = _itens(_linha())[2021][0]
        self.assertEqual(it["codigoEmenda"], "202140340001")
        self.assertEqual(it["autor"], "LUISA CANZIANI")
        self.assertEqual(it["valorPago"], "500,00")

    def test_codigo_repetido_soma_por_estagio_e_marca_multiplo(self):
        it = _itens(_linha(loc="A"), _linha(loc="B", emp="2.000,00", liq="0,00",
                                            pago="0,00"))[2021]
        self.assertEqual(len(it), 1)
        self.assertEqual(it[0]["valorEmpenhado"], "3.000,00")  # soma DENTRO do estágio
        self.assertEqual(it[0]["valorPago"], "500,00")         # pago não recebe empenho
        self.assertEqual(it[0]["localidadeDoGasto"], LOCALIDADE_MULTIPLA)

    def test_sem_informacao_cada_linha_vira_uma_emenda_com_chave(self):
        it = _itens(_linha(cod="Sem informação", loc="A"),
                    _linha(cod="Sem informação", loc="B"), _linha())[2021]
        si = [x for x in it if x["codigoEmenda"] == "Sem informação"]
        self.assertEqual(len(si), 2)                     # NÃO agregadas
        self.assertNotEqual(si[0]["chaveFonte"], si[1]["chaveFonte"])
        self.assertTrue(si[0]["chaveFonte"].startswith("2021|"))

    def test_codigo_numerico_tem_chave_vazia(self):
        it = _itens(_linha())[2021]
        self.assertEqual(it[0]["chaveFonte"], "")

    def test_sem_informacao_nao_herda_autor_codigo(self):
        it = _itens(_linha(cod="Sem informação"))
        r = rodada_emendas(ClienteCsvEmendas(it), 2021, canario_validado=True,
                           linha_base=None)
        self.assertIsNone(r.prata.aprovados[0]["autor_codigo"])

    def test_cliente_pagina_e_termina_com_pagina_vazia(self):
        it = _itens(*[_linha(cod=f"2021403400{i:02d}") for i in range(1, 6)])
        cli = ClienteCsvEmendas(it, por_pagina=2)
        r = rodada_emendas(cli, 2021, canario_validado=True, linha_base=None)
        self.assertEqual(len(r.prata.aprovados), 5)
        self.assertEqual(cli.get("u", {"ano": 2021, "pagina": 4}).corpo, [])

    def test_le_do_zip(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("EmendasParlamentares.csv",
                       (CAB + "\n" + _linha() + "\n").encode("latin-1"))
        self.assertEqual(len(ler_zip(buf.getvalue())), 1)


if __name__ == "__main__":
    unittest.main()
