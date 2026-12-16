-- 0064 — Feed, fase A: post, perfis do post e revisão editorial.
--
-- Princípios (CLAUDE.md) que esta migration torna regra de banco, não convenção:
--   1. Todo post cita fonte oficial: source + source_url + synced_at NOT NULL.
--   5. confianca_ia < 0.65 OU nula → revisão humana antes de publicar. O freio
--      é um trigger: post que exige revisão só vira 'publicado' se houver uma
--      decisão 'aprovado' em editorial_review. Nem o service role passa por cima.
--
-- Fase A: posts gerados por MODELO DE TEXTO (sem IA) a partir de votações
-- nominais de plenário; entram com confianca_ia nula → todos revisados.

create type post_tipo as enum (
  'acontecendo', 'proposicao', 'votacao', 'emenda', 'discurso', 'agenda', 'tramitacao', 'relatorio');

create type post_status as enum (
  'rascunho', 'revisao', 'agendado', 'publicado', 'retratado', 'recusado');

create table post (
  id            uuid primary key default gen_random_uuid(),
  tipo          post_tipo not null,
  titulo        text not null check (length(btrim(titulo)) > 0),
  corpo         text not null check (length(btrim(corpo)) > 0),
  -- Ato oficial que originou o post. Um post por ato (idempotência do gerador).
  origem_tipo   text not null,
  origem_id     uuid not null,
  status        post_status not null default 'revisao',
  -- Nula = não calculada (ex.: modelo de texto). NUNCA 0 como sentinela.
  confianca_ia  numeric(4,3) check (confianca_ia is null or confianca_ia between 0 and 1),
  -- Quem escreveu: 'modelo:votacao_v1', 'prometeus:...'. Auditoria do texto.
  gerador       text not null,
  source        text not null,
  source_url    text not null check (source_url ~ '^https://'),
  synced_at     timestamptz not null,
  gerado_em     timestamptz not null default now(),
  publicado_em  timestamptz,
  -- Data do fato (ordena o feed pelo acontecimento, não pela geração).
  data_fato     timestamptz not null,
  unique (origem_tipo, origem_id),
  check ((status = 'publicado') = (publicado_em is not null) or status = 'retratado')
);

create index post_publicado_idx on post (data_fato desc) where status = 'publicado';
create index post_fila_idx on post (gerado_em) where status = 'revisao';

-- Perfis vinculados, com papel (o "Seguindo" e a aba Feed do perfil dependem disto).
create table post_perfil (
  post_id   uuid not null references post(id) on delete cascade,
  perfil_id uuid not null references profiles(id) on delete cascade,
  papel     text not null check (papel in (
    'autoria','coautoria','relatoria','votou_a_favor','votou_contra','absteve_se',
    'discursou','autoria_emenda','organiza','participa','citado')),
  ordem     int not null default 0,
  primary key (post_id, perfil_id, papel)
);

create index post_perfil_perfil_idx on post_perfil (perfil_id);

-- Decisões editoriais (histórico; a última decide).
create table editorial_review (
  id         uuid primary key default gen_random_uuid(),
  post_id    uuid not null references post(id) on delete cascade,
  revisor_id uuid not null references auth.users(id),
  decisao    text not null check (decisao in ('aprovado', 'recusado', 'retratado')),
  motivo     text,
  criado_em  timestamptz not null default now(),
  check (decisao = 'aprovado' or length(btrim(coalesce(motivo, ''))) > 0)
);

create index editorial_review_post_idx on editorial_review (post_id, criado_em desc);

-- O freio: publicar exige aprovação humana quando a confiança é nula ou < 0.65.
create or replace function _post_freio_editorial() returns trigger
language plpgsql set search_path = public as $$
begin
  if new.status = 'publicado' and (tg_op = 'INSERT' or old.status is distinct from 'publicado') then
    if (new.confianca_ia is null or new.confianca_ia < 0.65) and not exists (
      select 1 from editorial_review r
      where r.post_id = new.id and r.decisao = 'aprovado'
        and r.criado_em = (select max(r2.criado_em) from editorial_review r2 where r2.post_id = new.id)
    ) then
      raise exception 'post % exige revisão humana antes de publicar (confiança %)',
        new.id, coalesce(new.confianca_ia::text, 'nula') using errcode = '42501';
    end if;
    new.publicado_em := coalesce(new.publicado_em, now());
  end if;
  return new;
end $$;

create trigger post_freio_editorial before insert or update of status on post
  for each row execute function _post_freio_editorial();

-- Ação do admin: aprovar (publica), recusar ou retratar. Uma chamada, atômica.
create or replace function revisar_post(p_post_id uuid, p_decisao text, p_motivo text default null)
returns post_status
language plpgsql security definer set search_path = public as $$
declare
  atual post_status;
  novo  post_status;
begin
  perform _exige_admin();
  select status into atual from post where id = p_post_id for update;
  if atual is null then
    raise exception 'post % não existe', p_post_id using errcode = 'P0002';
  end if;
  if p_decisao in ('aprovado', 'recusado') and atual <> 'revisao' then
    raise exception 'post % não está em revisão (está %)', p_post_id, atual using errcode = '22023';
  end if;
  if p_decisao = 'retratado' and atual <> 'publicado' then
    raise exception 'só se retrata post publicado (está %)', atual using errcode = '22023';
  end if;
  insert into editorial_review (post_id, revisor_id, decisao, motivo)
  values (p_post_id, auth.uid(), p_decisao, nullif(btrim(p_motivo), ''));
  novo := case p_decisao when 'aprovado' then 'publicado'::post_status
                         when 'recusado' then 'recusado'::post_status
                         else 'retratado'::post_status end;
  update post set status = novo where id = p_post_id;
  return novo;
end $$;

-- Fila do admin (posts em revisão, com perfis principais).
create or replace function admin_fila_editorial(p_limite int default 100)
returns table (id uuid, tipo post_tipo, titulo text, corpo text, status post_status,
               confianca_ia numeric, gerador text, source_url text, data_fato timestamptz,
               gerado_em timestamptz, n_perfis bigint)
language plpgsql stable security definer set search_path = public as $$
begin
  perform _exige_admin();
  return query
  select p.id, p.tipo, p.titulo, p.corpo, p.status, p.confianca_ia, p.gerador, p.source_url,
         p.data_fato, p.gerado_em, (select count(*) from post_perfil pp where pp.post_id = p.id)
  from post p where p.status = 'revisao'
  order by p.data_fato desc limit greatest(1, least(p_limite, 500));
end $$;

revoke all on function revisar_post(uuid, text, text), admin_fila_editorial(int) from public, anon;
grant execute on function revisar_post(uuid, text, text), admin_fila_editorial(int) to authenticated;

-- RLS: público lê só o publicado; admin lê tudo; escrita só service role / funções.
alter table post enable row level security;
alter table post_perfil enable row level security;
alter table editorial_review enable row level security;

create policy post_le_publicado on post for select to anon, authenticated
  using (status = 'publicado' or is_admin());
create policy post_perfil_le on post_perfil for select to anon, authenticated
  using (exists (select 1 from post p where p.id = post_id and (p.status = 'publicado' or is_admin())));
create policy editorial_review_admin on editorial_review for select to authenticated
  using (is_admin());

revoke insert, update, delete on post, post_perfil, editorial_review from anon, authenticated;
grant select on post, post_perfil to anon, authenticated;
grant select on editorial_review to authenticated;
