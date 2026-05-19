'use client';
import { useState, useEffect } from 'react';
import { useChamados } from '../../hooks/useDashboard';

/* ─── Helios SLA pills ─────────────────────────────────────── */
const SLA_BADGE: Record<string, { label: string; color: string }> = {
  DENTRO:  { label: 'No prazo',  color: 'hsl(var(--success))' },
  PROXIMO: { label: 'Proximo',   color: 'hsl(var(--warning))' },
  VIOLADO: { label: 'Violado',   color: 'hsl(var(--danger))' },
  NA:      { label: '—',         color: 'hsl(var(--muted-foreground))' },
};

function formatDate(iso?: string | null) {
  if (!iso) return '—';
  try {
    const d = new Date(iso);
    return d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', year: '2-digit', hour: '2-digit', minute: '2-digit' });
  } catch {
    return '—';
  }
}

function formatDuration(minutos?: number | null) {
  if (!minutos) return '—';
  const h = Math.floor(minutos / 60);
  const m = minutos % 60;
  if (h === 0) return `${m}min`;
  return `${h}h${m > 0 ? ` ${m}min` : ''}`;
}

/* ─── Helios Pill ──────────────────────────────────────────── */
function Pill({ color, children, dot = false }: { color: string; children: React.ReactNode; dot?: boolean }) {
  return (
    <span
      className="helios-pill"
      style={{
        background: `color-mix(in oklab, ${color} 14%, transparent)`,
        borderColor: `color-mix(in oklab, ${color} 50%, transparent)`,
        color,
      }}
    >
      {dot && <span className="w-1.5 h-1.5 rounded-full flex-shrink-0" style={{ background: color }} />}
      {children}
    </span>
  );
}

/* ─── TH helper ────────────────────────────────────────────── */
function TH({ children, className = '' }: { children: React.ReactNode; className?: string }) {
  return (
    <th className={`text-left px-3 py-2 text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))] whitespace-nowrap ${className}`}>
      {children}
    </th>
  );
}

export function TabelaChamados() {
  const [page, setPage] = useState(1);
  const PAGE_SIZE = 30;
  const [buscaCodigo, setBuscaCodigo] = useState('');
  const [debouncedBusca, setDebouncedBusca] = useState('');

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedBusca(buscaCodigo), 400);
    return () => clearTimeout(timer);
  }, [buscaCodigo]);

  useEffect(() => {
    setPage(1);
  }, [debouncedBusca]);

  const { data, isLoading, isFetching } = useChamados(page, PAGE_SIZE, debouncedBusca || undefined);

  const chamados = data?.chamados ?? [];
  const total = data?.total ?? 0;
  const totalPages = data?.total_pages ?? 1;

  return (
    <div className="space-y-3">
      {/* Search bar — Helios style */}
      <div className="flex items-center gap-3">
        <div className="relative flex-1 max-w-xs">
          <span className="absolute left-2.5 top-1/2 -translate-y-1/2 text-[hsl(var(--muted-foreground))] text-sm">⌕</span>
          <input
            type="text"
            value={buscaCodigo}
            onChange={(e) => setBuscaCodigo(e.target.value)}
            placeholder="Buscar por numero ou titulo..."
            className="w-full pl-8 pr-8 py-[6px] text-[12px] bg-[hsl(var(--secondary))] border border-border text-foreground placeholder:text-[hsl(var(--muted2))] focus:outline-none focus:border-[hsl(var(--primary))] transition-colors font-sans"
            style={{ borderRadius: '2px' }}
          />
          {buscaCodigo && (
            <button
              onClick={() => setBuscaCodigo('')}
              className="absolute right-2 top-1/2 -translate-y-1/2 text-[hsl(var(--muted-foreground))] hover:text-foreground text-xs"
            >
              ✕
            </button>
          )}
        </div>
        {buscaCodigo && (
          <span className="text-[10px] font-mono text-[hsl(var(--muted-foreground))]">
            {debouncedBusca ? `Busca: ${debouncedBusca}` : 'Aguardando...'}
          </span>
        )}
      </div>

      {/* Count */}
      <div className="flex items-center justify-between text-[10.5px] text-[hsl(var(--muted-foreground))] px-0.5 font-mono tabular-nums">
        <span>
          {total > 0
            ? `${(page - 1) * PAGE_SIZE + 1}–${Math.min(page * PAGE_SIZE, total)} de ${total.toLocaleString('pt-BR')} chamados`
            : 'Nenhum chamado encontrado'}
        </span>
        {isFetching && <span className="text-[hsl(var(--primary))] animate-pulse">atualizando...</span>}
      </div>

      {/* Table — Helios dense */}
      <div className="overflow-x-auto border border-border" style={{ borderRadius: '2px' }}>
        <table className="w-full text-[12px]">
          <thead>
            <tr className="border-b border-border bg-[hsl(var(--secondary))]">
              <TH>#</TH>
              <TH className="min-w-[200px]">Titulo</TH>
              <TH>Status</TH>
              <TH>Prioridade</TH>
              <TH>SLA</TH>
              <TH>Tecnico</TH>
              <TH>Cliente</TH>
              <TH>Abertura</TH>
              <TH>TMA</TH>
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              [...Array(10)].map((_, i) => (
                <tr key={i} className="border-b border-border/50">
                  {[...Array(9)].map((_, j) => (
                    <td key={j} className="px-3 py-2">
                      <div className="h-3.5 bg-muted/30 animate-pulse" style={{ borderRadius: '1px' }} />
                    </td>
                  ))}
                </tr>
              ))
            ) : chamados.length === 0 ? (
              <tr>
                <td colSpan={9} className="px-3 py-12 text-center text-[hsl(var(--muted-foreground))]">
                  Nenhum chamado encontrado com os filtros selecionados
                </td>
              </tr>
            ) : (
              chamados.map((c: any) => {
                const slaBadge = SLA_BADGE[c.sla_status] ?? SLA_BADGE.NA;
                const prioColor =
                  c.prioridade === 'Critica' || c.prioridade === 'Crítica' ? 'hsl(var(--danger))' :
                  c.prioridade === 'Alta' ? 'hsl(var(--warning))' :
                  c.prioridade === 'Media' || c.prioridade === 'Média' ? 'hsl(38 92% 70%)' :
                  c.prioridade === 'Baixa' ? 'hsl(var(--primary))' : 'hsl(var(--muted-foreground))';

                return (
                  <tr
                    key={c.id}
                    className="border-b border-border/50 hover:bg-[hsl(var(--secondary)/0.5)] transition-colors"
                  >
                    <td className="px-3 py-[9px] font-mono text-[11px] text-[hsl(var(--muted-foreground))] tabular-nums">{c.codigo}</td>
                    <td className="px-3 py-[9px] max-w-[250px]">
                      <span className="block truncate text-foreground" title={c.titulo}>
                        {c.titulo}
                      </span>
                      {c.categoria && (
                        <span className="text-[10px] text-[hsl(var(--muted2))] truncate block">{c.categoria}</span>
                      )}
                    </td>
                    <td className="px-3 py-[9px]">
                      <span className="flex items-center gap-1.5 whitespace-nowrap">
                        <span
                          className="w-1.5 h-1.5 rounded-full flex-shrink-0"
                          style={{
                            background: c.encerrado ? 'hsl(var(--success))' :
                                       c.cancelado ? 'hsl(var(--muted-foreground))' :
                                       'hsl(var(--warning))'
                          }}
                        />
                        <span className="text-[11px] text-foreground">{c.status_descricao ?? '—'}</span>
                      </span>
                    </td>
                    <td className="px-3 py-[9px]">
                      <span className="text-[11px] font-medium" style={{ color: prioColor }}>{c.prioridade ?? '—'}</span>
                    </td>
                    <td className="px-3 py-[9px]">
                      <Pill color={slaBadge.color} dot>
                        {slaBadge.label}
                        {c.sla_percentual != null && c.sla_status !== 'NA' && (
                          <span className="opacity-70 ml-0.5">{c.sla_percentual}%</span>
                        )}
                      </Pill>
                    </td>
                    <td className="px-3 py-[9px] text-[11px] text-foreground whitespace-nowrap">
                      {c.atendente ?? <span className="text-[hsl(var(--muted-foreground))]">—</span>}
                    </td>
                    <td className="px-3 py-[9px] text-[11px] text-foreground max-w-[150px]">
                      <span className="truncate block" title={c.cliente}>{c.cliente ?? '—'}</span>
                    </td>
                    <td className="px-3 py-[9px] text-[11px] text-[hsl(var(--muted-foreground))] font-mono tabular-nums whitespace-nowrap">
                      {formatDate(c.data_abertura)}
                    </td>
                    <td className="px-3 py-[9px] text-[11px] text-[hsl(var(--muted-foreground))] font-mono tabular-nums whitespace-nowrap">
                      {formatDuration(c.tma_minutos)}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination — Helios style */}
      {totalPages > 1 && (
        <div className="flex items-center justify-center gap-1.5 pt-1">
          <button
            onClick={() => setPage(p => Math.max(1, p - 1))}
            disabled={page === 1}
            className="px-2 py-1 border border-border text-[11px] text-[hsl(var(--muted-foreground))] hover:bg-[hsl(var(--secondary))] disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
            style={{ borderRadius: '2px' }}
          >
            ‹
          </button>

          <div className="flex items-center gap-1">
            {Array.from({ length: Math.min(7, totalPages) }, (_, i) => {
              let pageNum: number;
              if (totalPages <= 7) {
                pageNum = i + 1;
              } else if (page <= 4) {
                pageNum = i + 1;
              } else if (page >= totalPages - 3) {
                pageNum = totalPages - 6 + i;
              } else {
                pageNum = page - 3 + i;
              }
              return (
                <button
                  key={pageNum}
                  onClick={() => setPage(pageNum)}
                  className={`w-7 h-7 text-[11px] font-mono tabular-nums transition-colors ${
                    pageNum === page
                      ? 'bg-[hsl(var(--primary))] text-white font-semibold'
                      : 'hover:bg-[hsl(var(--secondary))] text-[hsl(var(--muted-foreground))]'
                  }`}
                  style={{ borderRadius: '2px' }}
                >
                  {pageNum}
                </button>
              );
            })}
          </div>

          <button
            onClick={() => setPage(p => Math.min(totalPages, p + 1))}
            disabled={page === totalPages}
            className="px-2 py-1 border border-border text-[11px] text-[hsl(var(--muted-foreground))] hover:bg-[hsl(var(--secondary))] disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
            style={{ borderRadius: '2px' }}
          >
            ›
          </button>
        </div>
      )}
    </div>
  );
}
