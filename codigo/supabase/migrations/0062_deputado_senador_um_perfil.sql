-- =============================================================================
-- 0062 — a mesma pessoa como deputado e senador vira UM perfil — 2026-12-15
-- =============================================================================
-- 45 pessoas têm um perfil de deputado (id_externo camara) e outro de senador
-- (id_externo senado), sem ligação: a trajetória aparecia partida ao meio
-- (Rodrigo Pacheco deputado até 2019 num perfil, senador no outro).
--
-- Como os pares foram achados (não por nome — há homônimos: Bebeto, Pedro Chaves):
--   * Câmara: `deputados.csv` oficial (nomeCivil, dataNascimento), 2026-12-15;
--   * Senado: nome_civil e data_nascimento já gravados no perfil;
--   * 44 pares com NOME CIVIL + NASCIMENTO idênticos (normalizado sem acento);
--   * 1 par com nascimento idêntico e nome civil com um nome a mais na Câmara:
--     José Medeiros — "José Antônio Medeiros" × "JOSE ANTONIO DOS SANTOS
--     MEDEIROS", 19/03/1970 (deputado 204472, senador 5112).
-- A lista vai por identificador da fonte (estável), não por uuid.
--
-- Qual perfil fica: o do mandato que termina mais tarde (o cargo atual ou o
-- último); empate → o de deputado. O outro é absorvido: tudo o que o referencia
-- muda de dono (inclusive o id_externo — os dois códigos passam a apontar para
-- o mesmo perfil, e a coleta, que resolve pelo id_externo, segue nele). Nome
-- civil, nascimento, naturalidade e foto que faltam no que fica vêm do absorvido.
-- O slug do absorvido deixa de existir.
--
-- Travas: aborta se algum par não resolver nas duas casas, se o mesmo perfil
-- aparecer em dois pares, se o que fica já tiver despesa da mesma fonte do
-- absorvido (contaria em dobro) ou se sobrar referência ao absorvido.
-- =============================================================================

create temp table _par_fonte (sen text, dep text) on commit drop;
insert into _par_fonte values
  ('1186','73483'),('22','160649'),('3366','220599'),('3695','74858'),('3811','74044'),
  ('391','74646'),('453','74812'),('4545','131943'),('4575','139285'),('4593','141533'),
  ('4639','141335'),('4642','141422'),('4694','141535'),('4768','4930'),('4770','4931'),
  ('4811','151208'),('5006','107283'),('5048','178933'),('5150','220638'),('5257','160654'),
  ('5350','160509'),('5376','160565'),('5385','81232'),('5386','160639'),('5411','167493'),
  ('5422','167722'),('5531','234406'),('5554','178834'),('5666','178826'),('5672','178836'),
  ('5718','178883'),('5732','178897'),('5736','178901'),('5748','178913'),('5783','178949'),
  ('5793','178959'),('5837','101309'),('6018','221378'),('6112','204405'),('612','74454'),
  ('674','74449'),('710','74470'),('742','74460'),('751','74833'),('5112','204472');

create temp table _sombra on commit drop as
with par as (
  select s.profile_id sp, d.profile_id dp,
         coalesce((select max(upper(vigencia)) from vinculo_temporal where profile_id = s.profile_id), '-infinity'::date) s_fim,
         coalesce((select max(upper(vigencia)) from vinculo_temporal where profile_id = d.profile_id), '-infinity'::date) d_fim
  from _par_fonte f
  join id_externo s on s.sistema = 'senado' and s.identificador = f.sen
  join id_externo d on d.sistema = 'camara' and d.identificador = f.dep
  where s.profile_id <> d.profile_id
)
select case when s_fim > d_fim then dp else sp end as sid,   -- absorvido
       case when s_fim > d_fim then sp else dp end as vid    -- fica
from par;
analyze _sombra;

do $$
begin
  if (select count(*) from _sombra) <> 45 then
    raise exception '0062: esperava 45 pares resolvidos, achei %', (select count(*) from _sombra);
  end if;
  if (select count(distinct x) from (select sid x from _sombra union all select vid from _sombra) u) <> 90 then
    raise exception '0062: um perfil aparece em mais de um par';
  end if;
  if exists (select 1 from _sombra s
             join despesa d on d.perfil_id = s.vid
             where d.source in (select x.source from despesa x where x.perfil_id = s.sid)) then
    raise exception '0062: o perfil que fica já tem despesa da mesma fonte — mover contaria em dobro';
  end if;
end $$;

-- dados biográficos que faltam no que fica
update profiles v set
  nome_civil             = coalesce(v.nome_civil, a.nome_civil),
  data_nascimento        = coalesce(v.data_nascimento, a.data_nascimento),
  naturalidade_municipio = coalesce(v.naturalidade_municipio, a.naturalidade_municipio),
  naturalidade_uf        = coalesce(v.naturalidade_uf, a.naturalidade_uf),
  foto_url               = coalesce(v.foto_url, a.foto_url),
  ativo                  = v.ativo or a.ativo
from _sombra s join profiles a on a.id = s.sid
where v.id = s.vid;

update id_externo e set profile_id = s.vid from _sombra s where e.profile_id = s.sid;
update despesa d    set perfil_id  = s.vid from _sombra s where d.perfil_id  = s.sid;

delete from voto_nominal v using _sombra s
where v.perfil_id = s.sid
  and exists (select 1 from voto_nominal x where x.votacao_id = v.votacao_id and x.perfil_id = s.vid);
update voto_nominal v set perfil_id = s.vid from _sombra s where v.perfil_id = s.sid;

delete from presenca v using _sombra s
where v.perfil_id = s.sid
  and exists (select 1 from presenca x where x.sessao_id = v.sessao_id and x.perfil_id = s.vid);
update presenca v set perfil_id = s.vid from _sombra s where v.perfil_id = s.sid;

delete from orgao_membro v using _sombra s
where v.perfil_id = s.sid
  and exists (select 1 from orgao_membro x
              where x.perfil_id = s.vid and x.casa = v.casa and x.orgao_id_fonte = v.orgao_id_fonte
                and x.cargo is not distinct from v.cargo and x.data_inicio is not distinct from v.data_inicio);
update orgao_membro v set perfil_id = s.vid from _sombra s where v.perfil_id = s.sid;

delete from vinculo_temporal v using _sombra s
where v.profile_id = s.sid
  and exists (select 1 from vinculo_temporal x
              where x.casa = v.casa and x.vigencia && v.vigencia and x.profile_id = s.vid);
update vinculo_temporal v set profile_id = s.vid from _sombra s where v.profile_id = s.sid;
update vinculo_temporal v set titular_profile_id = s.vid from _sombra s where v.titular_profile_id = s.sid;

update discurso v           set profile_id = s.vid         from _sombra s where v.profile_id = s.sid;
update emenda v             set autor_profile_id = s.vid   from _sombra s where v.autor_profile_id = s.sid;
update proposicao_autoria v set perfil_id = s.vid          from _sombra s where v.perfil_id = s.sid;
update lideranca v          set perfil_id = s.vid          from _sombra s where v.perfil_id = s.sid;
update evento v             set orgao_profile_id = s.vid   from _sombra s where v.orgao_profile_id = s.sid;
update proposicao v         set orgao_perfil_id = s.vid    from _sombra s where v.orgao_perfil_id = s.sid;
update relatoria_geral v    set relator_profile_id = s.vid from _sombra s where v.relator_profile_id = s.sid;

do $$
declare n bigint;
begin
  select (select count(*) from despesa           where perfil_id          in (select sid from _sombra))
       + (select count(*) from voto_nominal      where perfil_id          in (select sid from _sombra))
       + (select count(*) from presenca          where perfil_id          in (select sid from _sombra))
       + (select count(*) from orgao_membro      where perfil_id          in (select sid from _sombra))
       + (select count(*) from vinculo_temporal  where profile_id         in (select sid from _sombra)
                                                    or titular_profile_id in (select sid from _sombra))
       + (select count(*) from discurso          where profile_id         in (select sid from _sombra))
       + (select count(*) from emenda            where autor_profile_id   in (select sid from _sombra))
       + (select count(*) from proposicao_autoria where perfil_id         in (select sid from _sombra))
       + (select count(*) from lideranca         where perfil_id          in (select sid from _sombra))
       + (select count(*) from id_externo        where profile_id         in (select sid from _sombra))
       + (select count(*) from partido           where profile_id         in (select sid from _sombra))
       + (select count(*) from evento            where orgao_profile_id   in (select sid from _sombra))
       + (select count(*) from proposicao        where orgao_perfil_id    in (select sid from _sombra))
       + (select count(*) from relatoria_geral   where relator_profile_id in (select sid from _sombra))
    into n;
  if n > 0 then
    raise exception '0062: perfis absorvidos ainda referenciados (% linhas) — nada apagado', n;
  end if;
end $$;

delete from profiles p using _sombra s where p.id = s.sid;
