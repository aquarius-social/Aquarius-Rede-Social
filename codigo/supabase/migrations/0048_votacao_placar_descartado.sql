-- =============================================================================
-- Aquarius · votacao.placar_descartado — 2026-12-04
-- =============================================================================
-- O placar da Câmara vive no TEXTO da descrição, digitado à mão. Quando o texto
-- é incoerente ("Sm: 144", total que não fecha), a ingestão passou a manter a
-- votação e os votos nominais e a descartar SÓ o placar (sim/nao/abstencao =
-- null). Esta coluna guarda o motivo, para revisão humana. null = placar ok ou
-- não declarado.
-- =============================================================================

alter table votacao add column if not exists placar_descartado text;

comment on column votacao.placar_descartado is
  'Motivo do descarte do placar declarado (texto incoerente na fonte); null = sem descarte.';
