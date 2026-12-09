-- =============================================================================
-- Aquarius · Discursos provisórios que a Câmara retirou da fonte
-- =============================================================================
-- Achado 2026-12-09 (reconciliação de discursos): a Câmara publica primeiro uma
-- entrada provisória do discurso (sem sumário) e depois corrige o horário de
-- início ou a retira. Como a identidade do discurso na Câmara é
-- `deputado:dataHoraInicio`, o banco ficava com a versão provisória ao lado da
-- definitiva — um discurso fantasma, vazio, no perfil (ex.: 204365 tinha 17:04
-- sem sumário e 16:36 com sumário; a fonte hoje só tem 16:36).
-- Apaga as 6 entradas que a API de cada deputado não devolve mais (lido em
-- 2026-12-09), e só se continuarem sem sumário. Nada referencia `discurso`.
-- =============================================================================

delete from discurso
where casa = 'camara'
  and sumario is null
  and id_fonte in (
    '122974:2026-12-08T19:12',
    '160553:2026-12-08T19:16',
    '204365:2026-11-17T17:04',
    '220559:2026-11-17T17:04',
    '220559:2026-11-17T17:12',
    '220574:2026-11-17T17:04'
  );
