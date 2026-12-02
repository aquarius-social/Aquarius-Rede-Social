-- =============================================================================
-- Aquarius · Emendas: nenhum valor de fora (chave da linha + incoerência declarada)
-- =============================================================================
-- Decisão do usuário (2026-12-02): "garanta que não ficou nenhum valor de emenda
-- de fora". Duas coisas impediam:
--
-- 1) `UNIQUE (codigo_emenda)` entre TODOS os anos. A fonte publica 640 linhas de
--    2018–2020 com código "Sem informação" (bancada, relator, comissão via relator
--    geral) — R$ ~4 bi empenhados. Com a chave antiga, elas colapsavam numa linha
--    só (o banco tinha "S/I" R$ 459 mi e "REL. GERAL" R$ 49 mi). Nova chave:
--    (codigo_emenda, chave_fonte). `chave_fonte` é VAZIA para código numérico
--    (comportamento idêntico ao de antes) e, para "Sem informação", é composta
--    só por colunas da própria fonte (ano + município/UF IBGE + localidade +
--    função + subfunção + programa + ação + plano orçamentário), únicas nas 640
--    linhas. Nada é inventado.
--
-- 2) Estágios incoerentes publicados pela fonte (ex.: pago > liquidado; 8 emendas
--    em 2018–2026) iam à quarentena e sumiam do total. Agora entram com
--    `inconsistencia_fonte` preenchida: o valor é o publicado, a incoerência fica
--    DECLARADA (exposta na view ouro), não escondida.
--
-- Não editamos migrations antigas (padrão da 0003). A remoção das 2 linhas
-- agregadas antigas (substituídas pelas linhas itemizadas) vem na 0035, DEPOIS da
-- recarga — senão o valor some no intervalo.
-- =============================================================================

alter table emenda add column if not exists chave_fonte text not null default '';
alter table emenda add column if not exists inconsistencia_fonte text;

comment on column emenda.chave_fonte is
  'Chave da linha na fonte. Vazia p/ código numérico; composta (colunas da fonte) p/ linhas "Sem informação". Única junto com codigo_emenda.';
comment on column emenda.inconsistencia_fonte is
  'Incoerência de estágio PUBLICADA pela fonte (ex.: pago > liquidado). NULL = coerente. A emenda entra mesmo assim (valor publicado), com a ressalva declarada.';

alter table emenda drop constraint if exists emenda_unica;
alter table emenda add constraint emenda_unica unique (codigo_emenda, chave_fonte);

-- View ouro: mesmas colunas + a ressalva no fim (create or replace só acrescenta).
create or replace view emenda_publica as
 select id, codigo_emenda, ano, tipo, numero, autor_nome, autor_profile_id,
    localidade_gasto, funcao, subfuncao,
    valor_empenhado, valor_liquidado, valor_pago,
    valor_resto_inscrito, valor_resto_cancelado, valor_resto_pago,
    source, source_url, synced_at,
    translate(lower(coalesce(autor_nome, ''::text)),
      'áàâãäéèêëíìîïóòôõöúùûüç'::text, 'aaaaaeeeeiiiiooooouuuuc'::text) as autor_nome_norm,
    inconsistencia_fonte
   from emenda;
