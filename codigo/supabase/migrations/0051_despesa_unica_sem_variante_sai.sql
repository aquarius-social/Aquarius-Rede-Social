-- =============================================================================
-- Aquarius · despesa: remove a chave antiga (perfil, documento, parcela) — 2026-12-05
-- =============================================================================
-- Passo 2 de 2 da 0050. Aplicar DEPOIS que o código que grava com
-- on_conflict (perfil_id, cod_documento, parcela, variante) estiver no ar —
-- sem isso a chave antiga continua barrando o 2º lançamento do documento.
-- =============================================================================

alter table despesa drop constraint if exists despesa_unica;
