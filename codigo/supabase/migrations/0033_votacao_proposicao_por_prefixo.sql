-- =============================================================================
-- Aquarius · Liga votações da Câmara à proposição pelo PREFIXO do id da fonte
-- =============================================================================
-- Contexto (auditoria 2026-12-02): 48.989 votações da Câmara estavam com
-- `proposicao_id` nulo. Parte delas é sobre Medidas Provisórias, que NÃO existiam
-- no banco até 2026-11-30 (a fonte publica `MPV`, o enum usa `MP`) — quando a
-- votação foi ingerida, a proposição ainda não estava lá para ser resolvida.
--
-- O id de votação da Câmara tem o formato `{id do objeto}-{sequencial}`
-- (ex.: `2320213-54`). Evidência medida antes de usar a regra:
--   • 23.775 votações já ligadas pelo caminho oficial (`proposicoesAfetadas`):
--     o prefixo coincide com a proposição ligada em 20.807;
--   • nas 2.968 restantes o prefixo é um objeto FORA do banco (requerimento,
--     emenda…) — nunca uma proposição nossa diferente.
--   ⇒ quando o prefixo é uma proposição que EXISTE no banco, ele concordou com a
--     ligação oficial em 100% dos casos (20.807/20.807, zero contradição).
--
-- Regra aplicada: só preenche `proposicao_id` NULO, e só quando o prefixo casa
-- com uma proposição da Câmara existente. Prefixo sem proposição → continua nulo
-- (ausência honesta, §1). Nunca sobrescreve uma ligação existente. Idempotente.
-- Resultado esperado na aplicação: 5.800 votações ligadas (1.985 a MPs).
-- =============================================================================

update votacao v
set proposicao_id = p.id
from proposicao p
where v.casa = 'camara'
  and v.proposicao_id is null
  and p.casa_origem = 'camara'
  and p.id_na_fonte = split_part(v.id_na_fonte, '-', 1);
