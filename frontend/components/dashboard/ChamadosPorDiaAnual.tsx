'use client';
import { useState, useMemo } from 'react';
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts';
import { useChamadosPorDiaAnual } from '../../hooks/useDashboard';

const CHART_COLORS = {
  abertos: 'hsl(160, 84%, 39%)',    /* emerald / verde */
  encerrados: 'hsl(39, 100%, 48%)', /* amber */
};

const MESES = [
  { num: 1, nome: 'Jan' }, { num: 2, nome: 'Fev' }, { num: 3, nome: 'Mar' },
  { num: 4, nome: 'Abr' }, { num: 5, nome: 'Mai' }, { num: 6, nome: 'Jun' },
  { num: 7, nome: 'Jul' }, { num: 8, nome: 'Ago' }, { num: 9, nome: 'Set' },
  { num: 10, nome: 'Out' }, { num: 11, nome: 'Nov' }, { num: 12, nome: 'Dez' },
];

const CustomTooltip = ({ active, payload, label }: any) => {
  if (!active || !payload?.length) return null;
  let displayLabel = label;
  if (label && label.includes('-')) {
    const parts = label.split('-');
    if (parts.length === 3) displayLabel = `${parts[2]}/${parts[1]}`;
  }
  return (
    <div className="bg-card border border-border p-2.5 text-[11px]" style={{ borderRadius: '2px', boxShadow: '0 4px 16px rgba(0,0,0,.3)' }}>
      <p className="text-muted-foreground mb-1.5 font-medium">{displayLabel}</p>
      {payload.map((entry: any, i: number) => (
        <p key={i} style={{ color: entry.color }} className="flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: entry.color }} />
          {entry.name}: <strong>{typeof entry.value === 'number' ? entry.value.toLocaleString('pt-BR') : entry.value}</strong>
        </p>
      ))}
    </div>
  );
};

const selectClass = "bg-[hsl(var(--input))] border border-border px-2 py-1 text-[11px] text-foreground font-mono focus:outline-none focus:border-[hsl(var(--primary))] transition-colors cursor-pointer";

export function ChamadosPorDiaAnual() {
  const anoCorrente = new Date().getFullYear();
  const mesCorrente = new Date().getMonth() + 1;

  const [anoSelecionado, setAnoSelecionado] = useState(anoCorrente);
  const [mesSelecionado, setMesSelecionado] = useState<number | undefined>(undefined);

  const { data, isLoading } = useChamadosPorDiaAnual(anoSelecionado, mesSelecionado);

  const anosDisponiveis = useMemo(() => {
    const anos = [];
    for (let y = 2024; y <= anoCorrente; y++) anos.push(y);
    return anos.reverse();
  }, [anoCorrente]);

  const chartData = useMemo(() => {
    if (!data?.dias) return [];
    return data.dias.map((d: any) => {
      const parts = d.data.split('-');
      return {
        ...d,
        label: parts.length === 3 ? `${parts[2]}/${parts[1]}` : d.data,
      };
    });
  }, [data]);

  const stats = useMemo(() => {
    if (!data?.dias) return { abertos: 0, encerrados: 0, media: '0' };
    const abertos = data.dias.reduce((a: number, d: any) => a + (d.abertos || 0), 0);
    const encerrados = data.dias.reduce((a: number, d: any) => a + (d.encerrados || 0), 0);
    const diasComDados = data.dias.filter((d: any) => d.abertos > 0 || d.encerrados > 0).length || 1;
    return { abertos, encerrados, media: (abertos / diasComDados).toFixed(1) };
  }, [data]);

  // Subtitle label
  const subtitulo = mesSelecionado
    ? `${MESES[mesSelecionado - 1].nome}/${anoSelecionado}`
    : `${anoSelecionado}`;

  if (isLoading) {
    return <div className="w-full h-[300px] bg-muted/20 animate-pulse" style={{ borderRadius: '2px' }} />;
  }

  return (
    <div>
      {/* Header com seletores */}
      <div className="flex items-center justify-between mb-4 flex-wrap gap-2">
        <div className="text-[11px] text-[hsl(var(--muted-foreground))]">
          Abertos vs Encerrados — {subtitulo}
        </div>
        <div className="flex items-center gap-2">
          {/* Seletor de mês */}
          <select
            value={mesSelecionado ?? ''}
            onChange={(e) => {
              const val = e.target.value;
              setMesSelecionado(val ? parseInt(val) : undefined);
            }}
            className={selectClass}
            style={{ borderRadius: '2px' }}
          >
            <option value="">Ano todo</option>
            {MESES.map((m) => (
              <option key={m.num} value={m.num}>{m.nome}</option>
            ))}
          </select>

          {/* Seletor de ano */}
          <select
            value={anoSelecionado}
            onChange={(e) => setAnoSelecionado(parseInt(e.target.value))}
            className={selectClass}
            style={{ borderRadius: '2px' }}
          >
            {anosDisponiveis.map((ano) => (
              <option key={ano} value={ano}>{ano}</option>
            ))}
          </select>
        </div>
      </div>

      {/* Gráfico */}
      <ResponsiveContainer width="100%" height={300}>
        <AreaChart data={chartData} margin={{ top: 5, right: 5, bottom: 5, left: -20 }}>
          <defs>
            <linearGradient id="gradAbertosAnual" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={CHART_COLORS.abertos} stopOpacity={0.2} />
              <stop offset="95%" stopColor={CHART_COLORS.abertos} stopOpacity={0} />
            </linearGradient>
            <linearGradient id="gradEncerradosAnual" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor={CHART_COLORS.encerrados} stopOpacity={0.2} />
              <stop offset="95%" stopColor={CHART_COLORS.encerrados} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.1} />
          <XAxis
            dataKey="label"
            tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 10 }}
            interval={mesSelecionado
              ? Math.max(Math.floor(chartData.length / 10) - 1, 0)
              : Math.max(Math.floor(chartData.length / 12) - 1, 0)
            }
          />
          <YAxis tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 10 }} />
          <Tooltip content={<CustomTooltip />} />
          <Legend wrapperStyle={{ fontSize: 11 }} />
          <Area
            type="monotone"
            dataKey="abertos"
            stroke={CHART_COLORS.abertos}
            fill="url(#gradAbertosAnual)"
            strokeWidth={1.5}
            name="Abertos"
            dot={!!mesSelecionado}
            animationDuration={400}
          />
          <Area
            type="monotone"
            dataKey="encerrados"
            stroke={CHART_COLORS.encerrados}
            fill="url(#gradEncerradosAnual)"
            strokeWidth={1.5}
            name="Encerrados"
            dot={!!mesSelecionado}
            animationDuration={400}
          />
        </AreaChart>
      </ResponsiveContainer>

      {/* Resumo */}
      <div className="grid grid-cols-3 gap-3 mt-3 pt-3 border-t border-border">
        <div>
          <div className="label-xs">Total abertos</div>
          <div className="text-[16px] font-semibold font-mono tabular-nums mt-1" style={{ color: CHART_COLORS.abertos }}>
            {stats.abertos.toLocaleString('pt-BR')}
          </div>
        </div>
        <div>
          <div className="label-xs">Total encerrados</div>
          <div className="text-[16px] font-semibold font-mono tabular-nums mt-1" style={{ color: CHART_COLORS.encerrados }}>
            {stats.encerrados.toLocaleString('pt-BR')}
          </div>
        </div>
        <div>
          <div className="label-xs">Media/dia</div>
          <div className="text-[16px] font-semibold font-mono tabular-nums text-foreground mt-1">
            {stats.media}
          </div>
        </div>
      </div>
    </div>
  );
}
