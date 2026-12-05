-- =============================================================================
-- Aquarius · despesa: remove as CÓPIAS presas em perfis-sombra — 2026-12-05
-- =============================================================================
-- Perfil-sombra = perfil de parlamentar (source camara.deputados) que PERDEU o
-- id da Câmara: o upsert por slug (nome+id) criava perfil novo quando o nome do
-- mesmo deputado mudava entre fontes ("DAGOBERTO" × "Dagoberto Nogueira") e o
-- id_externo migrava para ele (causa corrigida no código, PR #52). O perfil
-- verdadeiro é o que hoje detém o id da Câmara que está no FIM do slug da
-- sombra (2 sinais: mesmo id da fonte + mesmo documento).
--
-- Remove SÓ a despesa da sombra que tem cópia EXATA no perfil verdadeiro
-- (mesmo ano, mês, documento, parcela e valor líquido). Medido antes de aplicar:
--   36.448 linhas · R$ 48,9 mi (2018–2026), em 38 perfis-sombra.
-- As ~14,9 mil linhas da sombra SEM cópia (R$ 13,4 mi) FICAM — decisão à parte
-- (mover para o perfil verdadeiro e deixar a recarga do arquivo anual podar).
-- Votos, mandatos, discursos etc. das sombras também ficam (fusão à parte).
-- Idempotente: rodar de novo não acha mais cópias.
-- =============================================================================

with sombra as (
  select p.id as sombra_id, c.profile_id as verdadeiro_id
  from profiles p
  join id_externo c
    on c.sistema = 'camara'
   and c.identificador = substring(p.slug from '-(\d+)$')
  where p.tipo = 'parlamentar'
    and p.source = 'camara.deputados'
    and c.profile_id <> p.id
    and not exists (select 1 from id_externo e
                    where e.profile_id = p.id and e.sistema = 'camara')
)
delete from despesa d
using sombra s
where d.perfil_id = s.sombra_id
  and d.source = 'camara.despesas'
  and exists (
    select 1 from despesa x
    where x.perfil_id = s.verdadeiro_id
      and x.source = 'camara.despesas'
      and x.ano = d.ano and x.mes = d.mes
      and x.cod_documento = d.cod_documento
      and x.parcela = d.parcela
      and x.valor_liquido = d.valor_liquido
  );
