-- =============================================================================
-- Aquarius · despesa: identidade de valor aceita débito interno (2026-12-04)
-- =============================================================================
-- A Câmara publica débitos internos (ramal, celular funcional, Correios) com
-- documento POSITIVO e líquido NEGATIVO de mesmo módulo (16,34 → −16,34). São
-- cobranças legítimas contra a cota. A regra do coletor foi ajustada (PR #41);
-- esta migration alinha a constraint do banco, que recusava a linha e abortava
-- o ano inteiro do backfill. O MÓDULO continua tendo de bater.
-- =============================================================================

alter table despesa drop constraint despesa_identidade_valor;

alter table despesa add constraint despesa_identidade_valor check (
  valor_documento is null or valor_glosa is null or valor_liquido is null
  or (valor_documento - valor_glosa) = valor_liquido
  or (valor_documento - valor_glosa) = -valor_liquido
);
