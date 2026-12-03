-- =============================================================================
-- Aquarius · Leituras REAIS do admin (substituem os números de demonstração)
-- =============================================================================
-- Até 2026-12-03 o admin mostrava números inventados (DAU 18,4K, 165.722 membros…).
-- O que o banco tem de verdade e o admin passa a ler:
--   • contas (auth.users): total, novos, acessos recentes — só agregados;
--   • "seguir" (follows): totais e perfis mais seguidos;
--   • equipe (admin_roles + e-mail do auth.users);
--   • quarentena (dados retidos pelo portão de qualidade);
--   • saúde da ingestão: registros e última sincronização por área.
-- Tudo atrás de is_admin(): função SECURITY DEFINER que recusa quem não é admin.
-- O que NÃO existe no banco (posts, stories, denúncias, analytics de uso,
-- telemetria do Prometeus, DaaS) não ganha função — a tela diz "não medido".
-- =============================================================================

-- Saúde por área. max(synced_at) nas tabelas grandes custa ~11 s (sem índice),
-- então fica numa view MATERIALIZADA, recalculada junto com os indicadores
-- depois de cada ingestão (atualizar_indicadores).
create materialized view if not exists admin_saude_base as
select * from (values
  ('despesas',    'despesa',            (select count(*) from despesa),            (select max(synced_at) from despesa)),
  ('emendas',     'emenda',             (select count(*) from emenda),             (select max(synced_at) from emenda)),
  ('eventos',     'evento',             (select count(*) from evento),             (select max(synced_at) from evento)),
  ('orgaos',      'orgao_membro',       (select count(*) from orgao_membro),       (select max(synced_at) from orgao_membro)),
  ('liderancas',  'lideranca',          (select count(*) from lideranca),          (select max(synced_at) from lideranca)),
  ('perfis',      'profiles',           (select count(*) from profiles),           (select max(synced_at) from profiles)),
  ('proposicoes', 'proposicao',         (select count(*) from proposicao),         (select max(synced_at) from proposicao)),
  ('autorias',    'proposicao_autoria', (select count(*) from proposicao_autoria), (select max(synced_at) from proposicao_autoria)),
  ('tramitacoes', 'tramitacao',         (select count(*) from tramitacao),         (select max(synced_at) from tramitacao)),
  ('votacoes',    'votacao',            (select count(*) from votacao),            (select max(synced_at) from votacao)),
  ('votos',       'voto_nominal',       (select count(*) from voto_nominal),       (select max(synced_at) from voto_nominal)),
  ('presenca',    'presenca',           (select count(*) from presenca),           (select max(synced_at) from presenca)),
  ('discursos',   'discurso',           (select count(*) from discurso),           (select max(synced_at) from discurso))
) as t(area, tabela, registros, ultimo_sync), (select now() as medido_em) m;

create unique index if not exists admin_saude_base_area on admin_saude_base (area);
revoke all on admin_saude_base from anon, authenticated;

-- Recalcula também a saúde (mesma chamada que o workflow já faz). O timeout do
-- PostgREST (8 s, herdado do authenticator) não cabe as duas MVs: ~10–20 s.
create or replace function atualizar_indicadores() returns void
language sql security definer set search_path = public set statement_timeout = '180s' as $$
  refresh materialized view concurrently alinhamento_base;
  refresh materialized view concurrently admin_saude_base;
$$;

create or replace function _exige_admin() returns void
language plpgsql stable security definer set search_path = public as $$
begin
  if not is_admin() then
    raise exception 'acesso restrito a administradores' using errcode = '42501';
  end if;
end $$;

create or replace function admin_saude_pipelines()
returns table (area text, tabela text, registros bigint, ultimo_sync timestamptz, medido_em timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin
  perform _exige_admin();
  return query select s.area, s.tabela, s.registros, s.ultimo_sync, s.medido_em from admin_saude_base s;
end $$;

-- Agregados de contas e "seguir". Só contagens — nenhum dado pessoal.
create or replace function admin_painel() returns jsonb
language plpgsql stable security definer set search_path = public, auth as $$
declare r jsonb;
begin
  perform _exige_admin();
  select jsonb_build_object(
    'contas',            (select count(*) from auth.users),
    'contas_confirmadas',(select count(*) from auth.users where email_confirmed_at is not null or phone_confirmed_at is not null),
    'novas_7d',          (select count(*) from auth.users where created_at >= now() - interval '7 days'),
    'novas_30d',         (select count(*) from auth.users where created_at >= now() - interval '30 days'),
    'acessaram_7d',      (select count(*) from auth.users where last_sign_in_at >= now() - interval '7 days'),
    'acessaram_30d',     (select count(*) from auth.users where last_sign_in_at >= now() - interval '30 days'),
    'seguir_total',      (select count(*) from follows),
    'contas_que_seguem', (select count(distinct user_id) from follows),
    'admins',            (select count(*) from admin_roles),
    'quarentena_aberta', (select count(*) from quarentena where not resolvido),
    'quarentena_total',  (select count(*) from quarentena)
  ) into r;
  return r;
end $$;

-- Novas contas por dia (série para o gráfico), últimos p_dias.
create or replace function admin_contas_por_dia(p_dias int default 30)
returns table (dia date, novas bigint, acessos bigint)
language plpgsql stable security definer set search_path = public, auth as $$
begin
  perform _exige_admin();
  return query
  select d::date,
         (select count(*) from auth.users u where u.created_at::date = d::date),
         (select count(*) from auth.users u where u.last_sign_in_at::date = d::date)
  from generate_series(current_date - (greatest(1, least(p_dias, 365)) - 1), current_date, interval '1 day') d
  order by 1;
end $$;

-- Perfis mais seguidos (por tipo: parlamentar, partido, tema…).
create or replace function admin_mais_seguidos(p_limite int default 10)
returns table (tipo text, ref_id text, rotulo text, seguidores bigint)
language plpgsql stable security definer set search_path = public as $$
begin
  perform _exige_admin();
  return query
  select f.tipo, f.ref_id, max(f.rotulo), count(*)
  from follows f group by f.tipo, f.ref_id
  order by count(*) desc, max(f.rotulo) limit greatest(1, least(p_limite, 100));
end $$;

-- Equipe: quem está em admin_roles, com e-mail e último acesso.
create or replace function admin_equipe()
returns table (user_id uuid, email text, papel text, criado_em timestamptz, ultimo_acesso timestamptz)
language plpgsql stable security definer set search_path = public, auth as $$
begin
  perform _exige_admin();
  return query
  select a.user_id, u.email::text, a.papel, a.criado_em, u.last_sign_in_at
  from admin_roles a left join auth.users u on u.id = a.user_id
  order by a.criado_em;
end $$;

-- Quarentena (portão de qualidade, §5): o que foi retido e por quê.
create or replace function admin_quarentena(p_limite int default 100)
returns table (id uuid, fonte_chave text, camada text, dimensao text, motivo text,
               payload jsonb, resolvido boolean, criado_em timestamptz)
language plpgsql stable security definer set search_path = public as $$
begin
  perform _exige_admin();
  return query
  select q.id, q.fonte_chave, q.camada, q.dimensao, q.motivo, q.payload, q.resolvido, q.criado_em
  from quarentena q order by q.resolvido, q.criado_em desc limit greatest(1, least(p_limite, 500));
end $$;

revoke all on function _exige_admin(), admin_saude_pipelines(), admin_painel(),
  admin_contas_por_dia(int), admin_mais_seguidos(int), admin_equipe(), admin_quarentena(int)
  from public, anon;
grant execute on function admin_saude_pipelines(), admin_painel(), admin_contas_por_dia(int),
  admin_mais_seguidos(int), admin_equipe(), admin_quarentena(int) to authenticated;
