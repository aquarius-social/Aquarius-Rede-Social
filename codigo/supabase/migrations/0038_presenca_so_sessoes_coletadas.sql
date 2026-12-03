-- =============================================================================
-- Aquarius · Presença: sessão SEM lista coletada não conta como falta
-- =============================================================================
-- Achado 2026-12-03: 62 sessões da Câmara estavam no banco sem nenhum registro de
-- presença coletado (as recentes porque a presença ainda não foi ingerida; outras
-- porque a fonte não publicou a lista). A `presenca_publica` (0019) e a
-- `presenca_mensal_publica` (0037) as contavam como CONVOCADAS — ou seja, como
-- falta de todos os deputados (dezembro/2026 aparecia com 0%). Isso é o modo de
-- falha nº 10 da Metodologia: ausência concluída de amostra.
-- Regra nova: só entram como convocadas as sessões cuja lista de presença existe
-- no banco. Mesmas colunas; não editamos 0019/0037 (padrão da 0003).
-- =============================================================================

create or replace view presenca_publica as
 with pres as (
   select pr.perfil_id, s.casa, count(*) as presencas, max(pr.synced_at) as synced_at
   from presenca pr join sessao s on s.id = pr.sessao_id
   where pr.presente
   group by pr.perfil_id, s.casa
 ), conv as (
   select vt.profile_id as perfil_id, vt.casa, count(distinct s.id) as convocadas
   from vinculo_temporal vt
   join sessao s on s.casa = vt.casa and s.data_hora is not null and s.data_hora::date <@ vt.vigencia
   where exists (select 1 from presenca px where px.sessao_id = s.id)
   group by vt.profile_id, vt.casa
 )
 select pf.id as parlamentar_id, pf.nome as parlamentar_nome, pf.slug as parlamentar_slug,
        c.casa, coalesce(p.presencas, 0::bigint) as presencas, c.convocadas,
        null::integer as justificadas,
        case when c.convocadas > 0
             then round(100.0 * coalesce(p.presencas, 0::bigint)::numeric / c.convocadas::numeric, 1)
             else null::numeric end as percentual_presenca,
        'camara.presenca'::text as source,
        'https://dadosabertos.camara.leg.br/api/v2'::text as source_url,
        coalesce(p.synced_at, now()) as synced_at
 from conv c
 join profiles pf on pf.id = c.perfil_id
 left join pres p on p.perfil_id = c.perfil_id and p.casa = c.casa
 where pf.tipo = 'parlamentar'::profile_tipo and c.convocadas > 0;

create or replace function presenca_mensal_publica(p_parlamentar uuid, p_meses int default 12)
returns table (mes date, casa text, presencas int, convocadas int, percentual numeric)
language sql stable security definer set search_path = public as $$
  with inicio as (
    select (date_trunc('month', now()) - make_interval(months => greatest(p_meses, 1) - 1))::date as d
  ),
  conv as (
    select date_trunc('month', s.data_hora)::date as mes, s.casa::text as casa,
           count(distinct s.id)::int as convocadas
    from vinculo_temporal vt
    join sessao s on s.casa = vt.casa and s.data_hora is not null
                 and s.data_hora::date <@ vt.vigencia
    where vt.profile_id = p_parlamentar and s.data_hora >= (select d from inicio)
      and exists (select 1 from presenca px where px.sessao_id = s.id)
    group by 1, 2
  ),
  pres as (
    select date_trunc('month', s.data_hora)::date as mes, s.casa::text as casa,
           count(*)::int as presencas
    from presenca pr join sessao s on s.id = pr.sessao_id
    where pr.perfil_id = p_parlamentar and pr.presente
      and s.data_hora >= (select d from inicio)
    group by 1, 2
  )
  select c.mes, c.casa, coalesce(p.presencas, 0), c.convocadas,
         round(100.0 * coalesce(p.presencas, 0) / c.convocadas, 1)
  from conv c left join pres p using (mes, casa)
  where c.convocadas > 0
  order by c.mes, c.casa;
$$;
