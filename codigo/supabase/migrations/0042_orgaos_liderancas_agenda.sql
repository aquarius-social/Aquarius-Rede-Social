-- =============================================================================
-- Aquarius · Comissões de cada parlamentar, lideranças e agenda do parlamentar
-- =============================================================================
-- Até 2026-12-03 as abas "Órgãos" e "Agenda" do perfil e "Lideranças" do partido
-- eram exemplo. Fontes oficiais:
--   • Câmara: `orgaosDeputados-L{leg}.csv` (membro, cargo, período, por legislatura).
--   • Senado: `/senador/{codigo}/comissoes` (participação, período).
--   • Lideranças (Câmara, Senado e Congresso): `/composicao/lideranca` do Senado —
--     só a composição ATUAL; a tabela é uma fotografia recarregada a cada rodada.
-- A AGENDA do parlamentar não tem fonte própria: é derivada — eventos (já
-- ingeridos) dos órgãos de que ele era membro NA DATA do evento (§4).
-- =============================================================================

create table if not exists orgao_membro (
  id              uuid primary key default gen_random_uuid(),
  casa            casa_legislativa not null,
  orgao_id_fonte  text not null,
  orgao_sigla     text,
  orgao_nome      text not null,
  perfil_id       uuid not null references profiles(id),
  cargo           text not null,           -- Titular, Suplente, Presidente, Relator…
  data_inicio     date not null,
  data_fim        date,                    -- nulo = participação vigente
  source          text not null,
  source_url      text not null,
  synced_at       timestamptz not null default now(),
  constraint orgao_membro_unico unique (casa, orgao_id_fonte, perfil_id, cargo, data_inicio)
);
create index if not exists orgao_membro_perfil_idx on orgao_membro (perfil_id);
create index if not exists orgao_membro_sigla_idx on orgao_membro (casa, orgao_sigla);
alter table orgao_membro enable row level security;

create table if not exists lideranca (
  id                 uuid primary key default gen_random_uuid(),
  codigo_fonte       text not null unique,
  casa               text not null,        -- CD (Câmara), SF (Senado), CN (Congresso)
  perfil_id          uuid references profiles(id),
  nome_parlamentar   text not null,
  tipo               text not null,        -- Líder…, Vice-líder…
  unidade            text,                 -- Liderança de Partido / Bloco / Governo…
  sigla_unidade      text,                 -- partido ou bloco liderado
  partido_filiacao   text,
  uf                 text,
  ordem_vice         int,
  data_designacao    date,
  source             text not null,
  source_url         text not null,
  synced_at          timestamptz not null default now()
);
create index if not exists lideranca_perfil_idx on lideranca (perfil_id);
create index if not exists lideranca_sigla_idx on lideranca (sigla_unidade);
alter table lideranca enable row level security;

create or replace view orgao_membro_publico as
select m.perfil_id as parlamentar_id, m.casa, m.orgao_id_fonte, m.orgao_sigla, m.orgao_nome,
       m.cargo, m.data_inicio, m.data_fim, (m.data_fim is null or m.data_fim >= current_date) as vigente,
       m.source, m.source_url, m.synced_at
from orgao_membro m;

create or replace view lideranca_publica as
select l.perfil_id as parlamentar_id, l.casa, l.nome_parlamentar, l.tipo, l.unidade, l.sigla_unidade,
       l.partido_filiacao, l.uf, l.ordem_vice, l.data_designacao, l.source, l.source_url, l.synced_at
from lideranca l;

-- Agenda do parlamentar = eventos dos órgãos de que era membro na data do evento.
create or replace view agenda_parlamentar_publica as
select distinct on (m.perfil_id, e.id)
       m.perfil_id as parlamentar_id, e.id as evento_id, e.casa, e.tipo, e.titulo,
       e.data_hora_inicio, e.data_hora_fim, e.situacao, e.orgao_sigla, e.orgao_nome,
       e.local, e.url, m.cargo as cargo_no_orgao, e.source, e.source_url, e.synced_at
from orgao_membro m
join evento e on e.casa = m.casa and e.orgao_sigla = m.orgao_sigla
            and e.data_hora_inicio::date >= m.data_inicio
            and (m.data_fim is null or e.data_hora_inicio::date <= m.data_fim);

grant select on orgao_membro_publico, lideranca_publica, agenda_parlamentar_publica to anon, authenticated;
