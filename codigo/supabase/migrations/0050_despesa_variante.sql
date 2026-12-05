-- =============================================================================
-- Aquarius · despesa.variante — várias linhas legítimas por documento — 2026-12-05
-- =============================================================================
-- O arquivo anual da Câmara publica o MESMO documento+parcela em várias linhas:
-- original e estorno (+1.386,50 / −1.318,71), estorno de estorno, dois
-- lançamentos positivos. A chave (perfil, documento, parcela) guardava só a
-- última; diferença medida no ensaio: 2019 R$ 0,38 mi · 2021 −0,33 mi ·
-- 2022 0,20 mi · 2024 −3,93 mi · 2025 −4,03 mi.
--
-- `variante` = '' quando o documento+parcela é único no arquivo (chave de
-- sempre, nenhuma linha existente muda); impressão do conteúdo quando há vários
-- (camara/despesas.atribuir_variantes). Passo 1 de 2: cria a coluna e a chave
-- NOVA ao lado da antiga, para a ingestão atual seguir funcionando. A 0051
-- remove a antiga depois que o código novo estiver no ar.
-- =============================================================================

alter table despesa add column if not exists variante text not null default '';

create unique index if not exists despesa_unica_variante
  on despesa (perfil_id, cod_documento, parcela, variante);
