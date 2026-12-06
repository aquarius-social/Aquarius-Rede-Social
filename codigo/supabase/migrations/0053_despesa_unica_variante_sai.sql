-- =============================================================================
-- Aquarius · despesa: remove a chave sem ano — 2026-12-06
-- =============================================================================
-- Passo 2 de 2 da 0052. Aplicar logo DEPOIS do merge do código que grava com
-- on_conflict (perfil_id, ano, cod_documento, parcela, variante): enquanto a
-- chave antiga existir, o 2º ano do mesmo documento viola a unicidade.
-- =============================================================================

drop index if exists despesa_unica_variante;
