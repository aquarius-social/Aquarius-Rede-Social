-- =============================================================================
-- Aquarius · SEGURANÇA: revoga escrita de anon/authenticated (auditoria 2026-12-03)
-- =============================================================================
-- Achado: anon e authenticated tinham INSERT/UPDATE/DELETE/TRUNCATE em TODAS as
-- tabelas e views do schema public (privilégio padrão do Supabase). Nas tabelas o
-- RLS sem política bloqueava a escrita; mas as views *_publica são SECURITY
-- DEFINER (dono postgres, que ignora RLS) e 10 delas são auto-atualizáveis.
-- Teste (desfeito): como anon, `update lideranca_publica set uf = uf` alterou
-- 308 linhas — qualquer pessoa com a chave anônima do app podia alterar ou apagar
-- emendas, proposições, tramitações, eventos… via PATCH/DELETE na API REST.
--
-- Correção: só leitura para os papéis públicos. Única escrita legítima do app:
-- `follows` (usuário logado, limitada às próprias linhas pelas políticas RLS).
-- A ingestão usa service_role e não é afetada.
-- =============================================================================

revoke insert, update, delete, truncate, references, trigger
  on all tables in schema public from anon, authenticated;

grant insert, update, delete on follows to authenticated;

-- Objetos criados no futuro também nascem sem escrita pública.
alter default privileges for role postgres in schema public
  revoke insert, update, delete, truncate, references, trigger on tables from anon, authenticated;

-- A MV de base do alinhamento é lida pela view pública; não precisa estar na API.
revoke select on alinhamento_base from anon, authenticated;

-- Função interna das funções admin_* — não é para chamada direta.
revoke execute on function _exige_admin() from authenticated;
