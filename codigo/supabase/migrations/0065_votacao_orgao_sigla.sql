-- 0065 — órgão onde a votação ocorreu (Câmara: siglaOrgao da API).
--
-- Por quê: o feed (fase A) só publica votação de PLENÁRIO. Até aqui o gerador
-- de posts consultava GET /votacoes/{id} para saber o órgão, e essa consulta
-- deu timeout em 7 de 7 tentativas a partir do runner do GitHub (dez/2026),
-- deixando a fila sem nenhum post da Câmara. O órgão já vem na lista e no
-- detalhe que a ingestão lê — passa a ser gravado.
--
-- Nulo = não informado (Senado, ou linha anterior a esta migration ainda não
-- reprocessada). Nunca inferido.

alter table public.votacao
  add column if not exists orgao_sigla text;

comment on column public.votacao.orgao_sigla is
  'Órgão da votação na fonte (Câmara: siglaOrgao; "PLEN" = Plenário). Nulo = não informado.';
