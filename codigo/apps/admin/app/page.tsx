'use client';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useAdmTheme } from '../lib/theme';
import { painel, saudePipelines, contasPorDia, maisSeguidos, haQuanto, type Painel, type Saude } from '../lib/admin';
import { medir, resumo } from '../lib/pipelines';
import { Card, PageHeader, SectionLabel, Badge, Selo } from '../components/ui';
import { KpiCard, AreaChart, Donut, StatusDot, admFmtK } from '../components/charts';
import { Icon } from '../components/Icon';

const dataBR = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString('pt-BR') : '—');

export default function Overview() {
  const { theme } = useAdmTheme();
  const [pn, setPn] = useState<Painel | null>(null);
  const [sd, setSd] = useState<Saude[] | null>(null);
  const [dias, setDias] = useState<{ dia: string; novas: number; acessos: number }[]>([]);
  const [seg, setSeg] = useState<Awaited<ReturnType<typeof maisSeguidos>> | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    const falha = (e: { message?: string }) => setErro(e?.message ?? 'Falha ao ler o banco');
    painel().then(setPn).catch(falha);
    saudePipelines().then(setSd).catch(falha);
    contasPorDia(30).then(setDias).catch(falha);
    maisSeguidos(6).then(setSeg).catch(falha);
  }, []);

  const pipes = medir(sd);
  const saude = resumo(pipes);
  const sync = sd ? sd.map((s) => s.ultimo_sync).filter(Boolean).sort().at(-1) ?? null : null;
  const registros = sd ? sd.reduce((a, s) => a + s.registros, 0) : null;
  const n = (v: number | undefined) => (v == null ? '…' : v.toLocaleString('pt-BR'));
  const kpis = [
    { label: 'Contas', value: n(pn?.contas), sub: pn ? `${pn.novas_30d} novas em 30 dias · ${pn.contas_confirmadas} confirmadas` : '', icon: 'users' as const },
    { label: 'Acessaram · 30d', value: n(pn?.acessaram_30d), sub: pn ? `${pn.acessaram_7d} nos últimos 7 dias` : '', icon: 'eye' as const },
    { label: '"Seguir" ativos', value: n(pn?.seguir_total), sub: pn ? `de ${pn.contas_que_seguem} conta(s)` : '', icon: 'star' as const },
    { label: 'Quarentena aberta', value: n(pn?.quarentena_aberta), sub: 'retidos pelo portão de qualidade', icon: 'alert' as const },
  ];

  return (
    <>
      <PageHeader
        title="Visão geral"
        subtitle={`Sinais reais do banco · última sincronização ${haQuanto(sync)} (${dataBR(sync)})`}
      />

      {erro ? <div style={{ marginBottom: 12, padding: '10px 14px', borderRadius: 10, background: theme.negSoft, color: theme.neg, fontSize: 12.5 }}>Falha ao ler o banco: {erro}</div> : null}

      {/* KPIs reais (migration 0043). Uso do app (DAU, sessões) não é medido: não há analytics. */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 12 }}>
        {kpis.map((k, i) => (
          <KpiCard key={k.label} label={k.label} value={k.value} sub={k.sub}
            accent={[theme.sky, theme.accent, theme.warn, theme.pos][i]} icon={k.icon} selo="real" />
        ))}
      </div>

      {/* Atividade do app + Saúde do sistema */}
      <div style={{ display: 'grid', gridTemplateColumns: '2fr 1fr', gap: 12, marginBottom: 12 }}>
        <Card>
          <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', marginBottom: 12 }}>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}><SectionLabel>Contas · 30 dias</SectionLabel><Selo tipo="real" /></div>
              <div style={{ marginTop: 5, display: 'flex', alignItems: 'baseline', gap: 10 }}>
                <span style={{ fontWeight: 800, fontSize: 24, color: theme.fg, letterSpacing: '-0.02em' }}>{dias.reduce((a, d) => a + d.acessos, 0)}</span>
                <span style={{ fontSize: 12, color: theme.fgMuted }}>contas com último acesso no período · {dias.reduce((a, d) => a + d.novas, 0)} novas</span>
              </div>
            </div>
          </div>
          <AreaChart data={dias.length ? dias.map((d) => d.novas + d.acessos) : [0, 0]} labels={dias.map((d, i) => (i % 7 === 0 ? d.dia.slice(8, 10) + '/' + d.dia.slice(5, 7) : ''))} w={640} h={180} accent={theme.sky} />
          <div style={{ marginTop: 8, fontSize: 11, color: theme.fgSubtle }}>Novas contas + último acesso por dia (auth). Sessões e tempo de uso não são medidos — não há analytics de produto.</div>
        </Card>

        <Card>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 14 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}><SectionLabel>Saúde do sistema</SectionLabel><Selo tipo="real" /></div>
            <Badge tone={saude.parcial || saude.fora > 2 ? 'warn' : 'pos'}>{saude.parcial || saude.fora > 2 ? 'ATENÇÃO' : 'OK'}</Badge>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
            <Donut data={[{ value: saude.ok, color: theme.pos }, { value: saude.parcial, color: theme.warn }, { value: saude.fora, color: theme.neg }]} w={120} />
            <div style={{ flex: 1, fontSize: 12, color: theme.fg }}>
              {[['Em dia', saude.ok, theme.pos], ['Atrasados', saude.parcial, theme.warn], ['Parados / sem fonte', saude.fora, theme.neg]].map(([l, n, cor]) => (
                <div key={l as string} style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 6 }}>
                  <span style={{ width: 8, height: 8, borderRadius: 9999, background: cor as string }} />
                  <span style={{ flex: 1 }}>{l as string}</span>
                  <span style={{ fontWeight: 700 }}>{n as number}</span>
                </div>
              ))}
            </div>
          </div>
          <div style={{ marginTop: 14, paddingTop: 14, borderTop: `1px solid ${theme.border}`, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
            {[['registros na base', registros == null ? '…' : admFmtK(registros), ''], ['última sincronização', haQuanto(sync), '']].map(([l, v, u]) => (
              <div key={l}>
                <div style={{ display: 'flex', alignItems: 'baseline', gap: 4 }}>
                  <span style={{ fontWeight: 800, fontSize: 18, color: theme.fg }}>{v}</span><span style={{ fontSize: 12, color: theme.fgMuted }}>{u}</span>
                </div>
                <div style={{ marginTop: 4, fontSize: 10, fontWeight: 700, letterSpacing: '0.1em', textTransform: 'uppercase', color: theme.fgMuted }}>{l}</div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* Pipelines status (real) + Top temas Prometeus (amostra) */}
      <div style={{ display: 'grid', gridTemplateColumns: '1.4fr 1fr', gap: 12 }}>
        <Card padding={0}>
          <div style={{ padding: '14px 16px', borderBottom: `1px solid ${theme.border}`, display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}><SectionLabel>Pipelines · status</SectionLabel><Selo tipo="real" /></div>
              <div style={{ marginTop: 3, fontSize: 11.5, color: theme.fgMuted }}>Frescor real: última sincronização × cadência esperada</div>
            </div>
            <Link href="/pipelines" style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 600, color: theme.fgMuted }}>Ver todas<Icon name="chevR" size={13} color={theme.fgMuted} /></Link>
          </div>
          {pipes.slice(0, 7).map((p, i, arr) => {
            const reg = p.registros;
            return (
              <div key={p.id} style={{ padding: '10px 16px', display: 'flex', alignItems: 'center', gap: 12, borderBottom: i < arr.length - 1 ? `1px solid ${theme.border}` : 'none' }}>
                <StatusDot status={p.estado} />
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{ fontSize: 12.5, fontWeight: 600, color: theme.fg }}>{p.nome}</div>
                  <div style={{ marginTop: 2, fontFamily: 'var(--font-mono), monospace', fontSize: 10.5, color: theme.fgSubtle }}>{p.fonte} · {p.freq} · {haQuanto(p.ultimo)}</div>
                </div>
                <span style={{ fontFamily: 'var(--font-mono), monospace', fontSize: 12, fontWeight: 600, color: reg == null ? theme.fgSubtle : theme.fg }}>{reg == null ? '—' : admFmtK(reg)}</span>
              </div>
            );
          })}
        </Card>

        <Card>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}><SectionLabel>Mais seguidos no app</SectionLabel><Selo tipo="real" /></div>
          {seg == null ? <div style={{ fontSize: 12, color: theme.fgMuted }}>…</div> : seg.length === 0 ? (
            <div style={{ fontSize: 12.5, color: theme.fgMuted }}>Nenhum “seguir” registrado.</div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {seg.map((t) => (
                <div key={`${t.tipo}-${t.ref_id}`}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, marginBottom: 5 }}>
                    <span style={{ fontSize: 12, color: theme.fg, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{t.rotulo ?? t.ref_id} <span style={{ color: theme.fgSubtle }}>· {t.tipo}</span></span>
                    <span style={{ flexShrink: 0, fontFamily: 'var(--font-mono), monospace', fontSize: 11.5, color: theme.fgMuted }}>{t.seguidores}</span>
                  </div>
                  <div style={{ height: 6, borderRadius: 9999, background: theme.hover, overflow: 'hidden' }}>
                    <div style={{ width: `${(100 * t.seguidores) / seg[0].seguidores}%`, height: '100%', background: theme.sky, borderRadius: 9999 }} />
                  </div>
                </div>
              ))}
            </div>
          )}
          <div style={{ marginTop: 14, fontSize: 11, color: theme.fgSubtle }}>Temas perguntados ao Prometeus entram quando o serviço for publicado.</div>
        </Card>
      </div>
    </>
  );
}
