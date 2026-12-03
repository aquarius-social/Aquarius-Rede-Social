'use client';
import { useEffect, useState } from 'react';
import { useAdmTheme } from '../../lib/theme';
import { Card, PageHeader, SectionLabel, Badge, Selo } from '../../components/ui';
import { Icon } from '../../components/Icon';
import { equipe, haQuanto, type MembroEquipe } from '../../lib/admin';
import { useAuth } from '../../lib/auth';

// Equipe — membros REAIS de admin_roles (migration 0043). Papéis e permissões
// finas (publicar, moderar, exportar) ainda não existem no banco: hoje quem está
// em admin_roles tem acesso total de leitura ao admin. A matriz do protótipo
// fica como DEFINIÇÃO a implementar, não como estado.
const PERMISSOES = [
  'Publicar posts no feed', 'Editar texto gerado', 'Corrigir / retratar publicado', 'Remover / manter conteúdo',
  'Suspender / banir usuário', 'Exportar dados DaaS', 'Gerir contratos DaaS', 'Alterar feature flags', 'Gerir equipe e papéis',
];

export default function Equipe() {
  const { theme } = useAdmTheme();
  const { session } = useAuth();
  const [m, setM] = useState<MembroEquipe[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => { equipe().then(setM).catch((e) => setErro(e?.message ?? 'Falha')); }, []);

  const papeis = (m ?? []).reduce<Record<string, number>>((a, x) => ({ ...a, [x.papel]: (a[x.papel] ?? 0) + 1 }), {});

  return (
    <>
      <PageHeader title="Equipe & Permissões" subtitle="Quem tem acesso ao admin (tabela admin_roles). Inclusão de membros: por SQL, com superadmin." />
      {erro ? <div style={{ marginBottom: 12, padding: '10px 14px', borderRadius: 10, background: theme.negSoft, color: theme.neg, fontSize: 12.5 }}>Falha ao ler o banco: {erro}</div> : null}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 14 }}>
        {Object.entries(papeis).map(([p, n]) => (
          <Card key={p} padding={16}>
            <Badge tone="accent">{n} membro{n === 1 ? '' : 's'}</Badge>
            <div style={{ marginTop: 12, fontSize: 16, fontWeight: 800, color: theme.fg }}>{p}</div>
            <div style={{ marginTop: 4 }}><Selo tipo="real" /></div>
          </Card>
        ))}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1.2fr 1fr', gap: 12, alignItems: 'start' }}>
        <Card padding={0}>
          <div style={{ padding: '14px 16px', borderBottom: `1px solid ${theme.border}`, display: 'flex', alignItems: 'center', gap: 8 }}><SectionLabel>Membros da equipe</SectionLabel><Selo tipo="real" /></div>
          {m == null ? <div style={{ padding: 16, fontSize: 12, color: theme.fgMuted }}>…</div> : m.map((x, i) => (
            <div key={x.user_id} style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '13px 16px', borderBottom: i < m.length - 1 ? `1px solid ${theme.border}` : 'none' }}>
              <span style={{ width: 34, height: 34, borderRadius: 9999, background: 'linear-gradient(135deg,#0D2B5E,#2E7DD1)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#fff', fontSize: 11, fontWeight: 800, flexShrink: 0 }}>
                {(x.email ?? '?').slice(0, 2).toUpperCase()}
              </span>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                  <span style={{ fontFamily: 'var(--font-mono), monospace', fontSize: 12.5, fontWeight: 600, color: theme.fg }}>{x.email ?? '(sem e-mail)'}</span>
                  {session?.user?.id === x.user_id ? <Badge tone="pos">você</Badge> : null}
                </div>
                <div style={{ marginTop: 2, fontSize: 11, color: theme.fgSubtle }}>no admin desde {new Date(x.criado_em).toLocaleDateString('pt-BR')} · último acesso {haQuanto(x.ultimo_acesso)}</div>
              </div>
              <Badge tone="accent">{x.papel}</Badge>
            </div>
          ))}
        </Card>

        <Card padding={0}>
          <div style={{ padding: '14px 16px', borderBottom: `1px solid ${theme.border}` }}>
            <SectionLabel>Permissões finas · a implementar</SectionLabel>
            <div style={{ marginTop: 4, fontSize: 11.5, color: theme.fgMuted, lineHeight: 1.5 }}>Hoje qualquer membro de admin_roles lê todo o admin; ações de escrita ainda não existem. A matriz abaixo é a definição do protótipo.</div>
          </div>
          {PERMISSOES.map((p, i) => (
            <div key={p} style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '11px 16px', borderBottom: i < PERMISSOES.length - 1 ? `1px solid ${theme.border}` : 'none' }}>
              <Icon name="x" size={13} color={theme.fgSubtle} />
              <span style={{ flex: 1, fontSize: 13, color: theme.fgMuted }}>{p}</span>
              <Badge tone="muted">não existe ainda</Badge>
            </div>
          ))}
        </Card>
      </div>
    </>
  );
}
