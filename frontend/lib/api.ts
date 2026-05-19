// lib/api.ts — Cliente HTTP para o backend
const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:4000/api';

class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  token?: string,
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  } else if (typeof window !== 'undefined') {
    const stored = localStorage.getItem('token');
    if (stored) headers['Authorization'] = `Bearer ${stored}`;
  }

  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers,
    cache: 'no-store',
  });

  if (res.status === 401) {
    if (typeof window !== 'undefined') {
      localStorage.removeItem('token');
      window.location.href = '/login';
    }
    throw new ApiError(401, 'Não autorizado');
  }

  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new ApiError(res.status, body?.message || `HTTP ${res.status}`);
  }

  return res.json();
}

// Serializa query params, removendo undefined/null
function buildQuery(params: Record<string, any> = {}): string {
  const keyMap: Record<string, string> = {
    dataInicio: 'data_inicio',
    dataFim: 'data_fim',
    clienteId: 'cliente_id',
    atendenteId: 'atendente_id',
    filialId: 'filial_id',
    categoriaId: 'categoria_id',
    prioridadeId: 'prioridade_id',
    tipoChamadoId: 'tipo_chamado_id',
    slaStatus: 'sla_status',
    pageSize: 'page_size',
  };
  const qs = new URLSearchParams();
  for (const [key, val] of Object.entries(params)) {
    if (val !== undefined && val !== null && val !== '') {
      qs.append(keyMap[key] ?? key, String(val));
    }
  }
  const str = qs.toString();
  return str ? `?${str}` : '';
}

// ─── Auth ──────────────────────────────────────────────────────────────────

export const auth = {
  login: (username: string, password: string) =>
    request<{ access_token: string; user: any }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    }),

  me: () => request<any>('/auth/me'),

  changePassword: (novaSenha: string) =>
    request<any>('/auth/change-password', {
      method: 'PUT',
      body: JSON.stringify({ novaSenha }),
    }),
};

// ─── Dashboard ─────────────────────────────────────────────────────────────

export interface DashboardFilters {
  dataInicio?: string;
  dataFim?: string;
  clienteId?: string;
  atendenteId?: string;
  filialId?: string;
  categoriaId?: string;
  prioridadeId?: string;
  tipoChamadoId?: string;
  status?: string;
  slaStatus?: string;
  encerrado?: string;
}

export const dashboard = {
  kpis: (filters: DashboardFilters = {}) =>
    request<any>(`/dashboard/kpis${buildQuery(filters)}`),

  status: (filters: DashboardFilters = {}) =>
    request<any[]>(`/dashboard/status${buildQuery(filters)}`),

  prioridade: (filters: DashboardFilters = {}) =>
    request<any[]>(`/dashboard/prioridade${buildQuery(filters)}`),

  serieDiaria: (filters: DashboardFilters = {}) =>
    request<any[]>(`/dashboard/serie-diaria${buildQuery(filters)}`),

  serieMensal: (filters: DashboardFilters = {}) =>
    request<any[]>(`/dashboard/serie-mensal${buildQuery(filters)}`),

  rankingAtendentes: (filters: DashboardFilters = {}, limit = 10) =>
    request<any[]>(`/dashboard/ranking-atendentes${buildQuery({ ...filters, limit })}`),

  rankingClientes: (filters: DashboardFilters = {}, limit = 10) =>
    request<any[]>(`/dashboard/ranking-clientes${buildQuery({ ...filters, limit })}`),

  heatmap: (filters: DashboardFilters = {}) =>
    request<any[]>(`/dashboard/heatmap${buildQuery(filters)}`),

  metricasPrioridade: (filters: DashboardFilters = {}) =>
    request<any[]>(`/dashboard/metricas-prioridade${buildQuery(filters)}`),

  chamados: (filters: DashboardFilters = {}, page = 1, pageSize = 50, busca?: string) =>
    request<any>(`/dashboard/chamados${buildQuery({ ...filters, page, pageSize, busca })}`),

  filtros: () => request<any>('/dashboard/filtros'),

  slaRisco: (filters: DashboardFilters = {}) =>
    request<any[]>(`/dashboard/sla-risco${buildQuery(filters)}`),

  indicadoresMensais: (ano: number) =>
    request<any>(`/dashboard/indicadores-mensais/${ano}`),

  comparativoAnual: (anoAtual: number, anoAnterior: number) =>
    request<any>(`/dashboard/comparativo-anual?ano_atual=${anoAtual}&ano_anterior=${anoAnterior}`),

  chamadosPorDiaAnual: (ano: number, mes?: number) =>
    request<any>(`/dashboard/chamados-por-dia-anual?ano=${ano}${mes ? `&mes=${mes}` : ''}`),

  fcr: (filters: DashboardFilters = {}) =>
    request<any>(`/dashboard/fcr${buildQuery(filters)}`),
};

// ─── Usuarios ─────────────────────────────────────────────────────────────

export const usuarios = {
  listar: () => request<any[]>('/usuarios/'),

  criar: (body: { username: string; nome: string; password: string; role?: string; must_change_pw?: boolean }) =>
    request<any>('/usuarios/', { method: 'POST', body: JSON.stringify(body) }),

  atualizar: (id: number, body: { nome?: string; role?: string; ativo?: boolean; must_change_pw?: boolean; password?: string }) =>
    request<any>(`/usuarios/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),

  excluir: (id: number) =>
    request<void>(`/usuarios/${id}`, { method: 'DELETE' }),
};

// ─── ETL ───────────────────────────────────────────────────────────────────

export const etl = {
  status: () => request<any>('/etl/status'),
  sync: () => request<any>('/etl/sync', { method: 'POST' }),
};
