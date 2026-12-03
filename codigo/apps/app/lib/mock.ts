/**
 * Constantes VISUAIS (não são dado): cor de acento por partido, usada em chips,
 * capas e gráficos. Desde 2026-12-03 nenhum dado de exemplo mora aqui — perfil,
 * votações, presença, discursos, alinhamento e coesão leem o banco
 * (`lib/atividade.ts`). Não reintroduza placeholders de dado neste arquivo.
 */
export const PARTIDO_COR: Record<string, string> = {
  PT: '#CC0000', PL: '#1B3A6E', PP: '#0066B3', PSB: '#FFCC00',
  UNIÃO: '#0044CC', PSOL: '#E20613', REPUBLICANOS: '#0E76BC', MDB: '#FF6B00',
  PCdoB: '#C4161C', AVANTE: '#00A0DF', PSD: '#26489F', NOVO: '#FF6B00',
};
