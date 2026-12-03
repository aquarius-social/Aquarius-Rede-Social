-- =============================================================================
-- Aquarius · Indicadores calculados para o perfil e o partido (fim dos placeholders)
-- =============================================================================
-- Até 2026-12-03 o app mostrava KPIs FIXOS de protótipo (presença 92,4%, "aliado"
-- 89%, coesão 89%…) porque nada no banco os calculava — embora votos nominais
-- (1,34 mi) e presenças (528 mil) já estivessem ingeridos. Esta migration calcula
-- a partir do dado oficial; nada é estimado.
--
-- ALINHAMENTO PARTIDÁRIO: em cada votação nominal ABERTA, a "posição do partido"
-- é a opção (sim/não/abstenção/obstrução) mais votada pelos membros daquele
-- partido NA ÉPOCA do voto (`partido_sigla_na_epoca`, §4 — identidade na data do
-- fato). O parlamentar está alinhado quando votou igual. Ficam FORA (não há
-- posição definida, não se inventa uma): votação secreta, ausência, empate na
-- opção mais votada, e bancada com menos de 3 votantes naquela votação.
-- COESÃO do partido = total de votos alinhados ÷ total de votos dos membros.
--
-- Materializado (1,3 mi votos × janela por votação/partido é caro para calcular a
-- cada abertura de tela). `atualizar_indicadores()` recalcula; a ingestão chama.
-- =============================================================================

create materialized view if not exists alinhamento_base as
with v as (
  select vn.votacao_id, vn.perfil_id, vn.voto::text as voto,
         vn.partido_sigla_na_epoca as partido, vt.casa,
         extract(year from vt.data_hora)::int as ano, vt.data_hora
  from voto_nominal vn
  join votacao vt on vt.id = vn.votacao_id
  where vn.voto in ('sim', 'nao', 'abstencao', 'obstrucao')
    and not coalesce(vt.secreta, false)
    and vn.partido_sigla_na_epoca is not null
),
contagem as (
  select votacao_id, partido, voto, count(*) as n,
         sum(count(*)) over (partition by votacao_id, partido) as total
  from v group by votacao_id, partido, voto
),
topo as (
  select votacao_id, partido, voto, total,
         rank() over (partition by votacao_id, partido order by n desc) as r
  from contagem
),
posicao as (
  select votacao_id, partido, min(voto) as voto
  from topo
  where r = 1 and total >= 3
  group by votacao_id, partido
  having count(*) = 1            -- empate na opção mais votada → sem posição
)
select v.perfil_id as parlamentar_id, v.partido, v.casa, v.ano,
       count(*)::int as votacoes,
       count(*) filter (where v.voto = p.voto)::int as alinhados,
       min(v.data_hora)::date as desde,
       max(v.data_hora)::date as ate
from v
join posicao p on p.votacao_id = v.votacao_id and p.partido = v.partido
group by v.perfil_id, v.partido, v.casa, v.ano;

create unique index if not exists alinhamento_base_uk
  on alinhamento_base (parlamentar_id, partido, casa, ano);

-- Por parlamentar e casa (todas as votações 2018–2026, cada uma no partido da época).
create or replace view alinhamento_partidario_publico as
select b.parlamentar_id, b.casa,
       sum(b.votacoes)::int as votacoes,
       sum(b.alinhados)::int as alinhados,
       round(100.0 * sum(b.alinhados) / nullif(sum(b.votacoes), 0), 1) as percentual,
       min(b.desde) as desde, max(b.ate) as ate,
       'derivado: voto_nominal (Câmara/Senado)'::text as source
from alinhamento_base b
group by b.parlamentar_id, b.casa;

-- Por partido (sigla na época), casa e ano.
create or replace view coesao_partidaria_publica as
select b.partido, b.casa, b.ano,
       count(distinct b.parlamentar_id)::int as parlamentares,
       sum(b.votacoes)::int as votos,
       sum(b.alinhados)::int as alinhados,
       round(100.0 * sum(b.alinhados) / nullif(sum(b.votacoes), 0), 1) as percentual,
       'derivado: voto_nominal (Câmara/Senado)'::text as source
from alinhamento_base b
group by b.partido, b.casa, b.ano;

grant select on alinhamento_partidario_publico, coesao_partidaria_publica to anon, authenticated;

-- Presença mês a mês: mesma regra da `presenca_publica` (convocadas = sessões da
-- casa dentro da vigência do mandato; presenças = registros presentes), por mês.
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

grant execute on function presenca_mensal_publica(uuid, int) to anon, authenticated;

-- Recalcular depois da ingestão (só o service_role chama).
create or replace function atualizar_indicadores()
returns void language sql security definer set search_path = public as $$
  refresh materialized view concurrently alinhamento_base;
$$;
revoke all on function atualizar_indicadores() from public, anon, authenticated;
grant execute on function atualizar_indicadores() to service_role;
