-- =============================================================================
-- Aquarius · presenca_publica cita a fonte da própria casa
-- =============================================================================
-- Achado 2026-12-09 (reconciliação de presenças): desde a 0019 a view fixava
-- source = 'camara.presenca' e source_url = API da Câmara também nas linhas do
-- Senado. Viola o princípio "todo dado cita fonte oficial": a frequência de um
-- senador era atribuída à Câmara. O Senado não publica lista de presença por
-- sessão; a presença é derivada do comparecimento nas votações nominais
-- (senado/presenca.py), então a fonte citada é o endpoint /votacao.
-- Mesma definição da 0039; só source/source_url passam a depender de casa.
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
     and vt.ocupacao <> 'licenciado'
   group by vt.profile_id, vt.casa
 )
 select pf.id as parlamentar_id, pf.nome as parlamentar_nome, pf.slug as parlamentar_slug,
        c.casa, coalesce(p.presencas, 0::bigint) as presencas, c.convocadas,
        null::integer as justificadas,
        case when c.convocadas > 0
             then round(100.0 * coalesce(p.presencas, 0::bigint)::numeric / c.convocadas::numeric, 1)
             else null::numeric end as percentual_presenca,
        case when c.casa = 'senado' then 'senado.presenca'
             else 'camara.presenca' end::text as source,
        case when c.casa = 'senado' then 'https://legis.senado.leg.br/dadosabertos/votacao'
             else 'https://dadosabertos.camara.leg.br/api/v2' end::text as source_url,
        coalesce(p.synced_at, now()) as synced_at
 from conv c
 join profiles pf on pf.id = c.perfil_id
 left join pres p on p.perfil_id = c.perfil_id and p.casa = c.casa
 where pf.tipo = 'parlamentar'::profile_tipo and c.convocadas > 0;
