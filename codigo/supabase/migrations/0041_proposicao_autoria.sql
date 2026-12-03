-- =============================================================================
-- Aquarius · Autoria de proposições (Câmara + Senado)
-- =============================================================================
-- Até 2026-12-03 a base tinha as proposições mas NÃO quem as apresentou — o perfil
-- do parlamentar mostrava uma lista de exemplo. Fontes:
--   • Câmara: arquivo oficial `proposicoesAutores-{ano}.csv` (um por ano, com
--     idDeputadoAutor, ordemAssinatura, proponente).
--   • Senado: `/processo/{idProcesso}` → `autoria[]` (codigoParlamentar, ordem).
-- Autor parlamentar é resolvido ao PERFIL pelo id_externo da casa (§6). Autor que
-- não é parlamentar (Poder Executivo, Senado como órgão, comissão…) fica com
-- `perfil_id` nulo e o nome como a fonte publica — não se inventa pessoa.
-- =============================================================================

create table if not exists proposicao_autoria (
  id             uuid primary key default gen_random_uuid(),
  proposicao_id  uuid not null references proposicao(id) on delete cascade,
  ordem          int  not null,              -- ordem de assinatura na fonte
  perfil_id      uuid references profiles(id),
  autor_nome     text not null,
  tipo_autor     text,                       -- ex.: Deputado(a), Senador(a), Poder Executivo
  partido_sigla_na_epoca text,
  uf             text,
  proponente     boolean,                    -- Câmara: 1 = proponente; Senado: ordem 1
  source         text not null,
  source_url     text not null,
  synced_at      timestamptz not null default now(),
  constraint proposicao_autoria_unica unique (proposicao_id, ordem)
);

create index if not exists proposicao_autoria_perfil_idx on proposicao_autoria (perfil_id);

alter table proposicao_autoria enable row level security;

comment on table proposicao_autoria is
  'Autores de cada proposição (Câmara: proposicoesAutores CSV; Senado: /processo autoria). perfil_id só para autor parlamentar resolvido.';

-- Camada ouro: autoria + dados da proposição, para "Proposições do parlamentar".
create or replace view proposicao_autoria_publica as
select a.proposicao_id, a.ordem, a.perfil_id as parlamentar_id, a.autor_nome, a.tipo_autor,
       a.partido_sigla_na_epoca, a.uf, a.proponente,
       p.casa_origem, p.identificador, p.tipo, p.numero, p.ano, p.ementa, p.tema,
       p.situacao, p.data_apresentacao, p.inteiro_teor_url,
       a.source, a.source_url, a.synced_at
from proposicao_autoria a
join proposicao p on p.id = a.proposicao_id;

grant select on proposicao_autoria_publica to anon, authenticated;
