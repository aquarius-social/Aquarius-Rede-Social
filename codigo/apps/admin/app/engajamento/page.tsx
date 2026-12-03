'use client';
import { useEffect, useState } from 'react';
import { useAdmTheme } from '../../lib/theme';
import { Card, PageHeader, SectionLabel, Selo } from '../../components/ui';
import { KpiCard } from '../../components/charts';
import { Icon } from '../../components/Icon';
import { painel, maisSeguidos, type Painel } from '../../lib/admin';

// Engajamento — o único sinal de engajamento gravado no banco hoje é "seguir"
// (tabela follows) e o último acesso de cada conta. DAU/WAU/MAU, retenção por
// coorte, perfis consultados e buscas exigem analytics de produto (não existe).
export default function Engajamento() {
  const { theme } = useAdmTheme();
  const [pn, setPn] = useState<Painel | null>(null);
  const [seg, setSeg] = useState<Awaited<ReturnType<typeof maisSeguidos>> | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    const falha = (e: { message?: string }) => setErro(e?.message ?? 'Falha ao ler o banco');
    painel().then(setPn).catch(falha);
    maisSeguidos(15).then(setSeg).catch(falha);
  }, []);

  const n = (v: number | undefined) => (v == null ? '…' : v.toLocaleString('pt-BR'));
  const media = pn && pn.contas_que_seguem ? (pn.seguir_total / pn.contas_que_seguem).toFixed(1).replace('.', ',') : '—';

  return (
    <>
      <PageHeader title="Engajamento" subtitle='Sinais gravados no banco: acessos (último login) e "seguir"' />
      {erro ? <div style={{ marginBottom: 12, padding: '10px 14px', borderRadius: 10, background: theme.negSoft, color: theme.neg, fontSize: 12.5 }}>Falha ao ler o banco: {erro}</div> : null}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 14 }}>
        <KpiCard label="Acessaram · 7d" value={n(pn?.acessaram_7d)} sub="contas com último login na semana" accent={theme.sky} icon="users" selo="real" />
        <KpiCard label="Acessaram · 30d" value={n(pn?.acessaram_30d)} sub={pn ? `de ${pn.contas} conta(s)` : ''} accent={theme.blue} icon="users" selo="real" />
        <KpiCard label="Contas que seguem" value={n(pn?.contas_que_seguem)} sub={pn && pn.contas ? `${Math.round((100 * pn.contas_que_seguem) / pn.contas)}% das contas` : ''} accent={theme.accent} icon="star" selo="real" />
        <KpiCard label='"Seguir" por conta' value={media} sub="média entre quem segue" accent={theme.pos} icon="trend" selo="real" />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1fr', gap: 12, alignItems: 'start' }}>
        <Card padding={0}>
          <div style={{ padding: '14px 16px', borderBottom: `1px solid ${theme.border}`, display: 'flex', alignItems: 'center', gap: 8 }}><SectionLabel>Mais seguidos</SectionLabel><Selo tipo="real" /></div>
          {seg == null ? <div style={{ padding: 16, fontSize: 12, color: theme.fgMuted }}>…</div> : seg.length === 0 ? (
            <div style={{ padding: 16, fontSize: 12.5, color: theme.fgMuted }}>Nenhum “seguir” registrado.</div>
          ) : seg.map((p, i) => (
            <div key={`${p.tipo}-${p.ref_id}`} style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '11px 16px', borderBottom: i < seg.length - 1 ? `1px solid ${theme.border}` : 'none' }}>
              <span style={{ width: 18, fontFamily: 'var(--font-mono), monospace', fontSize: 12, color: theme.fgSubtle }}>{i + 1}</span>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: 13, fontWeight: 700, color: theme.fg }}>{p.rotulo ?? p.ref_id}</div>
                <div style={{ marginTop: 2, fontSize: 11, color: theme.fgSubtle }}>{p.tipo}</div>
              </div>
              <span style={{ fontFamily: 'var(--font-mono), monospace', fontSize: 12.5, fontWeight: 600, color: theme.fg }}>{p.seguidores}</span>
            </div>
          ))}
        </Card>

        <Card>
          <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start' }}>
            <Icon name="alert" size={16} color={theme.fgMuted} />
            <div style={{ fontSize: 12.5, color: theme.fgMuted, lineHeight: 1.6 }}>
              <b style={{ color: theme.fg }}>Não medido:</b> DAU/WAU/MAU de verdade, sessão média, retenção por coorte (D1/D7/D30),
              perfis mais consultados e buscas frequentes. Todos exigem eventos de uso do app (analytics de produto), que ainda não
              são coletados. “Acessaram” usa o último login da conta — subestima quem volta várias vezes.
            </div>
          </div>
        </Card>
      </div>
    </>
  );
}
