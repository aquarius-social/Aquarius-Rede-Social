-- =============================================================================
-- Aquarius · perfis-sombra do SENADO: funde no perfil verdadeiro e apaga — 2026-12-09
-- =============================================================================
-- Achado na reconciliação de autorias: 7 perfis `*-sen-{código}` SEM nenhum
-- id_externo; o código do Senado pertence a OUTRO perfil (o verdadeiro — em
-- geral o deputado que foi suplente de senador, unificado depois). Dois carregam
-- dados (Fabio Garcia 5740, Eduardo Velloso 5902: CEAPS, votos, presenças,
-- discursos, autorias de 2022) e apareciam como um SEGUNDO parlamentar; cinco
-- estão vazios (Rodolfo Nogueira 5986, Sargento Reginaldo 5974, Lourdinha 6359,
-- Waldemar Oliveira 5914, Pastor Ibanês Taveira 5599).
--
-- Mesmo desenho da 0054 (perfis-sombra da Câmara), com uma diferença:
--   * despesa → MOVE (na 0054 apagava). Conferido em 2026-12-09: o verdadeiro não
--     tem nenhuma linha `senado.ceaps`; a CEAPS fecha com o arquivo anual, então
--     apagar tiraria gasto real. Trava abaixo aborta se houver cópia.
--   * voto, presença, órgão, vínculo → MOVE; cópia do mesmo registro no verdadeiro
--     fica a do verdadeiro (conferido: 0 votos/presenças em comum; vínculo e os 22
--     registros de órgão são cópias exatas).
--   * discurso, autoria e demais referências → MOVE.
--   * por fim apaga os perfis-sombra — com trava se sobrar referência.
-- =============================================================================

create temp table _sombra on commit drop as
select p.id as sid, c.profile_id as vid
from profiles p
join id_externo c
  on c.sistema = 'senado'
 and c.identificador = substring(p.slug from '-sen-(\d+)$')
where p.tipo = 'parlamentar'
  and c.profile_id <> p.id
  and not exists (select 1 from id_externo e where e.profile_id = p.id);
analyze _sombra;

do $$
begin
  if (select count(*) from _sombra) > 7 then
    raise exception 'mais perfis-sombra do Senado que os 7 conferidos — revisar antes';
  end if;
  -- Por PAR (sombra → seu verdadeiro): o verdadeiro de uma sombra vazia pode ter
  -- CEAPS legítimo (Sargento Reginaldo, Lourdinha) sem conflito nenhum.
  if exists (select 1 from _sombra s
             join despesa d on d.perfil_id = s.vid
             where d.source in (select x.source from despesa x where x.perfil_id = s.sid)) then
    raise exception 'o verdadeiro já tem despesa da mesma fonte — mover contaria em dobro';
  end if;
end $$;

update despesa d set perfil_id = s.vid from _sombra s where d.perfil_id = s.sid;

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
    raise exception 'perfis-sombra do Senado ainda referenciados (% linhas) — nada apagado', n;
  end if;
end $$;

delete from profiles p using _sombra s where p.id = s.sid;
