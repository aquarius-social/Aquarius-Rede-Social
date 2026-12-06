-- =============================================================================
-- Aquarius · despesa: ano entra na chave única — 2026-12-06
-- =============================================================================
-- O arquivo anual da Câmara publica o MESMO codDocumento em dois anos (ex.: no
-- arquivo de 2023 e no de 2024). A chave (perfil, documento, parcela, variante)
-- não tinha o ano: o ano gravado por último sobrescrevia o outro. Medido depois
-- da poda de 2026-12-06: 2023 ficou 1.481 linhas abaixo do arquivo; 2020, 2021
-- e 2024 também abaixo do esperado.
--
-- Passo 1 de 2: chave nova ao lado da antiga (a antiga é mais estrita, então a
-- nova não tem duplicata nos dados atuais). A 0053 remove a antiga depois que o
-- código que grava com on_conflict (perfil_id, ano, ...) estiver no ar.
-- =============================================================================

create unique index if not exists despesa_unica_ano
  on despesa (perfil_id, ano, cod_documento, parcela, variante);
