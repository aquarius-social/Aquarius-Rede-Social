'use client';
import { useEffect, useState } from 'react';
import { useAdmTheme } from '../../lib/theme';
import { Card, PageHeader, SectionLabel, Selo } from '../../components/ui';
import { KpiCard, AreaChart } from '../../components/charts';
import { Icon } from '../../components/Icon';
import { painel, contasPorDia, maisSeguidos, type Painel } from '../../lib/admin';

// Usuários — só o que o banco mede (migration 0043): contas (auth), acessos
// (último login), "seguir". Comportamento de uso (sessões, tempo, funil) exige
// analytics de produto, que não existe: a tela diz isso em vez de inventar.
export default function Usuarios() {
  const { theme } = useAdmTheme();
  const [pn, setPn] = useState<Painel | null>(null);
  const [dias, setDias] = useState<{ dia: string; novas: number; acessos: number }[]>([]);
  const [seg, setSeg] = useState<Awaited<ReturnType<typeof maisSeguidos>> | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    const falha = (e: { message?: string }) => setErro(e?.message ?? 'Falha ao ler o banco');
    painel().then(setPn).catch(falha);
    contasPorDia(90).then(setDias).catch(falha);
    maisSeguidos(20).then(setSeg).catch(falha);
  }, []);

  const n = (v: number | undefined) => (v == null ? '…' : v.toLocaleString('pt-BR'));
  const porTipo = (seg ?? []).reduce<Record<string, number>>((a, s) => ({ ...a, [s.tipo]: (a[s.tipo] ?? 0) + s.seguidores }), {});

  return (
    <>
      <PageHeader title="Usuários" subtitle={pn ? `${n(pn.contas)} conta(s) · dados reais de autenticação e "seguir"` : 'Carregando…'} />
      {erro ? <div style={{ marginBottom: 12, padding: '10px 14px', borderRadius: 10, background: theme.negSoft, color: theme.neg, fontSize: 12.5 }}>Falha ao ler o banco: {erro}</div> : null}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 14 }}>
        <KpiCard label="Contas" value={n(pn?.contas)} sub={pn ? `${pn.contas_confirmadas} confirmadas` : ''} accent={theme.sky} icon="users" selo="real" />
        <KpiCard label="Novas · 30d" value={n(pn?.novas_30d)} sub={pn ? `${pn.novas_7d} nos últimos 7 dias` : ''} accent={theme.accent} icon="plus" selo="real" />
        <KpiCard label="Acessaram · 30d" value={n(pn?.acessaram_30d)} sub={pn ? `${pn.acessaram_7d} nos últimos 7 dias` : ''} accent={theme.pos} icon="eye" selo="real" />
        <KpiCard label='"Seguir"' value={n(pn?.seguir_total)} sub={pn ? `${pn.contas_que_seguem} conta(s) seguem algo` : ''} accent={theme.warn} icon="star" selo="real" />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1.4fr 1fr', gap: 12, marginBottom: 14, alignItems: 'start' }}>
        <Card>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}><SectionLabel>Novas contas e acessos · 90 dias</SectionLabel><Selo tipo="real" /></div>
          <AreaChart data={dias.length ? dias.map((d) => d.novas + d.acessos) : [0, 0]} labels={dias.map((d, i) => (i % 15 === 0 ? `${d.dia.slice(8, 10)}/${d.dia.slice(5, 7)}` : ''))} w={640} h={170} accent={theme.sky} />
          <div style={{ marginTop: 8, fontSize: 11, color: theme.fgSubtle, lineHeight: 1.5 }}>
            Por dia: contas criadas + contas cujo ÚLTIMO acesso caiu naquele dia (o Supabase guarda só o último login, não o histórico).
          </div>
        </Card>

        <Card>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}><SectionLabel>“Seguir” por tipo</SectionLabel><Selo tipo="real" /></div>
          {Object.keys(porTipo).length === 0 ? <div style={{ fontSize: 12.5, color: theme.fgMuted }}>{seg == null ? '…' : 'Nenhum “seguir” registrado.'}</div> : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {Object.entries(porTipo).sort((a, b) => b[1] - a[1]).map(([t, v]) => (
                <div key={t}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 5 }}>
                    <span style={{ fontSize: 12.5, fontWeight: 600, color: theme.fg }}>{t}</span>
                    <span style={{ fontFamily: 'var(--font-mono), monospace', fontSize: 12, color: theme.fgMuted }}>{v}</span>
                  </div>
                  <div style={{ height: 8, borderRadius: 9999, background: theme.hover, overflow: 'hidden' }}>
                    <div style={{ width: `${(100 * v) / Math.max(...Object.values(porTipo))}%`, height: '100%', background: theme.sky, borderRadius: 9999 }} />
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      <Card>
        <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start' }}>
          <Icon name="alert" size={16} color={theme.fgMuted} />
          <div style={{ fontSize: 12.5, color: theme.fgMuted, lineHeight: 1.55 }}>
            <b style={{ color: theme.fg }}>Não medido:</b> sessões, tempo no app, horários de uso, funil e adoção de funcionalidades —
            dependem de analytics de produto (eventos do app), que ainda não é coletado. Diretório nominal de usuários não é
            exibido aqui por desenho (LGPD): o admin vê agregados. Interesses e segmentos (DaaS) só com base consentida em escala.
          </div>
        </div>
      </Card>
    </>
  );
}
