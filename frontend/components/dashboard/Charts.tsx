'use client';
import {
  LineChart, Line, BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
  Area, AreaChart, RadialBarChart, RadialBar
} from 'recharts';
import { useSerieDiaria, useSerieMensal, useStatusDistribuicao, usePrioridadeDistribuicao } from '../../hooks/useDashboard';

const CHART_COLORS = {
  primary: 'hsl(177, 77%, 37%)',   /* teal */
  slate:   'hsl(240, 4%, 56%)',    /* muted */
  emerald: 'hsl(160, 84%, 39%)',   /* --up */
  amber:   'hsl(39, 100%, 48%)',   /* orange */
  rose:    'hsl(0, 84%, 60%)',     /* --down */
  violet:  'hsl(175, 72%, 45%)',   /* teal lighter */
};

const PIE_COLORS = [
  CHART_COLORS.primary, CHART_COLORS.emerald, CHART_COLORS.amber,
  CHART_COLORS.rose, CHART_COLORS.violet, CHART_COLORS.slate,
];

const CustomTooltip = ({ active, payload, label }: any) => {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-card border border-border p-2.5 text-[11px]" style={{ borderRadius: '2px', boxShadow: '0 4px 16px rgba(0,0,0,.3)' }}>
      {label && <p className="text-muted-foreground mb-1.5 font-medium">{label}</p>}
      {payload.map((entry: any, i: number) => (
        <p key={i} style={{ color: entry.color }} className="flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full" style={{ backgroundColor: entry.color }} />
          {entry.name}: <strong>{typeof entry.value === 'number' ? entry.value.toLocaleString('pt-BR') : entry.value}</strong>
        </p>
      ))}
    </div>
  );
};

function ChartSkeleton({ height = 300 }: { height?: number }) {
  return <div className="w-full bg-muted/20 animate-pulse rounded" style={{ height }} />;
}

export function SerieDiariaChart() {
  const { data, isLoading } = useSerieDiaria();
  if (isLoading) return <ChartSkeleton />;

  const formatted = (data ?? []).map((d: any) => ({
    ...d,
    data: new Date(d.data).toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' }),
  }));

  return (
    <ResponsiveContainer width="100%" height={300}>
      <AreaChart data={formatted} margin={{ top: 5, right: 5, bottom: 5, left: -20 }}>
        <defs>
          <linearGradient id="gradAbertos" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor={CHART_COLORS.emerald} stopOpacity={0.2} />
            <stop offset="95%" stopColor={CHART_COLORS.emerald} stopOpacity={0} />
          </linearGradient>
          <linearGradient id="gradEncerrados" x1="0" y1="0" x2="0" y2="1">
            <stop offset="5%" stopColor={CHART_COLORS.amber} stopOpacity={0.2} />
            <stop offset="95%" stopColor={CHART_COLORS.amber} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.1} />
        <XAxis dataKey="data" tick={{ fill: 'hsl(215, 14%, 52%)', fontSize: 11 }} />
        <YAxis tick={{ fill: 'hsl(215, 14%, 52%)', fontSize: 11 }} />
        <Tooltip content={<CustomTooltip />} />
        <Legend wrapperStyle={{ fontSize: 11 }} formatter={(v: string) => v === 'abertos' ? 'Abertos' : v === 'encerrados' ? 'Encerrados' : 'Violados'} />
        <Area type="monotone" dataKey="abertos" stroke={CHART_COLORS.emerald} fill="url(#gradAbertos)" strokeWidth={1.5} name="abertos" animationDuration={400} />
        <Area type="monotone" dataKey="encerrados" stroke={CHART_COLORS.amber} fill="url(#gradEncerrados)" strokeWidth={1.5} name="encerrados" animationDuration={400} />
        <Line type="monotone" dataKey="violados" stroke={CHART_COLORS.rose} strokeWidth={1.5} dot={false} name="violados" animationDuration={400} />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function SerieMensalChart() {
  const { data, isLoading } = useSerieMensal();
  if (isLoading) return <ChartSkeleton />;

  return (
    <ResponsiveContainer width="100%" height={300}>
      <BarChart data={data ?? []} margin={{ top: 5, right: 5, bottom: 5, left: -20 }}>
        <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.1} />
        <XAxis dataKey="label" tick={{ fill: 'hsl(215, 14%, 52%)', fontSize: 11 }} />
        <YAxis tick={{ fill: 'hsl(215, 14%, 52%)', fontSize: 11 }} />
        <Tooltip content={<CustomTooltip />} />
        <Legend wrapperStyle={{ fontSize: 11 }} />
        <Bar dataKey="abertos" fill={CHART_COLORS.emerald} name="Abertos" radius={[2, 2, 0, 0]} animationDuration={400} />
        <Bar dataKey="encerrados" fill={CHART_COLORS.amber} name="Encerrados" radius={[2, 2, 0, 0]} animationDuration={400} />
        <Bar dataKey="violados" fill={CHART_COLORS.rose} name="Violados" radius={[2, 2, 0, 0]} animationDuration={400} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function StatusDonutChart() {
  const { data, isLoading } = useStatusDistribuicao();
  if (isLoading) return <ChartSkeleton height={280} />;

  const top = (data ?? []).slice(0, 6);

  return (
    <div className="flex flex-col lg:flex-row items-center gap-4">
      <ResponsiveContainer width={200} height={200}>
        <PieChart>
          <Pie
            data={top}
            cx="50%" cy="50%"
            innerRadius={55} outerRadius={85}
            paddingAngle={2}
            dataKey="total" nameKey="status"
          >
            {top.map((_: any, i: number) => (
              <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} stroke="transparent" />
            ))}
          </Pie>
          <Tooltip content={<CustomTooltip />} />
        </PieChart>
      </ResponsiveContainer>

      <div className="flex-1 space-y-2 w-full">
        {top.map((item: any, i: number) => (
          <div key={item.status} className="flex items-center justify-between text-sm">
            <div className="flex items-center gap-2 min-w-0">
              <span className="w-2 h-2 rounded-full flex-shrink-0" style={{ backgroundColor: PIE_COLORS[i % PIE_COLORS.length] }} />
              <span className="text-muted-foreground truncate">{item.status}</span>
            </div>
            <span className="font-semibold tabular-nums ml-2 flex-shrink-0">{item.total}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export function PrioridadeChart() {
  const { data, isLoading } = usePrioridadeDistribuicao();
  if (isLoading) return <ChartSkeleton height={200} />;

  const prioridadeCores: Record<string, string> = {
    'Critica': CHART_COLORS.rose,
    'Alta':    CHART_COLORS.amber,
    'Media':   CHART_COLORS.slate,
    'Baixa':   CHART_COLORS.emerald,
  };

  const dataWithColors = (data ?? []).map((d: any) => ({
    ...d,
    fill: prioridadeCores[d.prioridade] ?? CHART_COLORS.primary,
  }));

  return (
    <ResponsiveContainer width="100%" height={200}>
      <BarChart data={dataWithColors} layout="vertical" margin={{ top: 0, right: 10, bottom: 0, left: 20 }}>
        <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.1} horizontal={false} />
        <XAxis type="number" tick={{ fill: 'hsl(215, 14%, 52%)', fontSize: 11 }} />
        <YAxis type="category" dataKey="prioridade" tick={{ fill: 'hsl(215, 14%, 52%)', fontSize: 12 }} width={60} />
        <Tooltip content={<CustomTooltip />} />
        <Bar dataKey="total" name="Chamados" radius={[0, 3, 3, 0]} animationDuration={400}>
          {dataWithColors.map((entry: any, i: number) => (
            <Cell key={i} fill={entry.fill} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

interface SLAGaugeProps {
  taxa: number | null;
  meta?: number;
  label?: string;
}

export function SLAGauge({ taxa, meta = 95, label = 'SLA Dentro do Prazo' }: SLAGaugeProps) {
  if (taxa === null) return (
    <div className="flex items-center justify-center h-48 text-muted-foreground text-sm">
      Sem dados de SLA
    </div>
  );

  const color = taxa >= 95 ? CHART_COLORS.emerald : taxa >= 80 ? CHART_COLORS.amber : CHART_COLORS.rose;

  // SVG arc gauge
  const radius = 70;
  const cx = 90;
  const cy = 90;
  const startAngle = -225;
  const endAngle = 45;
  const totalAngle = endAngle - startAngle;
  const valueAngle = startAngle + (totalAngle * Math.min(taxa, 100)) / 100;

  const polarToCartesian = (angle: number) => {
    const rad = (angle * Math.PI) / 180;
    return { x: cx + radius * Math.cos(rad), y: cy + radius * Math.sin(rad) };
  };

  const describeArc = (start: number, end: number) => {
    const s = polarToCartesian(start);
    const e = polarToCartesian(end);
    const largeArc = Math.abs(end - start) > 180 ? 1 : 0;
    return `M ${s.x} ${s.y} A ${radius} ${radius} 0 ${largeArc} 1 ${e.x} ${e.y}`;
  };

  return (
    <div className="flex flex-col items-center">
      <svg width="180" height="140" viewBox="0 0 180 140">
        {/* Background arc */}
        <path d={describeArc(startAngle, endAngle)} fill="none" stroke="hsl(220, 13%, 18%)" strokeWidth="10" strokeLinecap="round" />
        {/* Value arc */}
        <path d={describeArc(startAngle, valueAngle)} fill="none" stroke={color} strokeWidth="10" strokeLinecap="round" />
        {/* Center text */}
        <text x={cx} y={cy - 5} textAnchor="middle" className="text-3xl font-semibold" fill={color} style={{ fontSize: 28, fontVariantNumeric: 'tabular-nums' }}>
          {taxa.toFixed(1)}%
        </text>
        <text x={cx} y={cy + 15} textAnchor="middle" fill="hsl(215, 14%, 52%)" style={{ fontSize: 11 }}>
          Meta: {meta}%
        </text>
      </svg>
      <p className="text-xs text-muted-foreground text-center">{label}</p>
    </div>
  );
}

export function TMAChart({ data }: { data: any[] }) {
  if (!data?.length) return <ChartSkeleton height={200} />;

  const prioridadeCores: Record<string, string> = {
    'Critica': CHART_COLORS.rose, 'Alta': CHART_COLORS.amber,
    'Media': CHART_COLORS.slate, 'Baixa': CHART_COLORS.emerald,
  };

  return (
    <ResponsiveContainer width="100%" height={220}>
      <BarChart data={data} margin={{ top: 5, right: 5, bottom: 5, left: -10 }}>
        <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.1} />
        <XAxis dataKey="prioridade" tick={{ fill: 'hsl(215, 14%, 52%)', fontSize: 11 }} />
        <YAxis unit="h" tick={{ fill: 'hsl(215, 14%, 52%)', fontSize: 11 }} />
        <Tooltip content={<CustomTooltip />} />
        <Bar dataKey="tma_horas" name="TMA" radius={[3, 3, 0, 0]} animationDuration={400}>
          {data.map((entry: any, i: number) => (
            <Cell key={i} fill={prioridadeCores[entry.prioridade] ?? CHART_COLORS.primary} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
