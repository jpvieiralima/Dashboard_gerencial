'use client';
import { useSLARisco } from '../../hooks/useDashboard';

const statusColor: Record<string, string> = {
  VIOLADO: 'hsl(var(--danger))',
  PROXIMO: 'hsl(var(--warning))',
  DENTRO: 'hsl(var(--success))',
};

export function SLARiscoPanel() {
  const { data, isLoading } = useSLARisco();

  if (isLoading) {
    return (
      <div className="space-y-2">
        {[...Array(5)].map((_, i) => (
          <div key={i} className="h-14 bg-muted/20 animate-pulse" style={{ borderRadius: '2px' }} />
        ))}
      </div>
    );
  }

  const items = data ?? [];

  if (items.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-10 text-[hsl(var(--muted-foreground))]">
        <span className="text-2xl mb-2">◇</span>
        <p className="text-[12px]">Nenhum chamado em risco de SLA</p>
      </div>
    );
  }

  return (
    <div className="space-y-1.5 max-h-80 overflow-y-auto pr-1">
      {items.map((item: any) => {
        const color = statusColor[item.slaStatus] ?? 'hsl(var(--muted-foreground))';
        return (
          <div
            key={item.codigo}
            className="flex items-start justify-between p-3 bg-[hsl(var(--secondary)/0.6)] border border-border hover:border-[hsl(var(--primary)/0.3)] transition-colors gap-3"
            style={{ borderRadius: '2px' }}
          >
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2 mb-1">
                <span className="text-[10px] text-[hsl(var(--muted-foreground))] font-mono tabular-nums">#{item.codigo}</span>
                {item.prioridade && (
                  <span className="text-[10px] px-1.5 py-0.5 bg-muted/50 text-[hsl(var(--muted-foreground))] border border-border" style={{ borderRadius: '2px' }}>
                    {item.prioridade.descricao}
                  </span>
                )}
                <span
                  className="helios-pill"
                  style={{
                    background: `color-mix(in oklab, ${color} 14%, transparent)`,
                    borderColor: `color-mix(in oklab, ${color} 50%, transparent)`,
                    color,
                  }}
                >
                  <span className="w-1.5 h-1.5 rounded-full flex-shrink-0" style={{ background: color }} />
                  {item.slaStatus}
                </span>
              </div>
              <p className="text-[12px] text-foreground font-medium truncate">{item.titulo}</p>
              <p className="text-[10px] text-[hsl(var(--muted-foreground))] mt-0.5 font-mono">
                {item.cliente?.nome ?? '—'} · {item.atendente?.nome ?? 'Sem atendente'}
              </p>
            </div>

            <div className="text-right flex-shrink-0">
              {item.slaPercentual !== null && (
                <>
                  <p
                    className="text-[16px] font-bold font-mono tabular-nums"
                    style={{
                      color: item.slaPercentual >= 100 ? 'hsl(var(--danger))' :
                             item.slaPercentual >= 80  ? 'hsl(var(--warning))' :
                             'hsl(var(--success))'
                    }}
                  >
                    {item.slaPercentual?.toFixed(0)}%
                  </p>
                  <p className="text-[9.5px] text-[hsl(var(--muted-foreground))]">do SLA</p>
                </>
              )}
              {item.slaHorasUteis && (
                <p className="text-[9.5px] text-[hsl(var(--muted-foreground))] font-mono tabular-nums">{item.slaHorasUteis?.toFixed(1)}h uteis</p>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
