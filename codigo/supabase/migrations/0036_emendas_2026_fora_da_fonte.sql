-- =============================================================================
-- Aquarius · 14 emendas de 2026 que SAÍRAM da fonte → quarentena (com rastro)
-- =============================================================================
-- Conciliação 2026-12-03 contra o download oficial do Portal (26/11): em 2018–2025
-- os códigos do banco e da fonte batem 1 a 1; em 2026 o banco tinha 14 emendas a
-- mais (R$ 8.037.704,90 empenhados, todas com pago 0, gravadas em 2026-08-04 pela
-- API) que NÃO existem no arquivo — nem em outro ano. O arquivo não lista emenda
-- com empenho zerado (0 de 5.988 em 2026), então a leitura mais provável é empenho
-- anulado depois de agosto. Manter o valor de agosto seria dado VENCIDO — pior que
-- ausente (§1) — e inflaria o total de 2026 acima da fonte.
--
-- Não apaga às cegas: cada linha vai INTEIRA para `quarentena` (payload jsonb com o
-- código + motivo), e só então sai de `emenda`. Reversível. Os códigos são listados
-- explicitamente (chave natural, não id gerado).
--
-- `quarentena.fonte_chave` referencia `registro_fonte`, que estava VAZIO (a
-- quarentena nunca tinha sido usada no banco). Cadastra a fonte das emendas com a
-- mesma chave do código (`transparencia.emendas`) e dados factuais do Portal.
-- =============================================================================

insert into registro_fonte (chave, nome, base_url, area, volatilidade, cadencia_horas,
                            janela_movel_dias, canario_path, ativo)
select 'transparencia.emendas', 'Portal da Transparência — Emendas parlamentares',
       'https://portaldatransparencia.gov.br/download-de-dados/emendas-parlamentares/UNICO',
       'F', 'lenta', 168, 0, null, true
where not exists (select 1 from registro_fonte where chave = 'transparencia.emendas');

insert into quarentena (fonte_chave, camada, dimensao, motivo, payload)
select 'transparencia.emendas', 'ouro', 'tempestividade',
       'Emenda ausente do download oficial de 2026-11-26 (empenho provavelmente anulado); '
       || 'valor de 2026-08-04 removido do total para não inflar acima da fonte.',
       to_jsonb(e)
from emenda e
where e.ano = 2026 and e.chave_fonte = ''
  and e.codigo_emenda in ('202614110020','202620830002','202627150014','202628550011',
    '202630450009','202630910005','202637580009','202639840020','202640360009',
    '202643300017','202643610007','202643660025','202644350001','202645590005');

delete from emenda e
where e.ano = 2026 and e.chave_fonte = ''
  and e.codigo_emenda in ('202614110020','202620830002','202627150014','202628550011',
    '202630450009','202630910005','202637580009','202639840020','202640360009',
    '202643300017','202643610007','202643660025','202644350001','202645590005')
  and exists (select 1 from quarentena q
              where q.fonte_chave = 'transparencia.emendas'
                and q.payload->>'codigo_emenda' = e.codigo_emenda);
