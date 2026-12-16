# Estado atual do Aquarius

Documento de status do projeto — **snapshot completo e detalhado**. É o 2º arquivo a
ler (depois do `CLAUDE.md`). Complementos: `PLANO.md` (roadmap em ondas),
`RELATORIO_DESENVOLVIMENTO.md` (fotografia por camada, também publicada como página),
`MELHORIAS.md` (backlog A–I), `HISTORICO.md` (marcos e números de ingestão).

Atualização: 2026-12-16.

## 🟦 Feed, fase A — posts de votação com revisão editorial — 2026-12-16

Primeiro post real do Feed, **sem IA**: votação nominal de MÉRITO em PLENÁRIO vira post por
modelo de texto (só campos da fonte: título oficial, resultado, votos nominais, ementa).
- **Migration 0064** (`post`, `post_perfil`, `editorial_review`): fonte obrigatória
  (`source_url` https, `synced_at`); **freio no banco** — trigger recusa `publicado` com
  confiança nula ou < 0,65 sem a última decisão `aprovado`; `revisar_post()` e
  `admin_fila_editorial()` só para admin; RLS: app lê só `publicado`. Testada em transação
  desfeita (7 casos aceita/recusa). **Pendente: aplicar após o merge.**
- **Gerador** `posts/votacao.py` + `run_posts_votacoes.py` (passo na ingestão diária,
  `continue-on-error`): seleção por título (30 títulos reais classificados) + órgão `PLEN` na
  API da Câmara; vincula autoria + votos (papéis). Confiança nula → todos vão à fila.
- **Admin › Revisão:** fila real com Aprovar (publica) / Recusar (motivo obrigatório).
- **App › Feed:** posts publicados no topo do "Para Você"; "Seguindo" por perfil vinculado.
- **Lacuna:** 26 de 70 votações nominais da Câmara (180 dias) apontam para proposição
  ANTERIOR a 2018 (ex.: PEC 26/2026 apensada à PEC 287/2016) e ficam sem post — o gerador
  não inventa o vínculo. Correção é de dado: ingerir as proposições de `proposicoesAfetadas`.
- Volume esperado: ~10–20 posts/mês (dezembro: 14 em 90 dias pelos títulos).

## 🟨 Matérias do Senado conferidas; situação das proposições apagada — 2026-12-15

**Matérias do Senado 2018–2026 batem com a fonte**, conferidas por id, identificador e data
de apresentação (hash por ano, banco × `/materia/pesquisa/lista` com PLS/PLC/PDS até 2019):
- 2018–2025: idênticos (891 · 1.955 · 1.323 · 1.146 · 1.364 · 1.741 · 1.444 · 1.683).
- 2026: 1.537 no banco × 1.566 na fonte. As 29 de diferença foram **apresentadas hoje**, depois
  da última rodada — não é lacuna.
- Ementa e tramitação: nenhuma matéria sem. Autoria: 9 sem em 2018 e as 29 novas de hoje.

**Achado grave: a situação das proposições estava sendo apagada.**
- Câmara: **49.538 de 49.733** proposições sem situação (2018–2026), embora o arquivo anual
  traga situação para ~96% delas e o enriquecimento de 04/12 tenha gravado 7.983 só em 2025.
- Senado: 217 matérias de nov–dez/2026 sem situação (a janela da coleta diária).
- **Causa (Senado: comprovada; Câmara: [provável] a mesma):** `salvar_proposicoes` grava a
  LISTA da fonte, que não traz situação, e mandava `situacao: null` no upsert — apagando a que
  o detalhe gravou. O `tema` sobreviveu porque não está no upsert (PostgREST só atualiza as
  colunas enviadas).
- **Correção (este PR):** linha sem situação vai num upsert sem a coluna; os runners de detalhe
  não gravam vazio por cima; a reconciliação mensal confere e atualiza a situação (Câmara pelo
  `ultimoStatus` do arquivo; Senado pelo detalhe, parte nova `senado_proposicoes`), porque
  situação muda com o tempo; a ingestão diária enriquece as proposições novas do ano.
- **Reparo rodado (run 49670283295, 2026-12-16):** situação reposta. Restam sem situação só 9
  proposições da Câmara de 2026 (apresentadas no dia; a fonte ainda não tem situação) e 43 de
  2018 que a Câmara **renumerou** (PL 11276/2018 → PL 1818/2022, mesmo id): o banco guardava o
  número antigo e a conferência do ano novo não as via. Senado: 0 sem situação em todos os anos;
  163 situações de 2026 tinham mudado na fonte e foram atualizadas.
- **Renumeradas (PR 76, rodado):** 43, todas apresentadas em 2018 e renumeradas para 2019–2026;
  número oficial regravado. Restam 9 sem situação (Câmara, apresentadas no dia).

**Tramitações — reconciliadas 2018–2026 (2026-12-16):**
- **Câmara — estava defasada, reparada.** Defasadas/regravadas por ano: 2018 470, 2019 1.455,
  2020 1.212, 2021 871, 2022 558, 2023 901, 2024 920, 2025 1.168, **2026 3.656 de 7.488**.
  Banco: 655.035 → ~690 mil linhas. Amostra pós-reparo contra a API: 35/35 batem (15 de
  2018–2025, 10 de 2023, 10 de 2026).
- Causa: os backfills de tramitação são "uma vez só" (pulam quem já tem) e a coleta diária só
  trazia tramitação de proposição NOVA. `synced_at` não muda no upsert, então não serve de sinal.
- **Senado — já estava certo; o alarme era falso.** O `/processo` repete o mesmo informe
  (PL 2025/2019 = matéria 136164: 227 linhas, 19 informes distintos; um repetido 109×). O banco
  guarda 1 por sequência. Amostra contando distintos: 20/20 batem. Os "132–1.021 por ano" da
  reconciliação eram essas repetições; o "reparo" regravou dado igual. Só 13 linhas duplicadas
  de verdade (12 matérias). PR 78 faz a reconciliação comparar informes distintos.
- Correção permanente: `run_tramitacoes_recentes.py` na ingestão diária (Câmara: `/proposicoes?dataInicio`
  filtra por tramitação; Senado: `/materia/atualizadas`, depreciado — se cair, pula com aviso) e
  partes `tramitacoes`/`senado_tramitacoes` na reconciliação mensal.
- ⚠️ Na 1ª rodada, 2023 pendurou 3h+ (Câmara: timeout de rede; Senado: sem saída). Rerodado só
  2023: 31 min, OK. Se repetir na mensal, investigar chamada ao Senado sem timeout efetivo.

## ✅ Identidade: deputado e senador num perfil só — 2026-12-15 (prevalece sobre os blocos abaixo)

**Problema:** 45 pessoas têm um perfil de deputado e outro de senador, sem ligação. A trajetória
aparece partida ao meio: Rodrigo Pacheco é deputado até 2019 num perfil e senador no outro, e o
mesmo acontece com Gleisi, Aécio, Lindbergh, Tereza Cristina e outros.

**Como os pares foram achados.** Não foi pelo nome, porque há homônimos (Bebeto, Pedro Chaves).
- A chave é **nome civil + data de nascimento**: na Câmara vêm do `deputados.csv` oficial; no
  Senado, do perfil já gravado.
- Isso dá 44 pares idênticos.
- O 45º é José Medeiros: mesmo nascimento, 19/03/1970, e um nome a mais na Câmara ("dos Santos").
  Entra como exceção documentada na 0062.

**O que mudou:**
- **`0062_deputado_senador_um_perfil.sql` — aplicada em 2026-12-15** (registro 20261215194659). Os perfis com as duas casas passaram de 4 para 49; nenhum perfil ficou órfão.
  - Funde os 45 pares. Fica o perfil do mandato que termina mais tarde (27 ficam no de senador);
    em caso de empate, fica o de deputado.
  - Move tudo o que referencia o perfil absorvido, inclusive o `id_externo`. Assim os dois
    códigos apontam para o mesmo perfil e a coleta, que resolve pelo `id_externo`, segue nele.
  - Copia do absorvido a biografia que falta no perfil que fica.
  - Travas: aborta se não forem 45 pares, se um perfil aparecer em dois pares, se o perfil que
    fica já tiver despesa da mesma fonte ou se sobrar referência ao absorvido.
  - Ensaio só de leitura: 0 despesas, votos ou órgãos em duplicidade. Há 2 vínculos de suplente
    no Senado que são cópias exatas (Sergio Souza, Marcondes Gadelha); a cópia do absorvido sai.
  - O slug do perfil absorvido deixa de existir.
- **Coleta** (`persistencia/repositorio.py::atualizacao_de_perfil`):
  - Valor vazio da fonte não apaga mais o que está gravado. Antes, a lista da Câmara, que não
    traz nome civil, apagaria o do Senado.
  - Em perfil das duas casas, cada casa só preenche o que falta e só liga `ativo`. Sem isso, as
    duas cargas trocariam nome, foto e `ativo` a cada rodada.
- **Conferência mensal** (parte `identidade`, só no ano corrente):
  - Completa a biografia dos deputados a partir do `deputados.csv`, só nos campos vazios. Na
    primeira rodada foram 1.252 perfis.
  - Lista pares deputado×senador ainda não fundidos; não funde sozinha.

**Os 60 senadores sem nascimento (conferido em 2026-12-15):**
- O Senado não publica nascimento para eles: são suplentes que nunca assumiram.
- Os 60 perfis são cascas vazias. Estão inativos, sem mandato e sem nenhum dado, e ficam fora de
  `parlamentar_publico`, então não aparecem no app.
- Pelo nome civil completo, 3 batem com deputados, e o estado do mandato confere nos 3: Nestor
  Duarte (BA), Pedro Tonelli (PR) e Cesar Souza (SC).
- Só Cesar Souza tem perfil de deputado no banco. A **0063** passa o código do Senado dele para
  esse perfil, para que, se ele assumir a cadeira, os dados não caiam numa casca. **Aplicada em
  2026-12-15:** um perfil só, casca apagada; 50 perfis com as duas casas, 0 órfãos.
- A conferência mensal `identidade` agora lista à parte o senador sem nascimento que tem o mesmo
  nome civil completo de um deputado (3+ nomes), para conferir à mão; nunca funde sozinha.

## ✅ Eventos (agenda) fecham com a fonte — 2026-12-15 (prevalece sobre os blocos abaixo)

Conferência nova em `run_reconciliar.py` (partes `eventos`, `senado_eventos`), com reparo
mensal sempre ligado (`AQUARIUS_RECONC_REPARAR_EVENTOS=1`). É só upsert: evento que já existe
recebe apenas situação e horário, porque o CSV não traz nome do órgão nem link do registro.

| Recorte | Fonte | Banco |
|---|---|---|
| Câmara 2018–2025 (`eventos-{ano}.csv` + `eventosOrgaos`) | exato todos os anos | — |
| Câmara 2026 | 1.981 | 1.980 + 1 inserido = exato (as 21 sobras saíram com a **0061**) |
| Senado 2018–2026 (`/comissao/agenda/mes/{AAAAMM}`) | exato | — |

**Achados:**
- **Situação velha.** A coleta diária só relê uma janela curta, então evento encerrado depois
  ficou "Encerrada" em vez de "Encerrada (Final)". Foram corrigidos 40 em 2019, 5 em 2025 e 24
  em 2026. No Senado 2026, 4 estavam "Agendada" e já tinham sido realizados, não realizados ou
  reabertos.
- **Faltavam 3 eventos** (77222, 83068 e Senado 15120); foram inseridos.
- **"Teste do Painel Eletrônico"** (órgão TESTECOM, ~75/ano) está no arquivo anual, mas não é
  evento legislativo, e a coleta pela API nunca o trouxe. Fica fora da conferência
  (`TIPOS_FORA_DA_AGENDA`).
- **O arquivo anual omite eventos que a API publica** (Secretaria da Mulher, "EVENTOS"…): 17 a
  184 por ano. Por isso só conta como sobra o que a API responde com 404.
- **Às vezes o arquivo é mais novo que a API.** Exemplo: o 82148 aparece "Convocada" na API e
  "Encerrada (Final)" com o horário real no arquivo. Vale o arquivo.
- **21 eventos de 2026 que a Câmara apagou** (404 na API e fora do arquivo) seguiam como
  "Convocada"/"Agendada"; um deles é uma sessão solene marcada para 16/12. A **0061** apaga
  esses 21, com trava de contagem. **Aplicada em 2026-12-15; restam 0.**
- **Rede:** os jobs do GitHub levaram timeout de conexão na Câmara e no Senado entre ~14h10 e
  15h20 UTC de 2026-12-15, enquanto as duas fontes respondiam normalmente fora do GitHub.
  Reexecutar o job resolve.

## ✅ Órgãos e lideranças fecham com a fonte — 2026-12-14 (prevalece sobre os blocos abaixo)

Conferência nova em `run_reconciliar.py` (partes `orgaos`, `senado_orgaos`, `liderancas`),
com reparo mensal sempre ligado (`AQUARIUS_RECONC_REPARAR_ORGAOS=1`).

| Recorte | Fonte | Banco | Situação |
|---|---|---|---|
| Câmara L55 (`orgaosDeputados-L55.csv`) | 17.806 | 17.806 | exato |
| Câmara L56 | 14.517 | 14.517 | exato |
| Câmara L57 | 13.418 | 13.418 | exato |
| Senado (`/senador/{cod}/comissoes`) | 15.930 | 15.930 | exato; 8 datas de fim corrigidas |
| Lideranças (Câmara+Senado+CN) | 292 | 292 | exato; 25 religadas ao perfil certo |

**Achados e correções:**
- **Faltavam 184 participações da Câmara** (131 em L55, 53 em L56). Foram regravadas.
- **Bug da própria conferência:** a mesma participação (órgão, deputado, cargo, início) aparece em
  dois arquivos de legislatura. São 133 entre L55 e L56, 53 entre L56 e L57 e 1 entre L55 e L57, com
  data de fim idêntica. Filtrar o banco por `source_url` fazia o reparo de um arquivo "tirar" a linha
  do outro. Agora a conta é feita pela chave (`banco_do_arquivo`).
- **Lideranças de senador ex-deputado** (Paulo Paim, Magno Malta, Plínio Valério…) eram resolvidas pelo
  `codigoDeputado` antigo, que não tem perfil, e ficavam sem perfil. A casa da liderança agora
  define a ordem dos ids (`senado/liderancas.py::resolver_perfil`).
- **Sem perfil, ainda:**
  - José Medeiros (`codigoParlamentar` 6174): 2 lideranças, CD e CN.
  - 2 linhas dos arquivos L55/L56: Cláudio Diaz (141057) e Antônio Roberto (141390). São
    ex-deputados das legislaturas 53/54, sem mandato em 2018–2026. A exclusão é correta.
- **Emenda 0060 retirada:** a emenda 202671280011 voltou à fonte em 2026-12-14 (ver bloco de emendas).

**Débito aberto (identidade):** cerca de 40 pessoas têm um perfil de deputado e outro de senador
separados (Aécio Neves, Gleisi Hoffmann, Rodrigo Pacheco, José Medeiros 204472 × sen-5112…). Há
homônimos (Bebeto, Pedro Chaves), por isso não dá para fundir por nome. Isso fica para uma frente de
identidade própria.

## ✅ Emendas fecham com a fonte — 2026-12-09 (prevalece sobre os blocos abaixo)

Download em massa do Portal da Transparência × `emenda`: chave (código, linha), soma e
valor de cada estágio, autor ligado. 2018–2026 idênticos à fonte, no centavo.

**Atualização 2026-12-14 — a fonte OSCILA; não remover emenda por ausência numa versão.**
202671280011 (Bancada de Tocantins, R$ 18,4 mi) faltava no arquivo de 12-07 e VOLTOU
no de 12-14 com o mesmo valor; 4 das 14 emendas que a **0036** tirou (mesmo raciocínio:
"sumiu do arquivo = empenho anulado") também voltaram (202620830002, 202628550011,
202637580009, 202643300017). A 0060 proposta foi **retirada sem aplicar**. As 4 voltam
pelo reparo (upsert do arquivo); o payload delas continua na `quarentena`. Regra daqui
em diante: sobra de emenda só é listada pela reconciliação, nunca apagada; remoção só
depois de ausente em várias versões seguidas e com aprovação.

- O banco estava uma versão atrás: a recarga semanal (quarta 09:17 UTC) disparou com
  ~15 h de ATRASO (2026-12-10 00:08 UTC; na medição de 12-09 ainda não tinha rodado —
  o GitHub atrasa agendamentos). Reparo: 694 emendas regravadas (20 novas, restos a
  pagar atualizados). A rodada mensal agora repara emendas sempre
  (`AQUARIUS_RECONC_REPARAR_EMENDAS=1`) como rede de segurança.
- 14 emendas (R$ 30,8 mi, 2020 e 2023) de 3 comissões do SENADO (códigos de autor
  5029, 5035, 5039) sem perfil de órgão — não atribuem dinheiro a pessoa errada.

**Ainda não reconciliados contra a fonte:** eventos (fora do Plenário),
órgãos/lideranças.

## ✅ Autorias fecham com a fonte — 2026-12-09 (prevalece sobre os blocos abaixo)

Chave (proposição, ordem de assinatura), conferindo também o NOME do autor e o PERFIL
ligado contra o id do autor na fonte. Câmara × `proposicoesAutores-{ano}.csv`; Senado ×
`/materia` → `/processo/{id}` por matéria. 2018–2026: Câmara exata em todos os anos
(1 faltante em 2023); Senado com 17 matérias sem autor (carga que falhou e nunca foi
refeita — o runner pula quem já tem autoria, e não repete quem não tem) e 8 autorias
de 2022 ligadas a perfil-sombra. Reparo: 26 autorias. A rodada mensal agora repara
autorias sempre (`AQUARIUS_RECONC_REPARAR_AUTORIAS=1`, upsert; sobras só listadas).

**Perfis-sombra do Senado (migration 0059, APLICADA em 2026-12-09):** 7 perfis
`*-sen-{código}` sem nenhum id_externo — o código pertence a outro perfil (o
verdadeiro). Dois têm dados (Fabio Garcia 5740 e Eduardo Velloso 5902: CEAPS, votos,
presenças, discursos de 2022) e aparecem como um SEGUNDO parlamentar; cinco vazios. A
0059 move tudo para o verdadeiro (sem duplicar — conferido) e apaga os 7.

**Ainda não reconciliados contra a fonte (antes das emendas):** eventos (fora do
Plenário), órgãos/lideranças, emendas.

## ✅ Discursos fecham com a fonte — 2026-12-09 (prevalece sobre os blocos abaixo)

Não há arquivo anual de discursos: a referência é a API por parlamentar, de TODOS os
que exerceram nas legislaturas do ano (+ quem já tem discurso no banco — a lista por
legislatura do Senado omite gente, ex.: José Medeiros, 5112). Re-medição final
2018–2026: Câmara e Senado idênticos à fonte em todos os anos (Câmara 2018 13.141 ·
2019 20.114 · 2020 14.290 · 2021 20.791 · 2022 13.196 · 2023 15.874 · 2024 11.805 ·
2025 16.751 · 2026 8.999; Senado 2.217 · 3.065 · 1.387 · 4.600 · 4.242 · 4.639 · 4.420 ·
3.622 · 2.219).

- **Furo de 2018 (−45%)**: a coleta só percorre quem está em exercício; discurso de
  deputado que não voltou na legislatura seguinte nunca entrou. Reparo: 6.024 em 2018,
  ~1.400 em 2019/2023, 4.582 em 2026 (atraso da coleta diária + quem saiu).
- **Discurso provisório**: a Câmara publica uma entrada sem sumário e depois corrige o
  horário ou a retira; como a identidade é `deputado:dataHoraInicio`, ficava um
  fantasma vazio ao lado do definitivo. 6 removidos (migration 0058, aprovada).
  A rodada mensal só LISTA sobras — não apaga.
- **Link do inteiro teor ausente** (796 em 2025, 3.443 em 2026): a própria API devolve
  `urlTexto` vazio; não é atraso nosso. O link que a fonte publica depois é regravado.
- Rodada mensal agora repara discursos sempre (`AQUARIUS_RECONC_REPARAR_DISCURSOS=1`);
  parlamentar sem resposta da API (503) fica fora da conta de sobras.

**Ainda não reconciliados contra a fonte (antes das autorias):** eventos (fora do
Plenário), órgãos/lideranças, emendas, autorias do Senado.

## ✅ Sessões e presenças fecham com a fonte — 2026-12-09 (prevalece sobre os blocos abaixo)

**Câmara 2018–2026**: sessões deliberativas do Plenário e presentes idênticos a
`eventos-{ano}.csv` + `eventosPresencaDeputados-{ano}.csv` (re-medição final: 2018 55.215 ·
2019 74.142 · 2020 59.147 · 2021 67.746 · 2022 47.718 · 2023 52.857 · 2024 40.592 ·
2025 56.649 · 2026 43.885). Causa do furo: o coletor pulava sessão que já tinha presença,
então registro tardio da fonte nunca entrava (ex.: 85597 com 315 de 495). O reparo
reescreveu 80.095 presenças; a rodada mensal agora relê presenças sempre
(`AQUARIUS_RECONC_REPARAR_PRESENCAS=1`). 61 sessões não têm lista em lugar nenhum da fonte
(canceladas/encerradas sem lista) e ficam fora do denominador. Sobra única: 85690 (sessão
do dia, "Convocada", ainda fora do arquivo anual).

**Senado**: presença derivada do comparecimento nas votações nominais — bate com a API.

**Migration 0057** (escrita, aplicar junto do merge): `presenca_publica` citava
`camara.presenca` + URL da Câmara também nas linhas do Senado; passa a citar a fonte de
cada casa.

**Ainda não reconciliados contra a fonte (antes dos discursos):** discursos, eventos (fora do Plenário),
órgãos/lideranças, emendas, autorias do Senado.

## ✅ Votações e votos fecham com a fonte — 2026-12-09 (prevalece sobre os blocos abaixo)

**Câmara 2018–2026** (PR #63, migration 0056): votações e votos nominais idênticos aos
arquivos anuais `votacoes-{ano}.csv` / `votacoesVotos-{ano}.csv`, exceto 2 casos da fonte
em 2019 (2210103-8 sem descrição → portão recusa; 1 voto de "Hélio Costa (PFL)", sem
perfil). Corrigido: **data do fato** em vez do lançamento (2.114 votações estavam na data
em que Mesa/CMO/comissões lançaram o voto, semanas ou anos depois — princípio 6);
**verificação de votação** era lida como simbólica e mandava os votos à quarentena (50 em
2021); 139 votações que a Câmara apagou (404, fora dos arquivos, sem voto) removidas pela
0056. "Artigo 17" (presidência) e voto vazio não contam, por regra. Atenção: a fonte
encolhe de um dia para o outro — a rodada mensal aponta, não apaga.

**Senado 2018–2026**: as 1.273 votações e os votos batem com a API `/votacao` (não há
arquivo anual). Siglas que o coletor descartava em silêncio: `P-OD` (obstrução
declarada), `LAP` e `MERC` (ausência) — 11 votos repostos; `NA` ("Dispositivo não
citado") segue fora.

**Reconciliação mensal** (`reconciliacao.yml`) agora cobre também `votos` (Câmara) e
`senado_votacoes`, e recusa download truncado (Content-Length).

**Ainda não reconciliados contra a fonte (em 12-09, antes das presenças):** sessões e presenças, discursos, eventos,
órgãos/lideranças, emendas, autorias do Senado.

## ✅ Proposições renumeradas e recoleta do Senado — 2026-12-07 (prevalece sobre os blocos abaixo)

**Câmara — PLs renumerados (PRs #59/#60, 0055).** O coletor buscava por janela de
`dataApresentacao` desde 2018, então proposição numerada em ≥2018 mas apresentada antes
nunca entrava. A reconciliação mensal (`run_reconciliar.py` + `reconciliacao.yml`) agora
compara por id com `proposicoes-{ano}.csv` e repõe as faltantes (sempre ligado:
`AQUARIUS_RECONC_REPARAR_PROPOSICOES=1`), preenchendo tema/teor/situação do próprio
arquivo. 195 inseridas (2018 8, 2019 97, 2020 12, 2021 11, 2022 37, 2023 12, 2024 6,
2025 8, 2026 4), todas com autoria e tramitação. 0055 troca `proposicao_tema_idx` por
índice em `md5(tema)` (tema longo estourava o limite de 2704 bytes do btree).

**Senado — recoleta forçada 2018–2026 (PR #61).** Regravou da fonte tudo o que esteve
exposto a escrita (achado de 0044): lista → detalhe forçado (`forcar=true`) → tramitações
forçadas, 0 falhas em todos os jobs. Resultado: 13.028 matérias, **0 sem situação**
(antes: 2018 877/877, 2026 216), 100% com tramitação (204.650 linhas, +~6,7 mil eventos
novos), 25 sem tema (fonte sem indexação). Causa da situação nula: `/materia/situacaoatual`
(desativado oficialmente em 2026-02-01) devolve só o local para matéria arquivada; o
runner agora cai para `/processo/{idProcesso}` (`situacao_do_processo`). Modo
`forcar` nos workflows de detalhe e tramitações do Senado.
⚠️ Dívida: se o Senado desligar de fato o `situacaoatual`, migrar o detalhe inteiro para
o `/processo`.

## ✅ Despesas e CEAPS fecham com a fonte — 2026-12-06 (prevalece sobre os blocos de 12-04)

**Câmara 2019–2025 = arquivo anual + linhas de deputados ausentes do arquivo, exato** (2019,
2020, 2022, 2024, 2025 ao centavo; 2021 +R$ 6,6 mil e 2023 +R$ 29 em ~R$ 210–250 mi/ano,
efeito das cópias idênticas que o arquivo repete). Três causas corrigidas:
1. **Vários lançamentos por documento** (original + estorno, estorno de estorno): a chave
   (perfil, documento, parcela) guardava só o último — −R$ 4 mi/ano em 2024–25. Coluna
   `despesa.variante` (0050/0051): `''` se único, impressão do conteúdo se vários (PR #54).
2. **Mesmo documento em dois anos**: sem o ano na chave, o ano gravado por último tomava a
   linha do outro (2023 −1.481 linhas, −R$ 1,9 mi). Chave agora
   `(perfil, ano, cod_documento, parcela, variante)` — 0052/0053, PR #56.
3. **Perfis-sombra** (42, criados por slug nome+id quando a fonte muda o nome): causa
   fechada no PR #52 (upsert por `id_externo` antes do slug); 0049 apagou 36.448 despesas
   que tinham cópia exata no perfil verdadeiro (R$ 48,9 mi). **0054 (2026-12-07) fundiu
   os 42 no verdadeiro e os apagou:** despesas restantes apagadas (14.932, R$ 13,35 mi — o
   verdadeiro já tinha o arquivo daqueles meses); movidos 25.382 votos, 5.883 presenças,
   2.054 discursos, 955 autorias, 760 emendas, 534 órgãos, 61 vínculos, 12 id_externo;
   descartados os que o verdadeiro já tinha (116 votos, 168 órgãos, 102 vínculos).
   Conferido: 0 sombras, 0 vínculos sobrepostos nos 39 deputados.
Podadas 37.803 linhas obsoletas (2019–2025), depois a recarga com a chave de ano: 0 obsoletas.
2018 e 2026 recarregados com a chave nova (ensaio) em 2026-12-06.

**CEAPS (Senado):** resolução por nome + mandato na data (`senado/resolucao_ceaps.py`,
PR #50/#51). Depois do reparo: 2018–2022 exatos; 2023–2026 +3 a +13 linhas (lançamentos que
saíram da fonte). 0 recusadas, 0 senadores sem perfil. Relatório relê o banco após o
reparo (PR #55).

**Pendente:**
- ~~Resíduo de PLs 2018–2022; recoleta do Senado~~ — feitos em 2026-12-07 (bloco acima).
- Ações do usuário: revogar PAT, girar a service key do Supabase, deploy Prometeus.


## 🔴 Reconciliação de contagens 2026-12-04 — prevalece sobre tudo abaixo

Conferência banco × fonte oficial, 2018–2026, depois de fechar o buraco de escrita (0044).

**Achado principal (bug nosso, não ataque):** proposições da Câmara faltando, cada vez
mais a partir de 2023. PLs: 2023 4.788/5.487, 2024 3.754/4.444, **2025 3.321/6.543**,
2026 4.920/5.547. PDLs: 2025 485/1.147. Causa: `/proposicoes` devolvia TODOS os tipos
(21.363 numa fatia de 60 dias), o teto era 100 páginas × 100 e o laço **truncava em
silêncio**. Padrão: meses inteiros batendo exatamente (fev/mar/jul de 2025), outros
cortados no fim da fatia (abr 364/652, jun 27/429), e dez/2025 zerado.
- Correção: `siglaTipo=MPV,PDL,PEC,PL,PLP` vai na própria requisição (a fatia cai para
  ~1.400 itens). E `exigir_paginacao_completa` em **todos** os 11 coletores paginados:
  teto atingido com página seguinte pendente → `ErroPaginacaoTruncada` (subclasse de
  `ErroFalha`), nunca truncar. 407 testes OK (+10).
- Ação: re-backfill das proposições Câmara 2018–2026; depois autorias/detalhe/tramitações
  das que entrarem.

**Resultado do re-backfill (PR #38):** ~5.900 proposições repostas. 2023–2026 batem com a
fonte (2025 PL 6.535/6.543, PDL 1.147/1.147). Resíduo de 8–97 PLs/ano em 2018–2022 (<2%),
que o re-backfill não mudou — outra causa, a investigar.

**Votações Câmara — causa achada:** a LISTA `/votacoes?dataInicio=…` da Câmara omite
DIAS INTEIROS na própria fonte (28/04/2021: lista devolve 0, arquivo anual tem 197, e o
detalhe `/votacoes/{id}` de cada uma responde). Recoletar pela lista não repõe. Correção:
`rodada_votacoes_por_ids` (parte dos ids do arquivo bulk) + `run_reconciliar.py` +
workflow `reconciliacao.yml` (confere proposições, votações, despesas Câmara e CEAPS por
ano; `reparar` repõe votações; mensal no dia 1, só conferência). Migration `0045`:
`reconciliacao_despesa(source, ano)` (só service_role). Roda na Action porque
`www.camara.leg.br`/`www.senado.gov.br` são bloqueados no ambiente de dev.

**🔴 Despesas Câmara — gasto por deputado ERRADO no app (achado 2026-12-04):** a fonte
publica `codDocumento=0` para MUITAS linhas distintas — passagens aéreas SIGEPA (com
estornos), ramal, Correios. Virava NULL: (1) o dedup do lote colapsava todas numa só por
deputado-ano → 2018: −34 mil linhas (−11,8%), −2,4% em R$; (2) NULL nunca colide no índice
único → cada coleta diária gravava MAIS uma cópia → 2026: 4.494 linhas nulas, R$ 6,45 mi,
até 9 cópias da mesma passagem. Correção: `codigo_sintetico` (negativo, estável, sha256 do
conteúdo com valor COM sinal). Ação: `backfill-despesas.yml` 2018–2026; DEPOIS, migration
de limpeza apaga as linhas `camara.despesas` com `cod_documento` NULL (obsoletas). Até a
limpeza, 2025/2026 ficam ainda mais inflados (linhas novas + cópias velhas).
**🔴🔴 Despesas Câmara — API com SINAL INVERTIDO; 2018/2019 CORROMPIDOS (2026-12-04 noite):**
a API `/deputados/{id}/despesas` passou a publicar a MAIORIA das linhas com líquido negativo
(documento +X, líquido −X; ex. deputado 178929/2018: 1.707 de 1.931). Lido como "débito
interno", o PR #41 + migration 0046 passaram a aceitar → o backfill sobrescreveu 2018 (inteiro)
e 2019 (maior parte) com negativos: líquido 2018 = −R$ 101,5 mi, 2019 = −R$ 78,0 mi. 2020+
intactos. Backfill CANCELADO; 0047 volta a identidade estrita no banco (NOT VALID). Prova de
que é a API: Σ(documento − glosa) 2018 no banco = R$ 215,19 mi ≈ arquivo anual R$ 215,20 mi.
**Correção:** despesas da Câmara passam a vir do ARQUIVO ANUAL (`camara/despesas_arquivo.py`,
`run_despesas_arquivo.py`, `backfill-despesas.yml` com `podar`), inclusive na coleta semanal;
a API sai de despesas. Resolve também janeiro do ano de troca e documento 0. Ação: carga
2018–2026 (ensaio) → conferir → carga com `podar=true` (aprovação).

**CEAPS (Senado):** sem esse bug (0 nulos), mas −2,4% vs arquivo — provável senador não
resolvido por nome (pulado por desenho). A investigar.

**Buraco de escrita (0044) — exposição:** só 10 views eram auto-atualizáveis, sobre 7
tabelas: `proposicao, tramitacao, evento, emenda, orgao_membro, lideranca, profiles`.
Votação, voto, despesa, presença, discurso **nunca** estiveram graváveis. Nas 7 expostas:
nenhuma linha com `source` desconhecido nem `synced_at` nulo → nenhum sinal de INSERT
plantado. UPDATE de valor não deixa rastro (sem `audit_log`); a recoleta por upsert
sobrescreve — proposições (agora), emendas/eventos/órgãos/lideranças já recolhidos
em 12-02/03. Falta recolher matérias e tramitações do Senado para cobrir 100%.

**Virada para a 58ª legislatura (2027-02-01, confirmada em `/legislaturas/58`):** a
ingestão diária tinha "57" fixo — roster do Senado, fallback de despesas, comissões
(`AQUARIUS_ORGAOS_LEGISLATURAS: '57'`) e o selo do app. Agora tudo sai de
`pipeline/legislatura.py` (`legislatura_vigente`, troca em 1º/fev). E em jan–mar o
ano anterior continua aberto (`anos_abertos`): despesas da Câmara, CEAPS e autoria
recarregam também o ano que acabou — antes, em janeiro, o rabo de dezembro se perdia.

## 🟢 Atualização 2026-12-03

### Onde estamos
- **App e admin no ar** (Vercel, vínculo Git refeito para `aquarius-social`; deploy automático a
  cada push no `main`). O app em produção já tem o chat do Prometeus (mostra aviso até o serviço subir).
- **Prometeus pronto para deploy, NÃO publicado.** `codigo/services/prometeus/deploy.sh` roda no
  **Cloud Shell** (2 comandos; pede a chave da Anthropic com `read -s` → Secret Manager). Fall-back
  degrada em vez de derrubar o chat se a API recusar o par Sonnet 5 → Opus 4.8. Testes: 37 OK.
- **Base 2018–2026 reconciliada com as fontes oficiais** (detalhe abaixo). Ingestão: **379** testes OK.

### Feito em 2026-12-02/03
- **Matérias do Senado 2018: 21 → 891.** Antes de 2019 o Senado usava PLS/PLC/PDS (mapeadas a PL/PL/PDL;
  o identificador preserva a sigla oficial). Limitação: a fonte não marca PLS complementar. Tramitações
  das 891 também carregadas.
- **Votações da Câmara → MPs** (migration `0033`): o id da votação é `{id do objeto}-{seq}`; quando o
  prefixo é proposição existente no banco, concordou com a ligação oficial em 20.807/20.807. **5.800
  votações ligadas (1.985 a MPs).** Tramitações das **545 MPs** completas (17.179 registros).
- **Emendas — o maior buraco da auditoria (~R$ 90 bi faltando):**
  - Causa: a regra de portão "restos pago+cancelado ≤ inscrito" é falsa nesta fonte (inscrição e
    pagamento em exercícios distintos) e mandava emendas reais à quarentena. **Retirada.**
  - Nenhum workflow tinha a chave da API da Transparência — emendas só vinham do PC do dev. Agora entram
    pelo **download em massa oficial, sem chave** (`transparencia/emendas_csv.py`; validado contra a API
    em 2021: 100% iguais).
  - **`0034`**: chave única `(codigo_emenda, chave_fonte)` → as **640 linhas "Sem informação"**
    (2018–2020, ~R$ 4 bi) entram uma a uma; `inconsistencia_fonte` → incoerência de estágio publicada
    pela fonte entra **marcada** (8 emendas), não some.
  - **`0035`**: remove os 2 agregados antigos (evita contagem dupla) + autoria do Relator-Geral (regra
    0027/0030). Emendas de **bancada "Sem informação" ficam sem dono** (a fonte não diz qual) — no resíduo.
  - **`0036`**: 14 emendas de 2026 que **saíram da fonte** (R$ 8,04 mi; empenho provavelmente anulado) →
    preservadas na `quarentena`, fora do total. Fonte cadastrada em `registro_fonte` (estava vazio).
  - **Conciliação**: todos os anos bateram **R$ 0,00 nos 6 estágios** contra o arquivo vigente. O Portal
    republicou em 02/12 23:43; 2021/2024 já na versão nova, os outros 7 anos em recarga (run
    47131286223) — conferir.
  - **Recarga semanal automática** das emendas (qua 09:17 UTC, os 9 anos).
- **Ingestão diária leve de verdade**: janela de 7 dias (era 30; votações da Câmara caem de ~36 para
  ~5 min) e sem regravar o CEAPS anual; a semanal completa segue com 30 dias. **Keepalive** nos workflows
  agendados (o GitHub os desativa após 60 dias sem commit — foi o que parou a ingestão em 25/nov).
- **Retry de HTTP 520–524** do Cloudflare (derrubava anos inteiros de backfill sem re-tentativa).

### Feito em 2026-12-03 (tarde) — perfil e partido sem placeholder
- **App lendo o banco em todas as abas do perfil e do partido** (PRs #31–#34): votações, presença
  (mensal), alinhamento, discursos, proposições, órgãos, agenda; partido: coesão, presença da bancada,
  proposições, lideranças. Onde não há dado, a tela diz isso, em vez de mostrar exemplo.
- **Indicadores** (`0037`–`0040`): alinhamento/coesão (MV recalculada após cada ingestão), presença só
  em sessões com lista (`0038`), sem licenciados (`0039`), índice em `voto_nominal(perfil_id)` (`0040`).
- **Autoria de proposições** (`0041`): Câmara 2018–2026 carregada pelo CSV oficial (~77,6 mil autorias,
  ~42,6 mil proposições); Senado em backfill (run 47160667814, 3 anos por vez, resumível).
- **Comissões e lideranças** (`0042`): `orgao_membro` = Câmara L55–L57 (45.538) + Senado (15.925, 475
  senadores consultados, 0 falhas); `lideranca` = fotografia atual (308; 9 sem perfil). **Agenda do
  parlamentar** é derivada: eventos dos órgãos em que era membro NA DATA (§4). Semanal na rodada completa.
- **Agenda futura**: a coleta de eventos parava em "hoje" → nunca havia "próximos". Agora estende
  `AQUARIUS_EVENTOS_FUTURO_DIAS` (padrão 30) à frente.

### Admin ligado ao banco (2026-12-03, `0043`)
- Funções `admin_*` (SECURITY DEFINER, recusam quem não está em `admin_roles`): painel de contas/“seguir”,
  contas por dia, mais seguidos, equipe, quarentena, saúde dos pipelines (MV `admin_saude_base`,
  recalculada em `atualizar_indicadores()`, ~28 s, timeout próprio de 180 s).
- Telas reais: Visão geral, Pipelines (estado = frescor × cadência), Usuários, Engajamento, Equipe,
  Revisão (quarentena), Configurações (time). Contadores fixos da barra lateral removidos.
- Sem fonte (mostram isso; layout do protótipo só sob clique, marcado como amostra): Feed, Stories,
  Moderação, Audiências, Prometeus, Auditoria, Flags. Dependem de Prometeus publicado, tabelas de
  posts/denúncias/audit_log/flags e analytics de produto.
- Corrigido: Configurações dizia “Siga Brasil conectado” — não há coletor do Siga Brasil.

### 🔴 Segurança — auditoria do banco (2026-12-03, `0044`)
- **Corrigido (crítico):** `anon`/`authenticated` tinham INSERT/UPDATE/DELETE em todas as tabelas e
  views; as views `*_publica` são SECURITY DEFINER e 10 são auto-atualizáveis → **qualquer pessoa com a
  chave anônima podia alterar/apagar emendas, proposições, tramitações etc. pela API** (confirmado:
  `update lideranca_publica` como anon alterou 308 linhas, desfeito). `0044` revoga toda escrita pública
  (exceto `follows` p/ logado, limitada por RLS) e os privilégios padrão de objetos futuros.
  Verificado pela API real: PATCH/DELETE/POST → 401; leituras públicas e RPC pública → 200.
- [Provável] não há como saber se alguém explorou antes: não há audit_log e o Postgres não registra
  DML do PostgREST por padrão. A reconciliação de emendas (R$ 0,00 em 02/12) e a recarga semanal
  sobrescrevem qualquer alteração nas tabelas cobertas pela ingestão.
- Restam (baixo risco): 24 views SECURITY DEFINER (só leitura de dado público agora); `btree_gist` no
  schema public; proteção de senha vazada desligada (login é OTP). Sem segredos no histórico do Git.

### Ainda aberto (dados)
- Emendas de bancada "Sem informação" 2018–2020 sem autor (honesto; não há sinal na fonte).
- PLS complementar pré-2019 entra como PL (a fonte não distingue).
- 43.189 votações da Câmara sem proposição — apontam para objetos fora do escopo (REQ etc.).
- Top-up conhecido: votações da Câmara 2020 (1.470).
- Emendas anteriores a 2018 não carregadas (escopo 2018–2026).
- A recarga semanal não REMOVE emendas que saem da fonte (como as 14 de 2026) — hoje é conferência manual.
- Lideranças só da composição ATUAL (a fonte não dá histórico); partido que lidera via bloco não aparece.
- Agenda cobre só comissões; Plenário fica no Calendário geral.

## ⚠️ Correções de 2026-11-30 (auditoria de acessos — prevalecem sobre o texto abaixo)

- **Vercel estava SEM deploy desde 12/ago** (`1861d90`). Causa: a transferência do repo para a
  org `aquarius-social` quebrou o vínculo Git da Vercel (os projetos apontavam para
  `vgmoura23-cell/Aquarius-Rede-Social`). O app no ar **não tinha** o chat ligado ao Prometeus
  (`ae0019f`) — conferido no bundle servido. Os dados apareciam atualizados porque o app lê o
  Supabase ao vivo. **Vínculo refeito em 2026-11-30** (os 2 projetos → `aquarius-social/...`).
- **Ingestão agendada PARADA desde 25/nov:** o GitHub desativou o workflow "Ingestão da Câmara"
  por inatividade (`disabled_inactivity` — 60 dias sem commit no repo). Precisa ser religado.
- **Migration `0018_follows` JÁ está aplicada** (tabela `follows` existe no banco) — o item
  "rodar a 0018" abaixo está desatualizado.
- **Histórico de migrations não é rastreado no Supabase** (`list_migrations` vazio — tudo foi
  aplicado pelo SQL Editor). O banco não diz quais migrations rodaram.
- **Testes hoje:** ingestão **362** + Prometeus **37** (não 345 + 29).
- **Advisors de segurança do Supabase:** 18 views `*_publico` como SECURITY DEFINER (ERROR —
  provável intencional, precisa decisão registrada) e `is_admin()` executável por `anon`.
- **Resolvido em 2026-11-30:** produção da Vercel (app + admin) republicada a partir do `main`
  `1aac6bf` — o app no ar agora inclui o chat do Prometeus (`ae0019f`). Workflow de ingestão
  reativado (`active`); a próxima rodada agendada recompõe os dias perdidos.
- **Lacunas de dado 2018–2026 (auditoria no banco, 2026-11-30)** — contradizem o "completo" abaixo:
  - **Votações do Senado:** só existem 2020 (193), 2024 (95), 2026 (25). Faltam 2018, 2019,
    2021, 2022, 2023, 2025 (votações + votos nominais). O coletor existe (`senado/votacoes.py`);
    nunca rodou histórico.
  - **Votos nominais da Câmara 2025: ZERO** (há 8.271 votações de 2025, nenhum voto nominal).
  - **Presença parada desde 2026-09-03** (última sessão) — não está na ingestão incremental.
  - **Matérias do Senado 2018: 21** (outros anos ~1.100–2.300) → tramitação Senado 2018 = 95.
  - **Câmara 2018 mais fina** (proposições 1.949, votações 3.942) — ano eleitoral explica
    parte; não verificado contra a fonte.
  - **Emendas 2018: 2.248** (2019: 7.428) e **2023: 3.689** — suspeito, não verificado contra o
    Portal da Transparência.
  - **Votações Câmara 2020: 1.470** (top-up opcional já conhecido).
  - **CAUSA do Senado (achada 2026-11-30):** a fonte `/votacao` recusa período > 1 ano (HTTP 400)
    e o backfill pedia 366 dias (30/dez→31/dez); só os anos bissextos (2020, 2024) passavam. O
    400 virava FALHA de contrato descartada em silêncio. **Corrigido** (`senado/votacoes.py`
    fatia em 180 dias; teste que recusa >1 ano). Validado ao vivo: 2018=112, 2019=133, 2021=225,
    2022=169, 2023=141, 2025=128 votações. Reposição via workflow novo `backfill-votacoes.yml`
    (casa=senado, depois casa=camara anos=["2025"]) — **precisa estar no `main` para disparar**.
  - **Presença** agora roda em toda rodada do `ingestao.yml` (ano corrente; completo +ano anterior).
  - **Câmara 2018 NÃO é lacuna:** fonte tem 1.957 proposições dos tipos ingeridos; temos 1.949.
  - **BUG: zero Medidas Provisórias no banco — CORRIGIDO no código.** A Câmara publica `MPV`, o
    enum usa `MP`; toda MP ia à quarentena. `camara/proposicoes.py` mapeia MPV→MP (identificador
    mantém "MPV n/ano"). Validado ao vivo (fev–mar/2023: 7 MPs). Reposição: workflow
    `backfill-proposicoes.yml` (2018–2026). **Senado segue sem MP de propósito** (decisão de
    produto registrada em `senado/materias.py`: a MP é uma matéria só, evitar duplicar).
    **Depois da reposição:** rodar `backfill-tramitacoes.yml` (tramitações das MPs) — e as
    votações antigas da Câmara sobre MPs seguem com `proposicao_id` nulo até reprocessar votações.
  - Emendas 2018/2023: ainda não conferidas (exige chave da API da Transparência).
- **COBERTURA APÓS A REPOSIÇÃO (banco, 2026-12-01 00:20 UTC):**

  | Área | Casa | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
  |---|---|---|---|---|---|---|---|---|---|---|
  | Votações | Câmara | 3.942 | 8.548 | 1.470¹ | 9.644 | 5.492 | 10.461 | 10.342 | 13.625 | 9.240 |
  | Votos nominais | Câmara | 44.726 | 120.631 | 151.197 | 308.925 | 193.272 | 123.499 | 113.318 | **170.706** | 56.996 |
  | Votações | Senado | **112** | **133** | 193 | **225** | **169** | **141** | 95 | **128** | 25² |
  | Votos nominais | Senado | **2.477** | **4.742** | 9.819 | **10.955** | **6.550** | **3.998** | 4.639 | **4.477** | 1.920² |
  | Proposições | Câmara | 2.002 | 6.390 | 5.524 | 5.311 | 3.129 | 5.436 | 4.420 | 3.981 | 6.272 |
  | ↳ das quais MPs | Câmara | **53** | **48** | **108** | **70** | **58** | **48** | **71** | **27** | **59** |
  | Proposições | Senado | 21³ | 2.299 | 1.479 | 1.874 | 1.139 | 1.636 | 1.489 | 1.466 | 719 |
  | Presença | Câmara | 55.087 | 74.068 | 64.158 | 71.302 | 48.202 | 52.828 | 40.583 | 56.622 | 41.890 |
  | Presença | Senado | 3.391 | 3.547 | 5.755 | 6.945 | 3.428 | 2.772 | 1.896 | 2.455 | 1.894 |

  Negrito = reposto em 2026-11-30. Senado 2018–2025 bate 100% com a fonte (votações e votos).
  ¹ top-up opcional conhecido. ² fonte tem 74 votações em 2026 — reposição disparada (run 46544053746).
  ³ matérias do Senado 2018 — lacuna conhecida, ainda aberta. Presença agora até 2026-11-26 e roda em
  toda ingestão. **Ainda abertos:** votações antigas da Câmara sobre MPs sem `proposicao_id`
  (reprocessar votações), tramitações das MPs, emendas 2018/2023 (conferir com chave da Transparência),
  rodada "leve" diária leva 1,5–3h (não é leve).
- **Acessos da sessão do Claude:** GitHub (admin), Supabase MCP, Vercel MCP (time
  `vgmoura23-cells-projects`) conectados. GCP: `gcloud` sem login.

## Resumo executivo

O Aquarius tem **app (Expo) e admin (Next.js) no ar na Vercel**, com a camada de leitura
navegando dado oficial real (despesas, emendas, eventos) e login por OTP funcionando. A
peça em construção é o **Prometeus (Onda 2)** — o agente de IA. O **backend do Prometeus
está pronto, testado e agora VALIDADO contra o banco real** (as 7 ferramentas foram
conferidas ao vivo via Supabase MCP — schema bate 100%, dado e proveniência presentes).
Falta só **publicar (deploy no GCP Cloud Run)** e **colar a chave da Anthropic** — a chave
**já foi criada** e o **projeto GCP já existe com as APIs ativas**; o deploy será feito
**pelo dev** (máquina mais robusta). Novidade estrutural: o **Supabase migrou para o plano
Pago (Pro)**, com muito mais espaço — o que **destrava o backfill** das áreas truncadas e a
extensão de despesa/emenda para anos anteriores a 2023. A geração de posts (2ª face do
Prometeus) e o deploy são os próximos grandes passos.

## 1. App (Expo / React Native) — camada de leitura pronta

- **~15 telas navegáveis**, dado real onde existe: Perfil parlamentar, Partido, Comissão,
  Frente, Explorar + Listagem, Feed v1 (dinheiro real), Calendário, Interesses, Prometeus
  (lista + chat), Configurações, Editar perfil, Login, Onboarding.
- **Modo escuro ✅** (`lib/theme.tsx` + tema claro/escuro; tokens semânticos `texto`/`cartao`).
- **Header custom (AqHeader) ✅** (variantes home/detalhe).
- **Sistema de "seguir" ✅** (tabela `follows`, migration `0018` + provider + Feed "Seguindo")
  — falta **rodar a migration** pra persistir.
- **Login por OTP de 6 dígitos ✅** via **Resend como SMTP custom** no Supabase; o "colar o
  código inteiro" foi corrigido. Ressalva: `onboarding@resend.dev` só entrega pro e-mail da
  própria conta Resend — produção depende de **domínio verificado** (ver pendências).
- **Prometeus chat ligado ao endpoint:** `chat.tsx` chama `POST {EXPO_PUBLIC_PROMETEUS_URL}
  /perguntar`, renderiza resposta + **fontes clicáveis** + ressalvas, com fallback honesto
  enquanto não publicado. ✅ **Já pushado** (`ae0019f`). O app publicado só mostrará o chat
  real quando `EXPO_PUBLIC_PROMETEUS_URL` for setado (após o deploy); até lá, o fallback honesto.
- **Deploy:** app web na Vercel (`aquarius-rede-social-app.vercel.app`). Mobile (EAS): não
  iniciado (`eas.json`/`app.json` prontos).

## 2. Admin (Next.js) — fundação + RBAC no ar

- **14 telas fiéis ao protótipo** (via adaptador de dados).
- **RBAC** (`admin_roles` + RLS + gate de login por magic link). Superadmin logado.
- **Deploy na Vercel ✅** (produção) + `localhost:3001`.
- A **Revisão editorial** é o **freio de segurança** — pré-requisito para ligar a geração de
  posts da IA (ver Prometeus 2.3).

## 3. Dados & ingestão (Python)

- **Fundação de identidade** (`profiles`, `id_externo`, `vinculo_temporal`, partido canônico
  com linhagem) + **pipeline em 3 camadas** (bronze imutável → prata tratada → ouro servida)
  com portão de qualidade e quarentena.
- **Emendas — autoria (§6.3/§13).** Base de **48.966** emendas (9 anos), autor em **99,986%** (48.959)
  — resolução em `id_externo` (sistema='autor_orcamentario') + backfill do `autor_profile_id`.
  **Individuais 100%** (backfill + casamento por nome + **dedup dos 203 residuais**, migration
  **0026**: casa na data do fato ancorada em mandato oficial + verificação adversarial de 10 agentes —
  homônimo Pedro Chaves MS/GO separado, "Rocha"=Wherles Rocha, "Pedro Dalua"=DaLua do Rota; 0 perfil
  criado); **bancadas estaduais
  como PERFIL COLETIVO** — 27 perfis `tipo='bancada'`, ligação 71xx→bancada, **1.882 emendas de
  bancada**, + views `bancada_publica`/`bancada_membro_publico` (composição atual por UF, **sem
  colunas de dinheiro**). **Anti-duplicidade:** cada emenda tem 1 dono (pessoa OU bancada, disjuntos);
  emenda de bancada nunca soma ao total individual. **Relator-Geral (RP9 / "orçamento secreto") —
  resolvido (mesma disjunção):** as **295 Emendas de Relator** (8100, R$19,4bi, 2020–2022) viram
  donas de um **perfil INSTITUCIONAL** `tipo='relatoria'`, nunca somadas a ninguém; a tabela
  `relatoria_geral` liga cada exercício ao **relator formal** verificável (2020 Domingos Neto / 2021
  Marcio Bittar / 2022 Hugo Leal) como **responsabilidade**, não autoria pessoal (migrations
  **0023/0024**, *aplicadas*). O **solicitante real** de cada RP9 fica honestamente ausente (fora da
  fonte). **Comissões — FEITAS:** 13 códigos por **sigla-na-fonte + casa** (determinístico, migration
  **0025**) + ~19 por **nome** (cobertura bidirecional + vencedor claro; `metodo='convergencia'`,
  `pendente_conferencia=true` — via PostgREST, provisório). **Comissões — sucessão de órgão FEITA
  (migration `0027`):** 11 comissões renomeadas na reforma 2023 ligadas ao perfil do órgão CONTÍNUO
  (id `/orgaos/{id}` desde 2011, dataFim null — ex. CSSF→Saúde id 2014, CTASP→Trabalho id 2015) +
  ' GE'→Relator-Geral; verificado por 18 agentes vs API de órgãos. **Mistas + Senado + resíduo FEITOS
  (0028/0029/0030):** 3 perfis de comissão MISTA criados (CCAI/CMMC/Migrações, órgão oficial); CCDD e
  Defesa da Democracia ligadas às comissões do Senado; a linha "Sem informação" (Emenda de Relator S/I,
  R$459mi) → Relator-Geral (§13). **Ainda sem autor (7, só COLETIVO, R$9,5mi emp / 0,0045%):** rótulo
  5035 (combina CFFC+CDC, sem órgão único) + CSF "Senado do Futuro" (comissão extinta 2019). **Resíduo
  EXPLÍCITO (§1):** view `emenda_autoria_resumo_publico` + tool Prometeus `emendas_resumo` reportam
  SEMPRE o total-geral com o split de autoria — o dinheiro sem-autor nunca some de um ranking.
  Migrations **0020**–**0030**. **11 ferramentas** Prometeus: `emendas_por_autor_perfil` + `buscar_bancada`
  + `relator_geral_orcamento` + `emendas_resumo` (total geral + resíduo de autoria). Re-resolução:
  `run_reresolver_autores_emendas.py`.
- **Auditoria de fill-rate (2026-09-23):** a maioria dos campos está 100%. **Preenchível em curso:**
  `proposicao.tema/situacao/inteiro_teor_url` (era 0% — enriquecimento pelo detalhe `/proposicoes/{id}`,
  `run_proposicao_detalhe.py` + workflow, rodando na nuvem). **Piso honesto da FONTE (não preencher =
  não inventar, §1):** placar de votação (sim/não/abstenção — texto livre), `tramitacao.despacho` (77%),
  `despesa.url_documento` (66%), foto de ex-parlamentar do Senado (fonte não tem). **Decisão de escopo:**
  `votacao.proposicao_id` (32%) — o resto aponta a proposições fora do nosso escopo (REQ/PDC/antigas) ou
  não tem matéria; preencher exige expandir a ingestão.
- **9/9 áreas com coletor, TODAS servidas com dado real — bicameral.** despesas (Câmara CEAP +
  Senado CEAPS), emendas (Portal da Transparência), eventos (agenda bicameral), **proposições/votações/
  discursos/tramitações** (backfill 2018–2026 completo) e **presença (Área E) — a última área,
  construída e no ar nas DUAS casas** nesta sessão: **1.580 sessões, 528.495 registros** (Câmara 1.141
  sessões / lista de presença; Senado 439 / comparecimento em votações — `source` distingue). View
  `presenca_publica` com % realistas nas duas casas. Ver `ONDA-1-PRESENCA-LEIA-ME.md`.
- **Camada ouro = VIEWS** (`*_publico`/`*_publica`) com GRANT SELECT p/ `anon` — é o que o app
  e o Prometeus leem. Toda view carrega `source`/`source_url`/`synced_at`. PII nunca é projetada.
- **Cobertura real hoje (contagem das views ouro, 2026-09-22):** despesa **~1,88 mi** (Câmara +
  Senado, **2018–2026**), emenda **48.369** (88% com perfil), **tramitação 705.096** (bicameral
  2018–2026: Câmara 544.930 + Senado 160.166), **voto_nominal ~997 mil**, **discurso 155.984**,
  **votação 65.623**, **proposição 52.869**, evento ~4 mil, frente 1.443, comissao 90, partido 22.
  `parlamentar_publico` segue **624** (a view só traz vigentes; os ex-parlamentares do backfill
  entram como perfil **inativo**, fora do app, só memória do Prometeus).
- **Atividade — COMPLETA 2018–2026 (backfill desta sessão, verificado no banco 2026-09-20).**
  Contagens ouro atuais: **despesa 1,88 mi**, **proposição 52.869**, **votação 65.623**,
  **discurso 155.984**, **voto_nominal ~997 mil**. Todos os 9 anos têm proposição + votação +
  discurso reais (antes só 2024). Rodou na nuvem (workflow `backfill-atividade.yml`, matriz por
  ano); só as votações de **2021 e 2023** foram fechadas numa passada local (a API da Câmara
  limitava o IP do runner nos 2 anos mais pesados — código correto, throttle de ambiente).
- **Tramitações — BICAMERAIS COMPLETAS 2018–2026** (verificado 2026-09-22): **705.096 linhas**
  (Câmara 544.930 / Senado 160.166). **Câmara:** 41.046 proposições, via `run_tramitacoes.py` +
  `backfill-tramitacoes.yml`; a nuvem fez ~66% (rate-limit por IP de runner) e o resto fechou local.
  **Senado:** ~11.826 matérias, via `run_tramitacoes_senado.py` + `backfill-tramitacoes-senado.yml`
  (recupera o `id_processo` pelo detalhe da matéria, não persistido) — a nuvem **fechou 100% sozinha**
  (API do Senado é outro host, sem o throttle da Câmara; 0 falhas). *(Presença — Área E — já está
  completa nas duas casas; ver bullet acima.)* Top-ups opcionais: **2020 votação=1.663** e **2018
  matérias do Senado (só 21)**.
- **Banco agora no Supabase Pro (plano PAGO)** — muito mais espaço. Isso **destrava**: (a) o
  **backfill de despesa/emenda para 2018–2022**; (b) completar as **áreas truncadas**; (c) a
  **paridade Senado** onde falta. **Diagnóstico (mapeamento desta sessão):** as lacunas são de
  **execução, não de código** — o dinheiro rodou só na leg 57 e as áreas de atividade foram
  **desligadas por flag** pra caber no Free. Correção é **re-execução** (mudar env), sem código
  novo. Decisão: **fatia de valor primeiro** (identidade + dinheiro 2018–2022) — runbook em
  `RUNBOOK-BACKFILL.md`. Atividade + paridade ficam pra 2ª rodada.
- **Validação 2026-09-08:** as 7 ferramentas do Prometeus foram conferidas contra o dado real
  (schema das 5 views consumidas bate 100%; encadeamento `parlamentar_publico.id` →
  `despesa_publica.perfil_id` funciona; proveniência presente). **Achado:** `emenda.autor_profile_id`
  já está **88% populado** (17.135/19.476) — a ressalva do código que diz "chave ainda não
  carregada" ficou desatualizada (task `task_5e142e49` aberta pra melhorar a atribuição).
- **Testes:** ingestão **345** + Prometeus **29**, sem rede (`cd codigo/services/<serviço> && py -m unittest discover -s . -t .`).

## 4. Prometeus (Onda 2) — o agente de IA  [FOCO ATUAL]

Plano fechado em sub-etapas (detalhe na `PLANO.md`). **Arquitetura travada:**

- **Cérebro:** ReAct (loop nativo de tool-calling do Claude); **RAG** p/ dado textual (via
  `pgvector`, futuro); **text-to-SQL** só p/ casos que pedem, com guarda-corpos (só-leitura,
  views restritas, allow-list).
- **Ferramentas:** **servidor MCP** próprio sobre a camada ouro; cada consulta devolve dado +
  proveniência.
- **Modelo:** **Sonnet 5** principal + **fall-back nativo Claude→Claude (Opus 4.8)** em recusa —
  **1 chave (Anthropic)**. Cross-provider (OpenAI) parqueado.
- **Hospedagem:** **GCP** (Cloud Run + Secret Manager).
- **Faces:** fundação compartilhada, endpoints por tipo; **chat primeiro**, **posts em pipeline
  dedicado**.
- **Contrato de resposta:** as **7 regras da Metodologia §20** (fonte sempre, neutralidade em 3ª
  pessoa, ausência ≠ inexistência, estágio orçamentário declarado, exclusões estruturais, recusa
  honesta). Os **12 modos de falha (§21)** são o gabarito dos testes.

### Status das sub-etapas

| Sub-etapa | Status |
|---|---|
| **2.0 Fundação e decisões** | ✅ Feito (arquitetura + contrato lido + ferramentas definidas) |
| **2.1 Servidor MCP (consultas seguras)** | ✅ Feito — 14 testes; no repo |
| **2.2 Agente ReAct + endpoint + ligar no app** | ✅ Código pronto **e validado contra o banco real** (21 testes + 7 ferramentas conferidas ao vivo); falta só deploy p/ ao vivo |
| **2.3 Pipeline de posts + freio editorial** | ⬜ Não iniciado |
| **2.4 Deploy (GCP Cloud Run)** | 🟡 Pré-requisitos quase prontos: **chave Anthropic criada**, **projeto GCP `aquarius-prometeus` + APIs ativas**; falta instalar `gcloud` (no PC do dev) + rodar o deploy |
| **2.5 Refino (roteamento Haiku/Opus, RAG, rate limit, custo)** | ⬜ Pós-MVP |

### O serviço `codigo/services/prometeus/`

- **Acesso ao dado (2.1):** `gateway.py` (Consulta/Filtro/Gateway), `resultado.py`
  (Resultado/Proveniencia/Completude + `recusar()`), `consultas.py` (as 7 consultas puras),
  `supabase_gateway.py` (PostgREST real; `httpx` lazy), `servidor_mcp.py` (expõe via MCP).
- **Cérebro (2.2):** `contrato.py` (system prompt das 7 regras), `ferramentas.py` (registro
  esquema + despacho — fonte única), `modelo.py` (`Modelo` + `ModeloClaude` Sonnet 5 + fall-back),
  `agente.py` (loop ReAct + gating + acumula fontes/ressalvas), `api.py` (FastAPI `/perguntar`).
- **Deploy:** `requirements.txt` + `Procfile` (Cloud Run).
- **Testes:** `tests/` — **21 verdes** (modelo fake + FakeGateway), sem rede nem chave.
- **7 ferramentas:** `buscar_parlamentar`, `buscar_partido`, `despesas_parlamentar`,
  `total_despesas`, `emendas_por_municipio`, `emendas_por_autor_nome`, `agenda_eventos`.
  Guarda-corpos: exige janela temporal; ausência ≠ inexistência; nunca soma estágios; atribuição
  por nome com ressalva; conta entidades; partido é o de hoje.
- **Nota de arquitetura:** o agente usa as ferramentas **em processo** (via `ferramentas.py`); o
  `servidor_mcp.py` é a interface MCP reutilizável externa. Trocar o agente para o cliente MCP é
  um adaptador fino, se um dia forem separados.

### O que falta pra ligar o Prometeus ao vivo (preparado 2026-11-30 — NÃO depende mais do PC do dev)

Roda no **Cloud Shell** (console.cloud.google.com → ícone `>_`; já logado, já tem `gcloud`):

```
git clone https://github.com/aquarius-social/Aquarius-Rede-Social.git
cd Aquarius-Rede-Social/codigo/services/prometeus
bash deploy.sh
```

O `deploy.sh` ativa as APIs, pede a chave da Anthropic **uma vez** com `read -s` (não aparece
na tela, vai para o **Secret Manager** — nunca env em texto, comando ou chat), publica em
`southamerica-east1` com `max-instances 2`, e faz um teste ao vivo (`/saude` + uma pergunta real).
Depois: setar `EXPO_PUBLIC_PROMETEUS_URL` na Vercel (projeto do app) e redeploy.

**Robustez adicionada (2026-11-30):** o par de fall-back Sonnet 5 → Opus 4.8 não está entre os
pares documentados pela Anthropic; se a API recusar (400), o `ModeloClaude` agora segue SEM o
fall-back em vez de derrubar o chat. Modelo e fall-back trocáveis por env
(`PROMETEUS_MODELO`, `PROMETEUS_MODELO_FALLBACK`) sem novo deploy de código. Pergunta limitada a
1.000 caracteres (endpoint público = custo). **Decisão em aberto:** Sonnet 5.5 (`claude-sonnet-5-5`)
saiu com o MESMO preço do Sonnet 5 e fall-back documentado — trocar é 1 env var.

## 5. Deploys (o que está no ar)

- **Admin → Vercel** (produção). ✅
- **App web → Vercel** (`aquarius-rede-social-app.vercel.app`). ✅
- **Prometeus (serviço) → GCP:** 🟡 não deployado, mas pré-requisitos quase prontos (Etapa 2.4).
- **App mobile → EAS:** ⬜ não iniciado.

## 6. Estado do git / repositórios

- **Ownership transferida para a organização `aquarius-social`.** Remote do repo de código:
  `github.com/aquarius-social/Aquarius-Rede-Social.git`.
- **Repo de código:** `origin/main` e local **em `b1d6898`** (sincronizados) — os commits do
  backfill de despesa 2018–2022, dos 2 fixes de ingestão e do loader de `.env` foram **pushados**.
  Working tree limpo, **exceto `.mcp.json` não versionado** (commitar é opcional).
- **Repo agora PÚBLICO** (Actions grátis/ilimitado) — resolveu o billing que travava a ingestão
  agendada. Histórico varrido: **nenhum segredo commitado**. Docs de negócio ficam no repo separado
  `aquarius-contexto` (não afetado).
- **Repo de contexto** (`aquarius-contexto`): separado, sem alteração nesta sessão (prints/telas,
  docs-fonte, marketing, protótipo).
- **Segurança:** um **PAT do GitHub circulou no chat** na sessão anterior — **precisa ser revogado**
  se ainda não foi (ver pendências).

## 7. ⚠️ Ações pendentes

**Emendas — autoria (autoria FECHADA em 99,986%; resíduo explícito):**
- ✅ **TODAS as migrations aplicadas** (0023–0030). `0023`/`0024` (relatoria) verificadas no banco:
  perfil `relator-geral-orcamento` + 297 emendas + `relatoria_geral` (3 relatores) + views. `0030`
  (view `emenda_autoria_resumo_publico`) aplicada no SQL Editor 2026-09-25; `emendas_resumo` operante.
- ✅ **Comissões — FECHADAS:** 13 sigla+casa (`0025`) + 11 sucessão de órgão (`0027`) + 2 do Senado
  (`0028`) + 3 mistas criadas (`0029`) + S/I→Relator-Geral (`0030`). **Sobram 7 (R$9,5mi, 0,0045%):**
  rótulo 5035 (CFFC+CDC, sem órgão único) + CSF extinta — ficam como **resíduo explícito** (view acima),
  contados no total geral e reportados pelo `emendas_resumo`, nunca somem de ranking. Não há mais nada
  a atribuir sem inventar (§1).
- ✅ **Individuais — FECHADO (dedup dos 203 residuais):** migration `0026`, casa na data do fato por
  mandato oficial + verificação adversarial (ver `DEDUP-EMENDAS-INDIVIDUAIS.md`). **0 individual pendente.**
- ✅ **Sign-off dos individuais — COMPLETO (710→36, migrations `0031`+`0032`):** 463 subiram por **2º
  sinal de UF** (`0031`), 9 conflitos por **conferência humana** (matches corretos que gastaram fora do
  estado — Miro Teixeira etc.), 202 por **mandato-cobre-o-ano** (`0032`, membro da legislatura da emenda
  via lista oficial). Testes que DISCRIMINAM (§5.2). **Sobram 36 `com_ressalva` (nenhum indivíduo de
  emenda real):** 1 órfão sem emendas (impacto zero) + 8 dedup bicameral do Senado (pré-existente, outro
  tema) + 27 comissões name-matched (curadoria de comissão à parte). Autoria individual = `direto`.

**Deploy do Prometeus (com o dev):**
1. Instalar `gcloud` + deploy no Cloud Run + colar a **chave Anthropic** (já criada) no painel +
   setar `EXPO_PUBLIC_PROMETEUS_URL`. *(Claude Max NÃO dá crédito de API — cobrança separada; teto
   de gasto já recomendado no Console.)*

**Dados (destravado pelo Supabase Pro):**
2. **Backfill de despesa — FEITO (2018–2022, as duas casas).** ~1,1 mi de lançamentos novos
   (total ~1,86 mi). Ex-parlamentares entram como **perfil inativo** (modelo escolhido: fora do
   app, memória do Prometeus). Emendas 2018–2022 **também FEITAS** (+29 mil; total **48.369**,
   88% com perfil) — **fatia de valor 100% completa**. Dois bugs corrigidos no caminho (com teste): crash de sobreposição de
   vínculo e a mudança da API da Câmara (`idLegislatura`, que também derrubava a ingestão de
   produção). **2ª rodada (depois):** religar atividade (proposições/votações/discursos — precisa
   do canário) + paridade (frentes Senado, blocos Câmara). Ver `RUNBOOK-BACKFILL.md`.
3. ✅ **Atribuição de emendas — FECHADA (99,986%).** `autor_profile_id` resolvido para individuais,
   bancadas, relatoria e comissões (incl. mistas); resíduo de 7 emendas tratado explícito (§1). Nada
   mais a fazer aqui sem inventar. (Fecha o espírito da task `task_5e142e49`.)

**Segurança / infra:**
4. **Revogar o PAT do GitHub** que circulou no chat (se ainda não).
5. **Rotacionar a service key do Supabase** (também circulou no chat; prioridade segurança).
6. **Rodar a migration `0018_follows`** (sem ela o "seguir" não persiste). *(A `0019_presenca` já foi
   aplicada e o backfill de presença rodou — ver §Feito recentemente.)*

**Parqueado (dependências externas / decisão futura):**
8. **E-mail de produção — comprar domínio + verificar no Resend.** Sem domínio verificado, só o
   e-mail da conta Resend recebe o código.
9. **WhatsApp Business** — habilitação Meta em paralelo (dependência externa mais longa).

**Feito recentemente:**
- ✅ **Presença (Área E) — construída e no ar, BICAMERAL.** migration `0019` aplicada + backfill na
  nuvem (`backfill-presenca.yml` + `backfill-presenca-senado.yml`, 9 anos cada, success). **1.580
  sessões, 528.495 registros** (Câmara 1.141 = lista de presença; Senado 439 = comparecimento em
  votações — sem lista de presença por sessão na fonte do Senado). View ouro `presenca_publica` com %
  realistas nas duas casas. Era a última área sem coletor → **9/9 áreas servidas**. 12 testes novos
  (suíte 339).
- ✅ **Tramitações BICAMERAIS completas** (Câmara 544.930 + Senado 160.166 = 705.096 linhas).
- ✅ **Emendas — autoria fechada (98,5%):** individuais ~100% + **bancadas estaduais como perfil
  coletivo** (27 perfis `tipo='bancada'`, 1.882 emendas, views `bancada_*` + ferramentas Prometeus
  `buscar_bancada`/`emendas_por_autor_perfil`). Migrations 0020–0022.
- ✅ **Supabase Free → Pro** (plano pago ativo — mais espaço).
- ✅ **Chave da Anthropic criada**; **projeto GCP `aquarius-prometeus` + APIs (Cloud Run, Cloud
  Build) ativas**; crédito grátis do GCP ligado.
- ✅ **Supabase MCP conectado** (via Conectores da GUI) — usado nesta sessão pra validar o dado.
- ✅ **Repo PÚBLICO** (Actions grátis/ilimitado) + **secrets do repo setados** (`SUPABASE_URL`/
  `SUPABASE_SERVICE_KEY`, via API) → a **ingestão incremental roda na NUVEM** 2×/dia (leve) +
  1×/semana (completa), sem PC ligado. Confirmado ao vivo: run #100 verde gravou
  proposições/eventos/discursos frescos no Supabase (2026-09-17 18:xx UTC).
- ✅ **2 fixes de coleta** pushados: API Câmara exige `idLegislatura` (despesa) e janela de data
  larga dá HTTP 400 (proposições/votações → fatiamento em pedaços ≤60 dias).
- ✅ **Backfill de ATIVIDADE histórico na nuvem — proposições + discursos FEITOS 2018–2026.**
  Novo flag `AQUARIUS_TRAMITACOES=0` (desacopla a cauda cara) + workflow `backfill-atividade.yml`
  (**matriz por ano em paralelo**, sem PC). Run #1 encheu **proposições** (~34 mil) e **discursos**
  (~92 mil) de todos os anos.
- ✅ **Votações — COMPLETAS 2018–2026** (total 65.623). Dois consertos no caminho (`fdb3fac`,
  **327 testes verdes**): (a) o lookup voto→perfil fazia **um SELECT ao Supabase por voto**
  (44 mil/ano) → **memoizado** (45k reads → ~600), matando o gargalo de tempo; (b) **retry em
  502/503/504** de gateway (um 502 avulso derrubava o ano). Achado de ambiente: nos **2 anos mais
  pesados (2021, 2023)** a API da Câmara **rate-limita o IP do runner** quando as votações rodam
  por último (após ~7k proposições + ~25k discursos); fechados numa passada **votações-primeiro
  local** (2021: 308.971 votos nominais; 2023: 123.525).

> **GitHub Actions:** repo público = **grátis e ilimitado**. Workflows na nuvem (sem PC):
> `ingestao.yml` (incremental, 2×/dia leve + 1×/semana completo), `backfill-atividade.yml`
> (proposições/votações/discursos histórico), `backfill-tramitacoes.yml` e
> `backfill-tramitacoes-senado.yml`, `backfill-presenca.yml` e `backfill-presenca-senado.yml` (matriz
> por ano). Atividade + tramitações + **presença BICAMERAIS COMPLETAS** (2018–2026). **Falta ainda:**
> ajustar o diário "leve" pra ser mesmo leve. **Lição de ambiente:** a API da **Câmara** rate-limita
> por IP de runner sob volume alto (a nuvem faz o grosso, o rabo teimoso fecha local); a API do
> **Senado** (outro host) NÃO tem esse throttle — fechou 100% na nuvem.

## 8. Próximo passo

**Plano refeito em 5 partes — detalhe no `PLANO.md` (topo). Ordem decidida: 1 → 2 → 3 → 4 → 5.**

- **Parte 1 — ligar o que já está pronto:** rodar migration `0018`; **deploy do Prometeus (2.4)**
  pelo dev (gcloud + `ANTHROPIC_API_KEY` no painel + `EXPO_PUBLIC_PROMETEUS_URL`); secrets do repo
  p/ ingestão agendada; **segurança** (revogar PAT + rotacionar service key); wire dos botões de IA.
- **Parte 2 — completar os dados (2ª rodada):** atividade (proposições/votações/discursos/eventos)
  **2018–2026 COMPLETA** ✅; **tramitações BICAMERAIS (Câmara + Senado) 2018–2026 COMPLETAS** ✅.
  **presença (Área E) BICAMERAL COMPLETA** ✅ (1.580 sessões / 528.495 registros / `presenca_publica`).
  **Falta ainda:** "justificadas" (a fonte do Senado até distingue os motivos de ausência — dá pra
  extrair depois); paridade (frentes Senado, blocos Câmara, votações do Senado nos anos históricos);
  juntar as 2 pernas de tramitação (Câmara↔Senado da mesma matéria); curadoria (linhagem de partidos);
  top-ups opcionais (**2020 votação**=1.663; **2018 matérias do Senado**=21).
- **Partes 3–5** (produto/social → monetização/mobile → DaaS): detalhe no `PLANO.md`.

## 9. Notas de ambiente

- Interpretador Python é **`py`** (não `python`, alias fantasma da Microsoft Store).
- **Testes sem rede:** ingestão **345** + Prometeus **29** = **374** verdes. Rodar dentro de cada
  serviço: `py -m unittest discover -s . -t .`.
- **Padrão da ingestão (fixado no código):** segredos no `.env` de `codigo/services/ingestao/`
  (lido por `env_local.carregar_env`; nunca colar chave à mão — foi assim que a service key vazou).
  Rodar `py run_backfill.py` (histórico) / `run_ingestao.py` (incremental). Ver `RUNBOOK-BACKFILL.md`.
- **RAM limitada:** Metro (Expo web) e `tsc` estouram memória; parar preview antes do `tsc`. Ver a
  memória do projeto `ambiente-ram-limitada`. **Relevante pro backfill:** rodar ingestão pesada
  pode competir por memória — avaliar rodar por domínio/ano e/ou na máquina do dev.
- **GitHub Actions:** só `git push` dispara Actions; `git commit` local **não**.
- **Push ao GitHub** funciona via credencial de arquivo (memória `github-push-acesso`); alterar
  `.github/workflows/` exige o escopo `workflow` no token. Remote agora na org `aquarius-social`.
- **Supabase MCP** conectado (project ref `nqebfmyzchpkufsytvyf`) — usar só operações de leitura
  sem pedido explícito (permissões amplas: database/functions/branching).

## 10. O que NÃO fazer (resumo — detalhe no `CLAUDE.md`)

- Não editar migration antiga (correção vem em migration nova).
- Não copiar código de `basedosdados/pipelines` (sem licença) nem `parlametria/leggo-backend`
  (AGPL). OK ler como referência de campo/modelagem.
- Não pular a resolução de identidade ("resolver depois"). Dado errado é pior que ausente.
- Prometeus lê **só a camada ouro** (views), nunca a prata; toda resposta cita fonte; recusa
  honesta quando falta dado.
- Não criar arquivos fora da pasta do projeto.
