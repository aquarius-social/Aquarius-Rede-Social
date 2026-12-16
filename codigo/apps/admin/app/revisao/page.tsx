'use client';
import { useEffect, useState } from 'react';
import { useAdmTheme } from '../../lib/theme';
import { Card, PageHeader, SectionLabel, Badge, Selo } from '../../components/ui';
import { KpiCard, Button } from '../../components/charts';
import { quarentena, haQuanto, filaEditorial, revisarPost, type ItemQuarentena, type PostNaFila } from '../../lib/admin';

// Revisão — duas filas:
//  1. DADOS retidos pelo portão de qualidade (tabela `quarentena`) — REAL.
//  2. POSTS (migration 0064) — confiança < 0,65 ou nula → revisão humana. Fase A:
//     posts de votação por modelo de texto (confiança nula), todos passam aqui.
//     Aprovar publica; o banco recusa publicar sem esta aprovação (trigger).
export default function Revisao() {
  const { theme } = useAdmTheme();
  const [q, setQ] = useState<ItemQuarentena[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [sel, setSel] = useState<string | null>(null);
  const [posts, setPosts] = useState<PostNaFila[] | null>(null);

  useEffect(() => { filaEditorial(200).then(setPosts).catch((e) => setErro(e?.message ?? 'Falha')); }, []);
  useEffect(() => { quarentena(200).then((r) => { setQ(r); setSel(r[0]?.id ?? null); }).catch((e) => setErro(e?.message ?? 'Falha')); }, []);

  const abertos = (q ?? []).filter((x) => !x.resolvido);
  const porDim = abertos.reduce<Record<string, number>>((a, x) => ({ ...a, [x.dimensao]: (a[x.dimensao] ?? 0) + 1 }), {});
  const atual = (q ?? []).find((x) => x.id === sel) ?? null;

  return (
    <>
      <PageHeader title="Revisão" subtitle="Dados retidos pelo portão de qualidade antes de chegar ao app · posts de IA quando existirem" />
      {erro ? <div style={{ marginBottom: 12, padding: '10px 14px', borderRadius: 10, background: theme.negSoft, color: theme.neg, fontSize: 12.5 }}>Falha ao ler o banco: {erro}</div> : null}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 14 }}>
        <KpiCard label="Quarentena · em aberto" value={q ? String(abertos.length) : '…'} sub="fora da camada pública" accent={theme.warn} icon="alert" selo="real" />
        <KpiCard label="Resolvidos" value={q ? String(q.length - abertos.length) : '…'} sub="liberados ou descartados" accent={theme.pos} icon="check" selo="real" />
        <KpiCard label="Dimensões afetadas" value={q ? String(Object.keys(porDim).length) : '…'} sub={Object.keys(porDim).join(' · ') || '—'} accent={theme.sky} icon="eye" selo="real" />
        <KpiCard label="Posts na fila editorial" value={posts ? String(posts.length) : '…'} sub="aguardando aprovação humana" accent={theme.accent} icon="spark" selo="real" />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.4fr', gap: 12, marginBottom: 14, alignItems: 'start' }}>
        <Card padding={0}>
          <div style={{ padding: '14px 16px', borderBottom: `1px solid ${theme.border}`, display: 'flex', alignItems: 'center', gap: 8 }}><SectionLabel>Quarentena de dados</SectionLabel><Selo tipo="real" /></div>
          {q == null ? <div style={{ padding: 16, fontSize: 12, color: theme.fgMuted }}>…</div> : q.length === 0 ? (
            <div style={{ padding: 16, fontSize: 12.5, color: theme.fgMuted }}>Nada retido. O portão de qualidade não segurou nenhum registro.</div>
          ) : (
            <div style={{ maxHeight: 520, overflowY: 'auto', padding: 12, display: 'flex', flexDirection: 'column', gap: 8 }}>
              {q.map((x) => (
                <button key={x.id} onClick={() => setSel(x.id)} style={{ textAlign: 'left', padding: 11, borderRadius: 10, border: `1px solid ${x.id === sel ? theme.sky : theme.border}`, background: x.id === sel ? theme.hover : 'transparent', cursor: 'pointer' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6, flexWrap: 'wrap' }}>
                    <Badge tone={x.resolvido ? 'pos' : 'warn'}>{x.resolvido ? 'resolvido' : 'aberto'}</Badge>
                    <Badge tone="muted">{x.dimensao}</Badge>
                    <span style={{ marginLeft: 'auto', fontSize: 10.5, color: theme.fgSubtle }}>{haQuanto(x.criado_em)}</span>
                  </div>
                  <div style={{ fontFamily: 'var(--font-mono), monospace', fontSize: 11.5, color: theme.fg }}>{x.fonte_chave}</div>
                  <div style={{ marginTop: 4, fontSize: 12, color: theme.fgMuted, lineHeight: 1.4, overflow: 'hidden', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical' }}>{x.motivo}</div>
                </button>
              ))}
            </div>
          )}
        </Card>

        <Card>
          <SectionLabel>Detalhe · motivo e registro retido</SectionLabel>
          {atual ? (
            <div style={{ marginTop: 12 }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 12, fontSize: 12 }}>
                {[['Fonte / chave', atual.fonte_chave], ['Camada', atual.camada], ['Dimensão', atual.dimensao], ['Retido em', new Date(atual.criado_em).toLocaleString('pt-BR')]].map(([k, v]) => (
                  <div key={k}>
                    <div style={{ fontSize: 10, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase', color: theme.fgSubtle }}>{k}</div>
                    <div style={{ marginTop: 3, color: theme.fg, fontWeight: 600, wordBreak: 'break-all' }}>{v}</div>
                  </div>
                ))}
              </div>
              <div style={{ fontSize: 12.5, color: theme.fg, lineHeight: 1.5, marginBottom: 12 }}><b>Motivo:</b> {atual.motivo}</div>
              <pre style={{ margin: 0, maxHeight: 320, overflow: 'auto', padding: 12, borderRadius: 10, background: theme.hover, fontSize: 11, lineHeight: 1.5, color: theme.fgMuted, whiteSpace: 'pre-wrap', wordBreak: 'break-all' }}>
                {JSON.stringify(atual.payload, null, 2)}
              </pre>
              <div style={{ marginTop: 10, fontSize: 11, color: theme.fgSubtle }}>Liberar/descartar pelo admin ainda não existe (ação privilegiada, entra com o audit_log). Hoje: migration nova.</div>
            </div>
          ) : <div style={{ marginTop: 12, fontSize: 12.5, color: theme.fgMuted }}>Selecione um item.</div>}
        </Card>
      </div>

      <FilaPosts posts={posts} onDecidido={(id) => setPosts((p) => (p ?? []).filter((x) => x.id !== id))} />
    </>
  );
}

function FilaPosts({ posts, onDecidido }: { posts: PostNaFila[] | null; onDecidido: (id: string) => void }) {
  const { theme } = useAdmTheme();
  const [sel, setSel] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const atual = (posts ?? []).find((p) => p.id === sel) ?? (posts ?? [])[0] ?? null;

  async function decidir(decisao: 'aprovado' | 'recusado') {
    if (!atual) return;
    let motivo: string | undefined;
    if (decisao === 'recusado') {
      motivo = window.prompt('Motivo da recusa (obrigatório):')?.trim();
      if (!motivo) return;
    }
    setOcupado(true); setMsg(null);
    try {
      const novo = await revisarPost(atual.id, decisao, motivo);
      setMsg(`${atual.titulo}: ${novo}`);
      onDecidido(atual.id); setSel(null);
    } catch (e: any) {
      setMsg(`Falha: ${e?.message ?? e}`);
    } finally { setOcupado(false); }
  }

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 1.4fr', gap: 12, alignItems: 'start' }}>
      <Card padding={0}>
        <div style={{ padding: '14px 16px', borderBottom: `1px solid ${theme.border}`, display: 'flex', alignItems: 'center', gap: 8 }}><SectionLabel>Fila editorial de posts</SectionLabel><Selo tipo="real" /></div>
        {posts == null ? <div style={{ padding: 16, fontSize: 12, color: theme.fgMuted }}>…</div> : posts.length === 0 ? (
          <div style={{ padding: 16, fontSize: 12.5, color: theme.fgMuted }}>Nenhum post aguardando revisão.</div>
        ) : (
          <div style={{ maxHeight: 520, overflowY: 'auto', padding: 12, display: 'flex', flexDirection: 'column', gap: 8 }}>
            {posts.map((p) => (
              <button key={p.id} onClick={() => setSel(p.id)} style={{ textAlign: 'left', padding: 11, borderRadius: 10, border: `1px solid ${p.id === atual?.id ? theme.sky : theme.border}`, background: p.id === atual?.id ? theme.hover : 'transparent', cursor: 'pointer' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginBottom: 6, flexWrap: 'wrap' }}>
                  <Badge tone="warn">{p.confianca_ia == null ? 'sem confiança' : `confiança ${p.confianca_ia.toFixed(2)}`}</Badge>
                  <Badge tone="muted">{p.tipo}</Badge>
                  <span style={{ marginLeft: 'auto', fontSize: 10.5, color: theme.fgSubtle }}>{new Date(p.data_fato).toLocaleDateString('pt-BR')}</span>
                </div>
                <div style={{ fontSize: 12.5, fontWeight: 600, color: theme.fg }}>{p.titulo}</div>
              </button>
            ))}
          </div>
        )}
      </Card>

      <Card>
        <SectionLabel>Post · texto que irá ao feed</SectionLabel>
        {atual ? (
          <div style={{ marginTop: 12 }}>
            <div style={{ fontSize: 15, fontWeight: 700, color: theme.fg, marginBottom: 10 }}>{atual.titulo}</div>
            <div style={{ fontSize: 13, color: theme.fg, lineHeight: 1.55, whiteSpace: 'pre-wrap', marginBottom: 12 }}>{atual.corpo}</div>
            <div style={{ fontSize: 11.5, color: theme.fgMuted, lineHeight: 1.6, marginBottom: 14 }}>
              Fonte: <a href={atual.source_url} target="_blank" rel="noreferrer" style={{ color: theme.sky, wordBreak: 'break-all' }}>{atual.source_url}</a><br />
              {atual.n_perfis} perfis vinculados · gerador {atual.gerador} · gerado {haQuanto(atual.gerado_em)}
            </div>
            <div style={{ display: 'flex', gap: 8, opacity: ocupado ? 0.5 : 1, pointerEvents: ocupado ? 'none' : 'auto' }}>
              <Button variant="primary" icon="check" onClick={() => decidir('aprovado')}>Aprovar e publicar</Button>
              <Button variant="secondary" icon="x" onClick={() => decidir('recusado')}>Recusar</Button>
            </div>
            <div style={{ marginTop: 10, fontSize: 11, color: theme.fgSubtle }}>Confira o texto contra a fonte antes de aprovar. A decisão fica registrada com o seu usuário.</div>
          </div>
        ) : <div style={{ marginTop: 12, fontSize: 12.5, color: theme.fgMuted }}>Selecione um post.</div>}
        {msg ? <div style={{ marginTop: 10, fontSize: 12, color: msg.startsWith('Falha') ? theme.neg : theme.pos }}>{msg}</div> : null}
      </Card>
    </div>
  );
}
