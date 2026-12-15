-- =============================================================================
-- 0061 — eventos da Câmara que a própria Câmara apagou
-- =============================================================================
-- Reconciliação de 2026-12-15 (run_reconciliar.py, parte `eventos`): 21 eventos
-- de 2026 estão no banco e:
--   * não estão no arquivo oficial `eventos-2026.csv`; e
--   * a API dá 404 em /api/v2/eventos/{id} (conferido 2026-12-15, os 21).
-- São duas fontes independentes dizendo que o evento deixou de existir — não é
-- a oscilação de uma versão de arquivo (a lição da 0060, retirada).
--
-- Todos estão gravados como "Convocada"/"Agendada" (14/05 a 16/12/2026): o app
-- os mostra como compromissos marcados que a Câmara desmarcou e apagou (ex.:
-- 83087, sessão solene "Agendada" para 16/12). Nenhuma tabela referencia
-- `evento` por chave estrangeira; a agenda (0042) é uma view.
--
-- Trava: só apaga se ainda estiverem como Convocada/Agendada; se a Câmara
-- republicar algum, a coleta o regrava (upsert por casa,id_fonte).
-- =============================================================================

do $$
declare
  ids text[] := array['81963','82251','82767','83008','83015','83087','83228',
    '83257','83260','85559','85560','85561','85563','85642','85643','85644',
    '85645','85646','85647','85660','85737'];
  n int;
begin
  delete from evento
   where casa = 'camara' and id_fonte = any(ids)
     and situacao in ('Convocada', 'Agendada');
  get diagnostics n = row_count;
  if n <> 21 then
    raise exception '0061: esperava apagar 21 eventos, apagaria %', n;
  end if;
end $$;
