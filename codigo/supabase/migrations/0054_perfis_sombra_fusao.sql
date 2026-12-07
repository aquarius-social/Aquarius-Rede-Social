-- =============================================================================
-- Aquarius · perfis-sombra: funde no perfil verdadeiro e apaga — 2026-12-07
-- =============================================================================
-- 42 perfis de deputado criados pelo upsert por slug (nome + id) quando a fonte
-- mudou o nome (ex.: "Capitão Derrite" × "Guilherme Derrite"). Causa fechada no
-- PR #52; a 0049 já apagou as despesas que tinham cópia exata.
--
-- Sombra = perfil de deputado SEM id_externo da Câmara cujo slug termina no id de
-- um deputado que pertence a OUTRO perfil (o verdadeiro).
--
-- Deduplicação por busca direta na chave (o "ou" com subconsulta comparava cada
-- voto da sombra com ~500 da mesma votação e não terminava em 70 s).
--
-- O que faz, e por quê:
--   * despesa → APAGA (não move). Em 100% dos meses em que a sombra tem despesa,
--     o verdadeiro já tem o arquivo anual oficial completo daquele mês (conferido
--     em 2026-12-06): mover contaria em dobro. São as "linhas de deputados fora do
--     arquivo" de cada ano.
--   * voto, presença, órgão, vínculo → MOVE; onde o verdadeiro (ou outra sombra
--     do mesmo deputado) já tem o mesmo registro, fica o do verdadeiro. Nenhum voto
--     diverge (conferido). Vínculo da sombra que se SOBREPÕE a um do verdadeiro na
--     mesma casa sai: o verdadeiro é a fonte de identidade na data do fato
--     (Metodologia) e dois vínculos simultâneos tornariam a resolução ambígua.
--   * discurso, emenda, autoria, liderança, id_externo (autor_orcamentario) e as
--     demais referências → MOVE (a chave única não tem perfil).
--   * por fim apaga os perfis-sombra — com trava: se sobrar referência, aborta
--     (várias FKs são ON DELETE CASCADE e apagariam em silêncio).
-- =============================================================================

create temp table _sombra on commit drop as
select p.id as sid, c.profile_id as vid
from profiles p
join id_externo c
  on c.sistema = 'camara'
 and c.identificador = substring(p.slug from '-(\d+)$')
where p.tipo = 'parlamentar'
  and p.source = 'camara.deputados'
  and c.profile_id <> p.id
  and not exists (select 1 from id_externo e
                  where e.profile_id = p.id and e.sistema = 'camara');
analyze _sombra;   -- tabela temporária sem estatística gera plano ruim

-- despesa: o arquivo anual já está todo no verdadeiro
delete from despesa d using _sombra s where d.perfil_id = s.sid;

-- voto_nominal (pk votacao_id, perfil_id)
delete from voto_nominal v using _sombra s
where v.perfil_id = s.sid
  and (exists (select 1 from voto_nominal x
               where x.votacao_id = v.votacao_id and x.perfil_id = s.vid)
       or exists (select 1 from _sombra s2
                  join voto_nominal x on x.perfil_id = s2.sid
                  where s2.vid = s.vid and s2.sid < s.sid and x.votacao_id = v.votacao_id));
update voto_nominal v set perfil_id = s.vid from _sombra s where v.perfil_id = s.sid;

-- presenca (único sessao_id, perfil_id)
delete from presenca v using _sombra s
where v.perfil_id = s.sid
  and (exists (select 1 from presenca x
               where x.sessao_id = v.sessao_id and x.perfil_id = s.vid)
       or exists (select 1 from _sombra s2
                  join presenca x on x.perfil_id = s2.sid
                  where s2.vid = s.vid and s2.sid < s.sid and x.sessao_id = v.sessao_id));
update presenca v set perfil_id = s.vid from _sombra s where v.perfil_id = s.sid;

-- orgao_membro (único casa, orgao_id_fonte, perfil_id, cargo, data_inicio)
delete from orgao_membro v using _sombra s
where v.perfil_id = s.sid
  and (exists (select 1 from orgao_membro x
               where x.casa = v.casa and x.orgao_id_fonte = v.orgao_id_fonte
                 and x.cargo is not distinct from v.cargo and x.data_inicio is not distinct from v.data_inicio and x.perfil_id = s.vid)
       or exists (select 1 from _sombra s2
                  join orgao_membro x on x.perfil_id = s2.sid
                  where s2.vid = s.vid and s2.sid < s.sid and x.casa = v.casa and x.orgao_id_fonte = v.orgao_id_fonte
                 and x.cargo is not distinct from v.cargo and x.data_inicio is not distinct from v.data_inicio));
update orgao_membro v set perfil_id = s.vid from _sombra s where v.perfil_id = s.sid;

-- vinculo_temporal: sai o que se sobrepõe ao verdadeiro (ou a sombra anterior)
delete from vinculo_temporal v using _sombra s
where v.profile_id = s.sid
  and (exists (select 1 from vinculo_temporal x
               where x.casa = v.casa and x.vigencia && v.vigencia and x.profile_id = s.vid)
       or exists (select 1 from _sombra s2
                  join vinculo_temporal x on x.profile_id = s2.sid
                  where s2.vid = s.vid and s2.sid < s.sid and x.casa = v.casa and x.vigencia && v.vigencia));
update vinculo_temporal v set profile_id = s.vid from _sombra s where v.profile_id = s.sid;
update vinculo_temporal v set titular_profile_id = s.vid from _sombra s where v.titular_profile_id = s.sid;

-- referências sem perfil na chave única
update discurso v           set profile_id = s.vid         from _sombra s where v.profile_id = s.sid;
update emenda v             set autor_profile_id = s.vid   from _sombra s where v.autor_profile_id = s.sid;
update proposicao_autoria v set perfil_id = s.vid          from _sombra s where v.perfil_id = s.sid;
update lideranca v          set perfil_id = s.vid          from _sombra s where v.perfil_id = s.sid;
update id_externo v         set profile_id = s.vid         from _sombra s where v.profile_id = s.sid;
update evento v             set orgao_profile_id = s.vid   from _sombra s where v.orgao_profile_id = s.sid;
update proposicao v         set orgao_perfil_id = s.vid    from _sombra s where v.orgao_perfil_id = s.sid;
update relatoria_geral v    set relator_profile_id = s.vid from _sombra s where v.relator_profile_id = s.sid;

-- trava: nada pode apontar para a sombra antes de apagá-la (CASCADE apagaria calado)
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
    raise exception 'perfis-sombra ainda referenciados (% linhas) — nada apagado', n;
  end if;
end $$;

delete from profiles p using _sombra s where p.id = s.sid;
