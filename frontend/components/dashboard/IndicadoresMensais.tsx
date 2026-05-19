'use client';
import { useState } from 'react';
import { useIndicadoresMensais } from '../../hooks/useDashboard';

const META = { taxa_resolucao_prazo: 95, tma_horas: 10, tme_minutos: 60, percentual_reabertos: 20 };

function MetaCell({ value, meta, higherIsBetter = true, unit = '' }: {
  value: number | null; meta: number; higherIsBetter?: boolean; unit?: string;
}) {
  if (value === null) return <td className="px-3 py-2 text-[hsl(var(--muted-foreground))] text-center font-mono">—</td>;
  const ok = higherIsBetter ? value >= meta : value <= meta;
  return (
    <td className="px-3 py-2 text-center">
      <span className={`font-medium font-mono tabular-nums ${ok ? 'text-[hsl(var(--success))]' : 'text-[hsl(var(--danger))]'}`}>
        {typeof value === 'number' ? value.toLocaleString('pt-BR') : value}{unit}
      </span>
      <span className="ml-0.5 text-[10px]">{ok ? '▲' : '▼'}</span>
    </td>
  );
}

export function IndicadoresMensaisTable() {
  const [ano, setAno] = useState(new Date().getFullYear());
  const { data, isLoading } = useIndicadoresMensais(ano);

  const exportCSV = () => {
    if (!data) return;
    const headers = ['Mes', 'Total', 'Encerrados', 'Taxa Resolucao Prazo (%)', 'TMA (h)', 'TME (min)', 'Reabertos (%)', 'Qtd Reabertos'];
    const rows = data.meses.map((m: any) => [
      m.label, m.total, m.encerrados,
      m.taxa_resolucao_prazo ?? '—',
      m.tma_horas ?? '—',
      m.tme_minutos ?? '—',
      m.percentual_reabertos,
      m.chamados_reabertos,
    ]);
    const tot = data.totalizador;
    rows.push(['TOTAL/MEDIA', tot.total, tot.encerrados, tot.taxa_resolucao_prazo ?? '—', tot.tma_horas_medio ?? '—', '—', '—', '—']);

    const csv = [headers, ...rows].map(r => r.join(';')).join('\n');
    const blob = new Blob(['﻿' + csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = `indicadores_${ano}.csv`; a.click();
  };

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <select
            value={ano}
            onChange={(e) => setAno(parseInt(e.target.value))}
            className="bg-[hsl(var(--secondary))] border border-border text-foreground text-[11px] px-2.5 py-[5px] focus:outline-none focus:border-[hsl(var(--primary))]"
            style={{ borderRadius: '2px' }}
          >
            {[2022, 2023, 2024, 2025, 2026].map(y => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>
          <span className="text-[10px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">Indicadores mensais</span>
        </div>

        <button
          onClick={exportCSV}
          disabled={!data}
          className="flex items-center gap-1.5 px-2.5 py-[5px] text-[11px] border border-border text-[hsl(var(--muted-foreground))] hover:text-foreground hover:bg-[hsl(var(--secondary))] transition-colors disabled:opacity-40"
          style={{ borderRadius: '2px' }}
        >
          ↓ Exportar CSV
        </button>
      </div>

      {/* Table */}
      <div className="overflow-x-auto border border-border" style={{ borderRadius: '2px' }}>
        <table className="w-full text-[12px]">
          <thead>
            <tr className="bg-[hsl(var(--secondary))] border-b border-border">
              <th className="px-3 py-2 text-left text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">Mes</th>
              <th className="px-3 py-2 text-center text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">Total</th>
              <th className="px-3 py-2 text-center text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">Encerrados</th>
              <th className="px-3 py-2 text-center text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">
                <div>Taxa Resolucao</div>
                <div className="text-[8px] text-[hsl(var(--muted2))]">Meta: 95%</div>
              </th>
              <th className="px-3 py-2 text-center text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">
                <div>TMA</div>
                <div className="text-[8px] text-[hsl(var(--muted2))]">Meta: 10h</div>
              </th>
              <th className="px-3 py-2 text-center text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">
                <div>TME</div>
                <div className="text-[8px] text-[hsl(var(--muted2))]">Meta: 60min</div>
              </th>
              <th className="px-3 py-2 text-center text-[9.5px] uppercase tracking-[0.12em] font-medium text-[hsl(var(--muted-foreground))]">
                <div>% Reabertura</div>
                <div className="text-[8px] text-[hsl(var(--muted2))]">Meta: ≤20%</div>
              </th>
            </tr>
          </thead>
          <tbody>
            {isLoading
              ? [...Array(12)].map((_, i) => (
                  <tr key={i} className="border-b border-border/50">
                    {[...Array(7)].map((_, j) => (
                      <td key={j} className="px-3 py-2">
                        <div className="h-3.5 bg-muted/20 animate-pulse" style={{ borderRadius: '1px' }} />
                      </td>
                    ))}
                  </tr>
                ))
              : (data?.meses ?? []).map((m: any) => (
                  <tr key={m.mes} className="border-b border-border/50 hover:bg-[hsl(var(--secondary)/0.4)] transition-colors">
                    <td className="px-3 py-2 font-medium text-foreground">{m.label}</td>
                    <td className="px-3 py-2 text-center font-mono tabular-nums">{m.total}</td>
                    <td className="px-3 py-2 text-center font-mono tabular-nums">{m.encerrados}</td>
                    <MetaCell value={m.taxa_resolucao_prazo} meta={META.taxa_resolucao_prazo} unit="%" />
                    <MetaCell value={m.tma_horas} meta={META.tma_horas} higherIsBetter={false} unit="h" />
                    <MetaCell value={m.tme_minutos} meta={META.tme_minutos} higherIsBetter={false} unit="min" />
                    <MetaCell value={m.percentual_reabertos} meta={META.percentual_reabertos} higherIsBetter={false} unit="%" />
                  </tr>
                ))
            }

            {/* Totalizador */}
            {data?.totalizador && (
              <tr className="bg-[hsl(var(--secondary)/0.3)] border-t border-border font-semibold">
                <td className="px-3 py-2 text-[hsl(var(--primary))]">Total/Media</td>
                <td className="px-3 py-2 text-center font-mono tabular-nums">{data.totalizador.total}</td>
                <td className="px-3 py-2 text-center font-mono tabular-nums">{data.totalizador.encerrados}</td>
                <MetaCell value={data.totalizador.taxa_resolucao_prazo} meta={META.taxa_resolucao_prazo} unit="%" />
                <MetaCell value={data.totalizador.tma_horas_medio} meta={META.tma_horas} higherIsBetter={false} unit="h" />
                <td className="px-3 py-2 text-center text-[hsl(var(--muted-foreground))] font-mono">—</td>
                <td className="px-3 py-2 text-center text-[hsl(var(--muted-foreground))] font-mono">—</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Legend */}
      <div className="flex items-center gap-4 text-[10px] text-[hsl(var(--muted-foreground))]">
        <span className="flex items-center gap-1">
          <span className="text-[hsl(var(--success))]">▲</span> Atingiu a meta
        </span>
        <span className="flex items-center gap-1">
          <span className="text-[hsl(var(--danger))]">▼</span> Abaixo da meta
        </span>
      </div>
    </div>
  );
}
