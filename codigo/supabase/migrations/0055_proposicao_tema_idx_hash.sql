-- =============================================================================
-- Aquarius · proposicao.tema: índice por hash (o texto estoura o btree) — 2026-12-07
-- =============================================================================
-- A 0002 criou `proposicao_tema_idx` (btree em `tema`) quando tema seria uma
-- categoria curta. Hoje `tema` guarda as keywords da Câmara, e algumas passam de
-- 2.704 bytes, o limite de linha do btree: o UPDATE falha ("index row size 2912
-- exceeds btree version 4 maximum 2704"). Resultado: essas proposições ficavam sem
-- tema e sem inteiro teor (o detalhe falhava nelas, e o reparo da reconciliação
-- de 2024/2025 abortou em 2026-12-07). Nenhuma consulta filtra por tema exato;
-- o índice por md5 mantém a busca por igualdade possível com tamanho fixo.
-- =============================================================================

drop index if exists proposicao_tema_idx;

create index if not exists proposicao_tema_md5_idx
  on proposicao (md5(tema)) where tema is not null;
