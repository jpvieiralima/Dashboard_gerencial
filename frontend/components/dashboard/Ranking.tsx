'use client';
import { useRankingAtendentes, useRankingClientes } from '../../hooks/useDashboard';

function RankingSkeleton() {
  return (
    <div className="space-y-2">
      {[...Array(8)].map((_, i) => (
        <div key={i} className="flex items-center gap-3">
          <div className="w-5 h-3.5 bg-muted/30 animate-pulse" style={{ borderRadius: '1px' }} />
          <div className="flex-1 h-3.5 bg-muted/30 animate-pulse" style={{ borderRadius: '1px' }} />
          <div className="w-12 h-3.5 bg-muted/30 animate-pulse" style={{ borderRadius: '1px' }} />
        </div>
      ))}
    </div>
  );
}

export function RankingAtendentes() {
  const { data, isLoading } = useRankingAtendentes(10);
  if (isLoading) return <RankingSkeleton />;

  const items = data ?? [];
  const maxTotal = items[0]?.total ?? 1;

  return (
    <div className="space-y-2">
      {items.map((item: any, i: number) => (
        <div key={item.atendenteId} className="space-y-1">
          <div className="flex items-center justify-between text-[12px]">
            <div className="flex items-center gap-2 min-w-0">
              <span className="text-[10px] font-mono text-[hsl(var(--muted2))] w-4 text-right flex-shrink-0 tabular-nums">
                {i + 1}
              </span>
              <span className="truncate text-foreground">{item.nome}</span>
            </div>
            <div className="flex items-center gap-3 ml-2 flex-shrink-0">
              {item.tma_horas != null && (
                <span className="text-[10px] text-[hsl(var(--muted-foreground))] font-mono tabular-nums">{item.tma_horas}h</span>
              )}
              <span className="font-semibold text-[12px] font-mono tabular-nums text-foreground">{item.total}</span>
            </div>
          </div>
          <div className="h-[3px] bg-muted/20 overflow-hidden ml-6" style={{ borderRadius: '1px' }}>
            <div
              className="h-full bg-[hsl(var(--primary)/0.4)] transition-all duration-500"
              style={{ width: `${(item.total / maxTotal) * 100}%`, borderRadius: '1px' }}
            />
          </div>
        </div>
      ))}

      {items.length === 0 && (
        <p className="text-[hsl(var(--muted-foreground))] text-[12px] text-center py-8">Sem dados no periodo</p>
      )}
    </div>
  );
}

export function RankingClientes() {
  const { data, isLoading } = useRankingClientes(10);
  if (isLoading) return <RankingSkeleton />;

  const items = data ?? [];
  const maxTotal = items[0]?.total ?? 1;

  return (
    <div className="space-y-2">
      {items.map((item: any, i: number) => (
        <div key={item.clienteId} className="space-y-1">
          <div className="flex items-center justify-between text-[12px]">
            <div className="flex items-center gap-2 min-w-0">
              <span className="text-[10px] font-mono text-[hsl(var(--muted2))] w-4 text-right flex-shrink-0 tabular-nums">
                {i + 1}
              </span>
              <span className="truncate text-foreground">{item.nome}</span>
            </div>
            <span className="font-semibold text-[12px] font-mono tabular-nums ml-2 flex-shrink-0 text-foreground">{item.total}</span>
          </div>
          <div className="h-[3px] bg-muted/20 overflow-hidden ml-6" style={{ borderRadius: '1px' }}>
            <div
              className="h-full bg-[hsl(var(--primary)/0.4)] transition-all duration-500"
              style={{ width: `${(item.total / maxTotal) * 100}%`, borderRadius: '1px' }}
            />
          </div>
        </div>
      ))}

      {items.length === 0 && (
        <p className="text-[hsl(var(--muted-foreground))] text-[12px] text-center py-8">Sem dados no periodo</p>
      )}
    </div>
  );
}
