'use client';
import React, { useState } from 'react';
import { useComparativoAnual } from '../../hooks/useDashboard';

function VariacaoBadge({ valor }: { valor: number | null }) {
  if (valor === null || valor === undefined) {
    return <span className="text-[10px] text-[hsl(var(--muted-foreground))] font-mono">--</span>;
  }

  const isPositive = valor > 0;
  const isNegative = valor < 0;

  const color = isPositive
    ? 'hsl(var(--success))'
    : isNegative
    ? 'hsl(var(--danger))'
    : 'hsl(var(--muted-foreground))';

  const icon = isPositive ? '▲' : isNegative ? '▼' : '·';

  return (
    <span
      className="helios-pill font-mono tabular-nums"
      style={{
        background: `color-mix(in oklab, ${color} 14%, transparent)`,
        borderColor: `color-mix(in oklab, ${color} 50%, transparent)`,
        color,
      }}
    >
      {icon} {Math.abs(valor).toFixed(1)}%
    </span>
  );
}

function VariacaoBadgeInvertida({ valor }: { valor: number | null }) {
  if (valor === null || valor === undefined) {
    return <span className="text-[10px] text-[hsl(var(--muted-foreground))] font-mono">--</span>;
  }

  const isPositive = valor > 0;
  const isNegative = valor < 0;

  // Inverted: decrease = good, increase = bad
  const color = isNegative
    ? 'hsl(var(--success))'
    : isPositive
    ? 'hsl(var(--danger))'
    : 'hsl(var(--muted-foreground))';

  const icon = isPositive ? '▲' : isNegative ? '▼' : '·';

  return (
    <span
      className="helios-pill font-mono tabular-nums"
      style={{
        background: `color-mix(in oklab, ${color} 14%, transparent)`,
        borderColor: `color-mix(in oklab, ${color} 50%, transparent)`,
        color,
      }}
    >
      {icon} {Math.abs(valor).toFixed(1)}%
    </span>
  );
}

export function ComparativoAnual() {
  const anoCorrente = new Date().getFullYear();
  const [anoAtual, setAnoAtual] = useState(anoCorrente);
  const [anoAnterior, setAnoAnterior] = useState(anoCorrente - 1);
  const { data, isLoading, isError } = useComparativoAnual(anoAtual, anoAnterior);

  const anos = Array.from({ length: 5 }, (_, i) => anoCorrente - i);

  const selectCls = "bg-[hsl(var(--secondary))] border border-border text-foreground text-[11px] px-2.5 py-[5px] focus:outline-none focus:border-[hsl(var(--primary))]";

  return (
    <div className="space-y-4">
      {/* Year selectors */}
      <div className="dashboard-card">
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex items-center gap-2">
            <label className="text-[10px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">Ano atual:</label>
            <select value={anoAtual} onChange={(e) => setAnoAtual(Number(e.target.value))} className={selectCls} style={{ borderRadius: '2px' }}>
              {anos.map((a) => <option key={a} value={a}>{a}</option>)}
            </select>
          </div>
          <div className="flex items-center gap-2">
            <label className="text-[10px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">Comparar com:</label>
            <select value={anoAnterior} onChange={(e) => setAnoAnterior(Number(e.target.value))} className={selectCls} style={{ borderRadius: '2px' }}>
              {anos.map((a) => <option key={a} value={a}>{a}</option>)}
            </select>
          </div>
        </div>
      </div>

      {isLoading && (
        <div className="dashboard-card">
          <div className="h-64 bg-muted/20 animate-pulse" style={{ borderRadius: '2px' }} />
        </div>
      )}

      {isError && (
        <div className="dashboard-card text-center text-[hsl(var(--muted-foreground))] py-8 text-[12px]">
          Erro ao carregar comparativo. Tente novamente.
        </div>
      )}

      {data && (
        <>
          {/* Summary cards */}
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
            {[
              { label: 'Total Chamados', atual: data.totais_atual?.total, anterior: data.totais_anterior?.total, variacao: data.variacao_totais?.total, invertido: false },
              { label: 'Encerrados', atual: data.totais_atual?.encerrados, anterior: data.totais_anterior?.encerrados, variacao: data.variacao_totais?.encerrados, invertido: false },
              { label: 'Taxa SLA', atual: data.totais_atual?.taxa_sla != null ? `${data.totais_atual.taxa_sla}%` : '--', anterior: data.totais_anterior?.taxa_sla != null ? `${data.totais_anterior.taxa_sla}%` : '--', variacao: data.variacao_totais?.taxa_sla, invertido: false },
              { label: 'TMA', atual: data.totais_atual?.tma_horas != null ? `${data.totais_atual.tma_horas}h` : '--', anterior: data.totais_anterior?.tma_horas != null ? `${data.totais_anterior.tma_horas}h` : '--', variacao: data.variacao_totais?.tma_horas, invertido: true },
              { label: 'TME', atual: data.totais_atual?.tme_minutos != null ? `${data.totais_atual.tme_minutos}min` : '--', anterior: data.totais_anterior?.tme_minutos != null ? `${data.totais_anterior.tme_minutos}min` : '--', variacao: data.variacao_totais?.tme_minutos, invertido: true },
            ].map((item) => (
              <div key={item.label} className="dashboard-card text-center">
                <p className="label-xs mb-2">{item.label}</p>
                <p className="text-[20px] font-semibold font-mono tabular-nums text-foreground">{item.atual ?? '--'}</p>
                <p className="text-[10px] text-[hsl(var(--muted-foreground))] mt-1 font-mono">
                  {anoAnterior}: {item.anterior ?? '--'}
                </p>
                <div className="mt-2">
                  {item.invertido
                    ? <VariacaoBadgeInvertida valor={item.variacao} />
                    : <VariacaoBadge valor={item.variacao} />
                  }
                </div>
              </div>
            ))}
          </div>

          {/* Monthly comparison table */}
          <div className="dashboard-card overflow-x-auto">
            <h2 className="label-xs mb-4">Comparativo Mensal</h2>
            <div className="border border-border" style={{ borderRadius: '2px' }}>
              <table className="w-full text-[12px]">
                <thead>
                  <tr className="border-b border-border bg-[hsl(var(--secondary))]">
                    <th className="text-left py-2 px-2 text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">Mes</th>
                    <th className="text-right py-2 px-2 text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]" colSpan={2}>Total</th>
                    <th className="text-center py-2 px-1 w-16"></th>
                    <th className="text-right py-2 px-2 text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]" colSpan={2}>Encerrados</th>
                    <th className="text-center py-2 px-1 w-16"></th>
                    <th className="text-right py-2 px-2 text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]" colSpan={2}>TMA (h)</th>
                    <th className="text-center py-2 px-1 w-16"></th>
                    <th className="text-right py-2 px-2 text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]" colSpan={2}>TME (min)</th>
                    <th className="text-center py-2 px-1 w-16"></th>
                  </tr>
                  <tr className="border-b border-border/50 text-[9px] text-[hsl(var(--muted2))]">
                    <th></th>
                    <th className="text-right py-1 px-2">{anoAtual}</th>
                    <th className="text-right py-1 px-2">{anoAnterior}</th>
                    <th className="text-center py-1 px-1">var.</th>
                    <th className="text-right py-1 px-2">{anoAtual}</th>
                    <th className="text-right py-1 px-2">{anoAnterior}</th>
                    <th className="text-center py-1 px-1">var.</th>
                    <th className="text-right py-1 px-2">{anoAtual}</th>
                    <th className="text-right py-1 px-2">{anoAnterior}</th>
                    <th className="text-center py-1 px-1">var.</th>
                    <th className="text-right py-1 px-2">{anoAtual}</th>
                    <th className="text-right py-1 px-2">{anoAnterior}</th>
                    <th className="text-center py-1 px-1">var.</th>
                  </tr>
                </thead>
                <tbody>
                  {(data.meses ?? []).map((m: any) => (
                    <tr key={m.mes} className="border-b border-border/30 hover:bg-[hsl(var(--secondary)/0.3)]">
                      <td className="py-2 px-2 font-medium capitalize">{m.label}</td>
                      <td className="text-right py-2 px-2 font-mono tabular-nums">{m.atual?.total ?? 0}</td>
                      <td className="text-right py-2 px-2 font-mono tabular-nums text-[hsl(var(--muted-foreground))]">{m.anterior?.total ?? 0}</td>
                      <td className="text-center py-2 px-1"><VariacaoBadge valor={m.variacao?.total} /></td>
                      <td className="text-right py-2 px-2 font-mono tabular-nums">{m.atual?.encerrados ?? 0}</td>
                      <td className="text-right py-2 px-2 font-mono tabular-nums text-[hsl(var(--muted-foreground))]">{m.anterior?.encerrados ?? 0}</td>
                      <td className="text-center py-2 px-1"><VariacaoBadge valor={m.variacao?.encerrados} /></td>
                      <td className="text-right py-2 px-2 font-mono tabular-nums">{m.atual?.tma_horas ?? '--'}</td>
                      <td className="text-right py-2 px-2 font-mono tabular-nums text-[hsl(var(--muted-foreground))]">{m.anterior?.tma_horas ?? '--'}</td>
                      <td className="text-center py-2 px-1"><VariacaoBadgeInvertida valor={m.variacao?.tma_horas} /></td>
                      <td className="text-right py-2 px-2 font-mono tabular-nums">{m.atual?.tme_minutos ?? '--'}</td>
                      <td className="text-right py-2 px-2 font-mono tabular-nums text-[hsl(var(--muted-foreground))]">{m.anterior?.tme_minutos ?? '--'}</td>
                      <td className="text-center py-2 px-1"><VariacaoBadgeInvertida valor={m.variacao?.tme_minutos} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
