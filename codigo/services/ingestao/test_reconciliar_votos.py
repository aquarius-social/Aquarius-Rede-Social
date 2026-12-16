"""Reconciliação de votações/votos da Câmara — funções puras (sem rede)."""

import unittest
from collections import Counter

from run_reconciliar import (
    informes_distintos,
    tramitacoes_defasadas,
    renumeradas,
    campos_a_atualizar,
    situacao_da_linha,
    situacoes_a_corrigir,
    biografia_a_preencher,
    candidatos_sem_nascimento,
    pares_partidos,
    comparar_eventos,
    linhas_de_correcao,
    separar_sobras_pela_api,
    eventos_camara_do_arquivo,
    banco_do_arquivo,
    comparar_autorias,
    comparar_discursos,
    comparar_emendas,
    comparar_membros,
    legislatura_conferida_no_ano,
    sem_os_perfis,
    legislaturas_do_ano,
    _norm_ts, classificar_resposta, presentes_do_arquivo, sessoes_plenario_do_arquivo, comparar_votos, download_completo, esperado_senado, contar_votos_arquivo, data_hora_divergente, sobras)


class TestContarVotosArquivo(unittest.TestCase):
    def test_conta_um_por_deputado_e_ignora_linha_repetida(self):
        linhas = [
            {"idVotacao": "1-1", "deputado_id": "10", "voto": "Sim"},
            {"idVotacao": "1-1", "deputado_id": "11", "voto": "Não"},
            {"idVotacao": "1-1", "deputado_id": "10", "voto": "Sim"},   # repetida no arquivo
            {"idVotacao": "2-1", "deputado_id": "10", "voto": "Sim"},
        ]
        self.assertEqual(contar_votos_arquivo(linhas), Counter({"1-1": 2, "2-1": 1}))

    def test_artigo_17_nao_conta_como_voto(self):  # Metodologia §10
        linhas = [{"idVotacao": "1-1", "deputado_id": "10", "voto": "Sim"},
                  {"idVotacao": "1-1", "deputado_id": "204536", "voto": "Artigo 17"}]
        self.assertEqual(contar_votos_arquivo(linhas), Counter({"1-1": 1}))

    def test_recusa_linha_sem_votacao_ou_sem_deputado(self):
        linhas = [{"idVotacao": "", "deputado_id": "10", "voto": "Sim"},
                  {"idVotacao": "1-1", "deputado_id": None, "voto": "Sim"},
                  {"idVotacao": "1-1", "deputado_id": "12", "voto": ""}]  # fonte sem posição
        self.assertEqual(contar_votos_arquivo(linhas), Counter())


class TestCompararVotos(unittest.TestCase):
    def test_classifica_sem_votos_a_menos_a_mais(self):
        fonte = Counter({"a": 500, "b": 500, "c": 500, "d": 500})
        banco = Counter({"b": 498, "c": 501, "d": 500})
        r = comparar_votos(fonte, banco)
        self.assertEqual(r["sem_votos"], [("a", 500, 0)])
        self.assertEqual(r["a_menos"], [("b", 500, 498)])
        self.assertEqual(r["a_mais"], [("c", 500, 501)])

    def test_tudo_igual_nao_aponta_nada(self):
        r = comparar_votos(Counter({"a": 3}), Counter({"a": 3}))
        self.assertEqual(r, {"sem_votos": [], "a_menos": [], "a_mais": []})


class TestSobras(unittest.TestCase):
    def test_lista_so_o_que_o_banco_tem_e_o_arquivo_nao(self):
        self.assertEqual(sobras({"1", "2"}, {"2", "3", "0"}), ["0", "3"])

    def test_banco_contido_no_arquivo_nao_sobra(self):
        self.assertEqual(sobras({"1", "2"}, {"1"}), [])


class TestDataHoraDivergente(unittest.TestCase):
    def test_normaliza_formatos(self):
        self.assertEqual(_norm_ts("2020-11-17 14:11:47+00"), "2020-11-17T14:11:47")
        self.assertEqual(_norm_ts("2019-02-20"), "2019-02-20T00:00:00")

    def test_igual_nao_diverge(self):
        self.assertFalse(data_hora_divergente("2020-02-04 19:39:25+00", "2020-02-04T19:39:25"))

    def test_lancamento_tardio_diverge(self):
        self.assertTrue(data_hora_divergente("2020-11-17 14:11:47+00", "2019-02-20T00:00:00"))

    def test_sem_esperado_nao_aponta(self):
        self.assertFalse(data_hora_divergente("2020-11-17 14:11:47+00", None))


class TestDownloadCompleto(unittest.TestCase):
    def test_tamanho_igual_aceita(self):
        download_completo("1000", 1000)

    def test_cortado_recusa(self):
        with self.assertRaises(IOError):
            download_completo("1000", 120)

    def test_sem_cabecalho_aceita(self):
        download_completo(None, 5)


class TestClassificarResposta(unittest.TestCase):
    def test_404_e_removida(self):
        self.assertEqual(classificar_resposta(404), "removida")

    def test_200_existe(self):
        self.assertEqual(classificar_resposta(200), "existe")

    def test_erro_ou_sem_status_nunca_conclui_remocao(self):
        for st in (500, 503, 429, 403, None):
            self.assertEqual(classificar_resposta(st), "indeterminado")


class TestEsperadoSenado(unittest.TestCase):
    def test_aberta_conta_so_o_que_o_coletor_grava(self):
        p = {"codigoSessaoVotacao": 6097, "votacaoSecreta": "N", "dataSessao": "2020-04-27",
             "votos": [{"siglaVotoParlamentar": "Sim"}, {"siglaVotoParlamentar": "P-OD"},
                       {"siglaVotoParlamentar": "Presidente (art. 51 RISF)"},
                       {"siglaVotoParlamentar": "NA"}, {"siglaVotoParlamentar": "AP"}]}
        self.assertEqual(esperado_senado([p])["6097"],
                         {"secreta": False, "n": 3, "data": "2020-04-27"})

    def test_secreta_recusa_qualquer_voto(self):
        p = {"codigoSessaoVotacao": 5942, "votacaoSecreta": "S", "dataSessao": "2019-02-26",
             "votos": [{"siglaVotoParlamentar": "Votou"}, {"siglaVotoParlamentar": "Sim"}]}
        self.assertEqual(esperado_senado([p])["5942"]["n"], 0)

    def test_sem_codigo_e_ignorada(self):
        self.assertEqual(esperado_senado([{"votacaoSecreta": "N"}]), {})


class TestPresencasArquivo(unittest.TestCase):
    def test_so_sessao_deliberativa_do_plenario(self):
        eventos = [
            {"id": "1", "descricaoTipo": "Sessão Deliberativa", "dataHoraInicio": "2024-03-05T14:00"},
            {"id": "2", "descricaoTipo": "Reunião Deliberativa", "dataHoraInicio": "2024-03-05T10:00"},
            {"id": "3", "descricaoTipo": "Sessão Deliberativa", "dataHoraInicio": "2024-03-06T14:00"},
            {"id": "4", "descricaoTipo": "Sessão Não Deliberativa Solene", "dataHoraInicio": "x"},
        ]
        orgaos = [{"idEvento": "1", "siglaOrgao": "PLEN"}, {"idEvento": "2", "siglaOrgao": "PLEN"},
                  {"idEvento": "3", "siglaOrgao": "CCJC"}, {"idEvento": "4", "siglaOrgao": "PLEN"}]
        self.assertEqual(sessoes_plenario_do_arquivo(eventos, orgaos), {"1": "2024-03-05T14:00"})

    def test_presentes_distintos_e_so_do_recorte(self):
        linhas = [{"idEvento": "1", "idDeputado": "10"}, {"idEvento": "1", "idDeputado": "10"},
                  {"idEvento": "1", "idDeputado": "11"}, {"idEvento": "9", "idDeputado": "10"},
                  {"idEvento": "1", "idDeputado": ""}]
        self.assertEqual(presentes_do_arquivo(linhas, {"1"}), Counter({"1": 2}))


class DiscursosTest(unittest.TestCase):
    def test_ano_de_posse_cobre_duas_legislaturas(self):
        self.assertEqual(legislaturas_do_ano(2019), [55, 56])
        self.assertEqual(legislaturas_do_ano(2023), [56, 57])

    def test_ano_comum_cobre_uma(self):
        self.assertEqual(legislaturas_do_ano(2018), [55])
        self.assertEqual(legislaturas_do_ano(2021), [56])
        self.assertEqual(legislaturas_do_ano(2026), [57])

    def test_faltam_e_sobram_nos_dois_sentidos(self):
        fonte = {"1:a": {}, "1:b": {}}
        banco = {"1:b": {}, "1:c": {}}
        r = comparar_discursos(fonte, banco)
        self.assertEqual((r["faltam"], r["sobram"]), (["1:a"], ["1:c"]))

    def test_link_publicado_depois_e_desatualizado(self):
        fonte = {"x": {"url_texto": "u"}, "y": {"url_texto": "u"}}
        banco = {"x": {"url_texto": None}, "y": {"url_texto": "u"}}
        self.assertEqual(comparar_discursos(fonte, banco)["url_texto"], ["x"])

    def test_fonte_sem_link_nao_conta_como_divergencia(self):
        # A fonte ainda não publicou o inteiro teor: o banco não está atrasado.
        fonte = {"x": {"url_texto": None}}
        banco = {"x": {"url_texto": None}}
        self.assertEqual(comparar_discursos(fonte, banco)["url_texto"], [])

    def test_sem_resposta_da_api_nao_vira_sobra(self):
        banco = {"1:a": {"profile_id": "p1"}, "2:a": {"profile_id": "p2"}}
        r = comparar_discursos({}, sem_os_perfis(banco, {"p1"}))
        self.assertEqual(r["sobram"], ["2:a"])

    def test_sem_falha_tudo_e_conferido(self):
        banco = {"1:a": {"profile_id": "p1"}}
        self.assertEqual(sem_os_perfis(banco, set()), banco)


class AutoriasTest(unittest.TestCase):
    def _a(self, nome, perfil):
        return {"autor_nome": nome, "perfil_id": perfil}

    def test_igual_nao_acusa_nada(self):
        f = {("p", 1): self._a("Fulano", "x"), ("p", 2): self._a("Executivo", None)}
        r = comparar_autorias(f, dict(f))
        self.assertEqual(sum(len(v) for v in r.values()), 0)

    def test_faltam_e_sobram_por_ordem(self):
        r = comparar_autorias({("p", 1): self._a("A", None)}, {("p", 2): self._a("A", None)})
        self.assertEqual((r["faltam"], r["sobram"]), ([("p", 1)], [("p", 2)]))

    def test_parlamentar_sem_ligacao_ao_perfil(self):
        r = comparar_autorias({("p", 1): self._a("A", "x")}, {("p", 1): self._a("A", None)})
        self.assertEqual(r["perfil"], [("p", 1)])

    def test_perfil_errado_e_outro_autor(self):
        r = comparar_autorias({("p", 1): self._a("A", "x")}, {("p", 1): self._a("B", "y")})
        self.assertEqual((r["nome"], r["perfil"]), ([("p", 1)], [("p", 1)]))


class EmendasTest(unittest.TestCase):
    def _e(self, emp=10.0, pago=5.0, perfil=None):
        return {"valor_empenhado": emp, "valor_pago": pago, "autor_profile_id": perfil}

    def test_igual_nao_acusa(self):
        f = {("1", ""): self._e(perfil="x")}
        self.assertEqual(sum(len(v) for v in comparar_emendas(f, dict(f)).values()), 0)

    def test_centavo_de_arredondamento_nao_e_divergencia(self):
        r = comparar_emendas({("1", ""): self._e(emp=10.004)}, {("1", ""): self._e(emp=10.0)})
        self.assertEqual(r["valores"], [])

    def test_pago_atualizado_na_fonte_e_divergencia(self):
        r = comparar_emendas({("1", ""): self._e(pago=8.0)}, {("1", ""): self._e(pago=5.0)})
        self.assertEqual(r["valores"], [("1", "")])

    def test_nulo_no_banco_vale_zero(self):
        b = self._e(); b["valor_pago"] = None
        r = comparar_emendas({("1", ""): self._e(pago=0.0)}, {("1", ""): b})
        self.assertEqual(r["valores"], [])

    def test_autor_so_acusa_quando_a_fonte_resolve(self):
        f = {("1", ""): self._e(perfil=None), ("2", ""): self._e(perfil="x")}
        b = {("1", ""): self._e(perfil="y"), ("2", ""): self._e(perfil=None)}
        self.assertEqual(comparar_emendas(f, b)["autor"], [("2", "")])

    def test_chave_da_linha_distingue_sem_informacao(self):
        r = comparar_emendas({("Sem informação", "a"): self._e()}, {("Sem informação", "b"): self._e()})
        self.assertEqual((r["faltam"], r["sobram"]), ([("Sem informação", "a")], [("Sem informação", "b")]))


class OrgaosTest(unittest.TestCase):
    def test_chave_em_dois_arquivos_conta_mesmo_com_source_url_do_outro(self):
        k = ("537239", "p1", "Titular", "2019-01-09")
        banco = {k: {"source_url": "L56"}}
        self.assertEqual(set(banco_do_arquivo(banco, {k: {}}, "L55")), {k})

    def test_linha_de_outro_arquivo_fora_da_chave_nao_entra(self):
        k = ("1", "p1", "Titular", "2019-01-09")
        sobra = ("2", "p2", "Suplente", "2018-01-01")
        banco = {k: {"source_url": "L56"}, sobra: {"source_url": "L55"}}
        self.assertEqual(set(banco_do_arquivo(banco, {}, "L56")), {k})
        self.assertEqual(set(banco_do_arquivo(banco, {}, "L55")), {sobra})

    def test_cada_legislatura_uma_vez(self):
        anos = {a: legislatura_conferida_no_ano(a) for a in range(2018, 2027)}
        self.assertEqual({a: l for a, l in anos.items() if l}, {2018: 55, 2019: 56, 2023: 57})

    def test_sobra_sem_fim_aparece_como_vigente(self):
        fonte = {("o", "p", "Titular", "2023-03-01"): {"data_fim": None}}
        banco = {("o", "p", "Titular", "2023-02-01"): {"data_fim": None},
                 ("o", "p", "Suplente", "2020-01-01"): {"data_fim": "2021-01-01"}}
        r = comparar_membros(fonte, banco, "2026-12-14")
        self.assertEqual(r["faltam"], [("o", "p", "Titular", "2023-03-01")])
        self.assertEqual(r["sobram_vigentes"], [("o", "p", "Titular", "2023-02-01")])
        self.assertEqual(len(r["sobram"]), 2)

    def test_fonte_encerrou_e_banco_nao(self):
        k = ("o", "p", "Titular", "2023-03-01")
        r = comparar_membros({k: {"data_fim": "2024-05-01"}}, {k: {"data_fim": None}}, "2026-12-14")
        self.assertEqual(r["fim"], [k])

    def test_data_do_banco_com_hora_igual(self):
        k = ("o", "p", "Titular", "2023-03-01")
        r = comparar_membros({k: {"data_fim": "2024-05-01"}}, {k: {"data_fim": "2024-05-01"}}, "2026-12-14")
        self.assertEqual(sum(len(v) for v in r.values()), 0)


if __name__ == "__main__":
    unittest.main()


class EventosTest(unittest.TestCase):
    def test_situacao_velha_e_apontada(self):
        f = {"1": {"situacao": "Encerrada", "data_hora_inicio": "2025-03-01T10:00:00"}}
        b = {"1": {"situacao": "Convocada", "data_hora_inicio": "2025-03-01T10:00:00"}}
        self.assertEqual(comparar_eventos(f, b)["situacao"], ["1"])

    def test_mesma_situacao_e_hora_sem_fuso_nao_acusa(self):
        f = {"1": {"situacao": "Realizada", "data_hora_inicio": "2025-03-27T10:00:00.000"}}
        b = {"1": {"situacao": "Realizada", "data_hora_inicio": "2025-03-27 10:00:00"}}
        cmp = comparar_eventos(f, b)
        self.assertEqual((cmp["situacao"], cmp["horario"], cmp["faltam"], cmp["sobram"]), ([], [], [], []))

    def test_remarcado_e_apontado(self):
        f = {"1": {"situacao": "Agendada", "data_hora_inicio": "2025-03-02T14:00:00"}}
        b = {"1": {"situacao": "Agendada", "data_hora_inicio": "2025-03-01T10:00:00"}}
        self.assertEqual(comparar_eventos(f, b)["horario"], ["1"])

    def test_faltam_e_sobram(self):
        cmp = comparar_eventos({"1": {}, "2": {}}, {"2": {}, "3": {}})
        self.assertEqual((cmp["faltam"], cmp["sobram"]), (["1"], ["3"]))

    def test_arquivo_vira_payload_da_api_com_orgao(self):
        ev = [{"id": "9", "dataHoraInicio": "2025-01-01T10:00", "situacao": "Encerrada",
               "descricao": "x", "descricaoTipo": "Audiência", "localCamara.nome": "Plenário 4"},
              {"id": "", "dataHoraInicio": "2025-01-01T10:00"}]
        evo = [{"idEvento": "9", "idOrgao": "2001", "siglaOrgao": "CCJC"}]
        p = eventos_camara_do_arquivo(ev, evo)
        self.assertEqual(list(p), ["9"])
        self.assertEqual(p["9"]["orgaos"], [{"id": "2001", "sigla": "CCJC"}])
        self.assertEqual(p["9"]["localCamara"], {"nome": "Plenário 4"})

    def test_sobra_so_com_404_da_api(self):
        r = separar_sobras_pela_api(["1", "2", "3"],
                                    {"1": "existe", "2": "removida", "3": "indeterminado"})
        self.assertEqual((r["sobram"], r["so_na_api"], r["sem_resposta"]), (["2"], ["1"], ["3"]))

    def test_teste_de_painel_fica_fora_da_agenda(self):
        ev = [{"id": "1", "dataHoraInicio": "2026-02-02T15:00", "descricaoTipo": "Teste do Painel Eletrônico"},
              {"id": "2", "dataHoraInicio": "2026-02-02T15:00", "descricaoTipo": "Audiência Pública"}]
        self.assertEqual(list(eventos_camara_do_arquivo(ev, [])), ["2"])

    def test_correcao_nao_toca_orgao_nem_link(self):
        l = linhas_de_correcao([{"casa": "camara", "id_fonte": "1", "situacao": "Encerrada (Final)",
                                 "data_hora_inicio": "x", "data_hora_fim": None,
                                 "orgao_nome": None, "url": "u"}], "camara.eventos")[0]
        self.assertNotIn("orgao_nome", l)
        self.assertNotIn("url", l)
        self.assertEqual(l["situacao"], "Encerrada (Final)")


class IdentidadeTest(unittest.TestCase):
    def test_mesmo_nome_civil_e_nascimento_e_par(self):
        dep = {"d1": {"nome_civil": "RODRIGO OTÁVIO SOARES PACHECO", "data_nascimento": "1976-11-03"}}
        sen = {"s1": {"nome_civil": "Rodrigo Otavio Soares Pacheco", "data_nascimento": "1976-11-03"}}
        self.assertEqual(pares_partidos(dep, sen), [("s1", "d1")])

    def test_homonimo_com_outro_nascimento_nao_e_par(self):
        dep = {"d1": {"nome_civil": "Pedro Chaves", "data_nascimento": "1958-08-28"}}
        sen = {"s1": {"nome_civil": "Pedro Chaves", "data_nascimento": "1949-01-01"}}
        self.assertEqual(pares_partidos(dep, sen), [])

    def test_perfil_ja_fundido_nao_e_par(self):
        p = {"x": {"nome_civil": "A B", "data_nascimento": "1970-01-01"}}
        self.assertEqual(pares_partidos(p, p), [])

    def test_csv_so_preenche_o_que_falta(self):
        perfil = {"nome_civil": "Já Gravado", "data_nascimento": None, "naturalidade_uf": None}
        csv_ = {"nomeCivil": "OUTRO", "dataNascimento": "1970-01-01", "ufNascimento": ""}
        self.assertEqual(biografia_a_preencher(perfil, csv_), {"data_nascimento": "1970-01-01"})

    def test_suplente_sem_nascimento_com_nome_completo_igual_e_candidato(self):
        dep = {"d": {"nome_civil": "CÉSAR ANTONIO DE SOUZA", "data_nascimento": "1957-11-08"}}
        sen = {"s": {"nome_civil": "Cesar Antonio de Souza", "data_nascimento": None}}
        self.assertEqual(candidatos_sem_nascimento(dep, sen), [("s", "d")])

    def test_nome_curto_ou_senador_com_nascimento_nao_e_candidato(self):
        dep = {"d": {"nome_civil": "Bebeto Silva", "data_nascimento": "1962-06-09"},
               "e": {"nome_civil": "Ana Maria Souza", "data_nascimento": "1970-01-01"}}
        sen = {"s": {"nome_civil": "Bebeto Silva", "data_nascimento": None},
               "t": {"nome_civil": "Ana Maria Souza", "data_nascimento": "1980-01-01"}}
        self.assertEqual(candidatos_sem_nascimento(dep, sen), [])


class SituacaoProposicaoTest(unittest.TestCase):
    def test_situacao_da_linha_cai_para_a_tramitacao(self):
        self.assertEqual(situacao_da_linha({"ultimoStatus_descricaoSituacao": "Arquivada",
                                            "ultimoStatus_descricaoTramitacao": "X"}), "Arquivada")
        self.assertEqual(situacao_da_linha({"ultimoStatus_descricaoSituacao": " ",
                                            "ultimoStatus_descricaoTramitacao": "Apresentação"}),
                         "Apresentação")
        self.assertIsNone(situacao_da_linha({"ultimoStatus_descricaoSituacao": ""}))

    def test_vazia_e_velha_sao_corrigidas(self):
        cmp = situacoes_a_corrigir({"1": None, "2": "Aguardando Parecer", "3": "Arquivada"},
                                   {"1": "Pronta para Pauta", "2": "Arquivada", "3": "Arquivada"})
        self.assertEqual(cmp, {"vazias": [("1", "Pronta para Pauta")],
                               "velhas": [("2", "Arquivada")]})

    def test_fonte_sem_situacao_nao_apaga_e_id_de_um_lado_so_fica_fora(self):
        cmp = situacoes_a_corrigir({"1": "Aguardando Parecer", "2": None},
                                   {"1": None, "9": "Arquivada"})
        self.assertEqual(cmp, {"vazias": [], "velhas": []})

    def test_campos_a_atualizar_so_o_que_mudou_e_nao_vazio(self):
        atual = {"situacao": "Em tramitação", "tema": "Saúde"}
        self.assertEqual(campos_a_atualizar(atual, {"situacao": "Arquivada", "tema": "Saúde"}),
                         {"situacao": "Arquivada"})
        self.assertEqual(campos_a_atualizar(atual, {"situacao": None, "tema": ""}), {})

    def test_renumerada_e_detectada_pelo_id(self):
        banco = {"2190265": {"tipo": "PL", "numero": 11276, "ano": 2018},
                 "1": {"tipo": "MP", "numero": 5, "ano": 2022}}
        linhas = [{"id": "2190265", "siglaTipo": "PL", "numero": "1818", "ano": "2022"},
                  {"id": "1", "siglaTipo": "MPV", "numero": "5", "ano": "2022"},
                  {"id": "9", "siglaTipo": "PL", "numero": "1", "ano": "2022"}]
        self.assertEqual([r["id"] for r in renumeradas(banco, linhas)], ["2190265"])


class TramitacoesTest(unittest.TestCase):
    def test_informe_repetido_na_fonte_conta_uma_vez(self):
        # 136164: a fonte repete o mesmo informe; banco guarda 1 por sequência.
        ap = [{"sequencia": 1}, {"sequencia": 5}, {"sequencia": 5}, {"sequencia": 5}]
        self.assertEqual(informes_distintos(ap), 2)

    def test_informe_novo_na_fonte_conta(self):
        self.assertEqual(informes_distintos([{"sequencia": i} for i in (1, 2, 3)]), 3)

    def test_defasada_e_sem_nenhuma_acusam(self):
        self.assertEqual(tramitacoes_defasadas({"1": 14, "2": 20, "3": 0}, {"1": 17, "2": 20, "3": 4}),
                         ["1", "3"])

    def test_fonte_sem_sequencia_ou_banco_a_frente_nao_acusam(self):
        self.assertEqual(tramitacoes_defasadas({"1": 5, "2": 30}, {"1": 0, "2": 28, "9": 0}), [])

    def test_materias_atualizadas_do_senado(self):
        from run_tramitacoes_recentes import materias_atualizadas
        corpo = {"ListaMateriasAtualizadas": {"Materias": {"Materia": [
            {"IdentificacaoMateria": {"CodigoMateria": "13531", "IdentificacaoProcesso": "2561158"}},
            {"IdentificacaoMateria": {"CodigoMateria": "9"}},
            {"IdentificacaoMateria": {}}]}}}
        self.assertEqual(materias_atualizadas(corpo), {"13531": "2561158", "9": None})
        um = {"ListaMateriasAtualizadas": {"Materias": {"Materia":
              {"IdentificacaoMateria": {"CodigoMateria": "1", "IdentificacaoProcesso": 2}}}}}
        self.assertEqual(materias_atualizadas(um), {"1": "2"})
        self.assertEqual(materias_atualizadas({}), {})
