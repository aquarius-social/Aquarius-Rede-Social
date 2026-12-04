-- =============================================================================
-- Aquarius · despesa: volta a identidade ESTRITA (reverte 0046) — 2026-12-04
-- =============================================================================
-- A 0046 aceitou líquido de sinal invertido (documento +X, líquido −X) como
-- "débito interno". Errado: a API da Câmara está publicando a MAIORIA das
-- despesas assim (deputado 178929, 2018: 1.707 de 1.931 linhas; táxi,
-- combustível, escritório…), enquanto o arquivo anual da própria Câmara soma
-- positivo. O backfill gravou valores negativos por cima dos corretos em 2018
-- (e parte de 2019/2020) antes de ser cancelado.
--
-- NOT VALID: vale para linhas NOVAS já; as linhas invertidas existentes ficam
-- até o reparo (que as substitui) — sem isso o ALTER falharia.
-- =============================================================================

alter table despesa drop constraint despesa_identidade_valor;

alter table despesa add constraint despesa_identidade_valor check (
  valor_documento is null or valor_glosa is null or valor_liquido is null
  or (valor_documento - valor_glosa) = valor_liquido
) not valid;
