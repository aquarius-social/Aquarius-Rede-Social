-- =============================================================================
-- Aquarius · 1 emenda de 2026 que SAIU da fonte → quarentena (com rastro)
-- =============================================================================
-- Reconciliação 2026-12-09 contra o download oficial do Portal (publicado em
-- 2026-12-07): 202671280011 (Bancada de Tocantins, R$ 18.373.946,00 empenhados,
-- pago 0, gravada em 2026-08-04) não existe no arquivo — em nenhum ano; a bancada
-- tem hoje só 0001–0010. Mesmo caso da 0036 (empenho provavelmente anulado):
-- manter o valor de agosto inflaria o total de 2026 acima da fonte.
-- Mesmo desenho da 0036: a linha vai INTEIRA para `quarentena` e só então sai.
-- Nada referencia `emenda`.
-- =============================================================================

insert into quarentena (fonte_chave, camada, dimensao, motivo, payload)
select 'transparencia.emendas', 'ouro', 'tempestividade',
       'Emenda ausente do download oficial de 2026-12-07 (empenho provavelmente anulado); '
       || 'valor de 2026-08-04 removido do total para não inflar acima da fonte.',
       to_jsonb(e)
from emenda e
where e.ano = 2026 and e.chave_fonte = '' and e.codigo_emenda = '202671280011';

delete from emenda e
where e.ano = 2026 and e.chave_fonte = '' and e.codigo_emenda = '202671280011'
  and exists (select 1 from quarentena q
              where q.fonte_chave = 'transparencia.emendas'
                and q.payload->>'codigo_emenda' = e.codigo_emenda);
