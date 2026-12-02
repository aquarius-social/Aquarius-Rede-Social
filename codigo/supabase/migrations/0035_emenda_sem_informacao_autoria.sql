-- =============================================================================
-- Aquarius · Emendas "Sem informação": troca o agregado antigo pelas linhas
-- itemizadas e aplica a autoria institucional já estabelecida (0027/0030)
-- =============================================================================
-- Aplicar DEPOIS da recarga de emendas 2018–2020 pelo download em massa (0034 +
-- transparencia/emendas_csv.py), que gravou as 640 linhas "Sem informação".
--
-- 1) As 2 linhas agregadas antigas, vindas da API, somavam um SUBCONJUNTO dessas
--    linhas ("S/I" 2020 R$ 459 mi; "REL. GERAL" 2019 R$ 49 mi). Mantê-las
--    contaria o valor duas vezes. Só são removidas se as linhas itemizadas do
--    mesmo ano já existirem (guarda contra apagar antes da recarga).
-- 2) Autoria: mesma regra já aceita — Emenda de Relator sem autor → perfil
--    institucional do Relator-Geral (0030); autor "RELATOR GERAL" → Relator-Geral
--    (0027, sucessão ' GE'). Emendas de BANCADA "Sem informação" ficam SEM dono:
--    a fonte não diz qual bancada (a localidade é do gasto, não do autor) —
--    atribuir seria inventar (§1). Elas aparecem no resíduo explícito da
--    `emenda_autoria_resumo_publico` (0030), nunca somem do total.
-- =============================================================================

delete from emenda e
where e.chave_fonte = ''
  and ((e.codigo_emenda = 'S/I' and e.ano = 2020) or (e.codigo_emenda = 'REL. GERAL' and e.ano = 2019))
  and exists (select 1 from emenda i
              where i.codigo_emenda = 'Sem informação' and i.ano = e.ano and i.chave_fonte <> '');

update emenda e
set autor_profile_id = (select id from profiles where slug = 'relator-geral-orcamento')
where e.codigo_emenda = 'Sem informação'
  and e.autor_profile_id is null
  and (e.tipo = 'Emenda de Relator' or upper(e.autor_nome) = 'RELATOR GERAL');
