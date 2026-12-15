-- =============================================================================
-- 0063 — Cesar Souza: suplente de senador e deputado num perfil só — 2026-12-15
-- =============================================================================
-- Sobra da 0062. 60 perfis do Senado não têm data de nascimento: a fonte
-- (/senador/{código}) não a publica para suplentes que nunca assumiram. Todos
-- os 60 estão vazios (inativos, sem mandato, sem voto/discurso/despesa) e fora
-- de `parlamentar_publico`. Cruzados pelo NOME CIVIL COMPLETO com o
-- `deputados.csv`, 3 batem, e o estado confere nos 3:
--   * 5176 Nestor Duarte Guimarães Neto (1º suplente, BA) × deputado 74636 (BA)
--   * 5050 Pedro Irno Tonelli (2º suplente, PR) × deputado 73799 (PR)
--   * 5136 Cesar Antonio de Souza (1º suplente, SC) × deputado 73720 (SC)
-- Só o 73720 tem perfil no banco (os outros foram deputados antes de 2018).
--
-- Fusão: o código do Senado passa para o perfil do deputado e a casca vazia é
-- apagada. Se ele assumir a cadeira, a coleta grava no perfil certo.
-- Travas: a casca não pode ter NENHUMA referência além do próprio id_externo.
-- =============================================================================

do $$
declare
  casca uuid;
  fica  uuid;
  refs  bigint;
begin
  select profile_id into casca from id_externo where sistema = 'senado' and identificador = '5136';
  select profile_id into fica  from id_externo where sistema = 'camara' and identificador = '73720';
  if casca is null or fica is null then
    raise exception '0063: código do Senado 5136 ou da Câmara 73720 sem perfil';
  end if;
  if casca = fica then
    raise notice '0063: já é um perfil só — nada a fazer';
    return;
  end if;

  select (select count(*) from vinculo_temporal  where profile_id = casca or titular_profile_id = casca)
       + (select count(*) from voto_nominal      where perfil_id = casca)
       + (select count(*) from presenca          where perfil_id = casca)
       + (select count(*) from despesa           where perfil_id = casca)
       + (select count(*) from discurso          where profile_id = casca)
       + (select count(*) from emenda            where autor_profile_id = casca)
       + (select count(*) from proposicao_autoria where perfil_id = casca)
       + (select count(*) from orgao_membro      where perfil_id = casca)
       + (select count(*) from lideranca         where perfil_id = casca)
       + (select count(*) from partido           where profile_id = casca)
       + (select count(*) from evento            where orgao_profile_id = casca)
       + (select count(*) from proposicao        where orgao_perfil_id = casca)
       + (select count(*) from relatoria_geral   where relator_profile_id = casca)
       + (select count(*) from id_externo        where profile_id = casca and not (sistema = 'senado' and identificador = '5136'))
    into refs;
  if refs > 0 then
    raise exception '0063: a casca do Senado tem % referências — revisar antes', refs;
  end if;

  update profiles v set
    nome_civil             = coalesce(v.nome_civil, a.nome_civil),
    naturalidade_municipio = coalesce(v.naturalidade_municipio, a.naturalidade_municipio),
    naturalidade_uf        = coalesce(v.naturalidade_uf, a.naturalidade_uf),
    foto_url               = coalesce(v.foto_url, a.foto_url)
  from profiles a where a.id = casca and v.id = fica;

  update id_externo set profile_id = fica where sistema = 'senado' and identificador = '5136';
  delete from profiles where id = casca;
end $$;
