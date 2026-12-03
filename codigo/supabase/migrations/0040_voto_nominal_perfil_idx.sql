-- Aquarius · índice para "votos deste parlamentar" (aba Votações do perfil).
-- voto_nominal (1,3 mi linhas) só tinha a PK (votacao_id, perfil_id): buscar por
-- perfil varria a tabela inteira a cada abertura do perfil.
create index if not exists voto_nominal_perfil_idx on voto_nominal (perfil_id);
