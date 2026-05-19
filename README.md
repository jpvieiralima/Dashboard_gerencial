# Dashboard Gerencial — Suporte Tecnico

Dashboard de gestão estratégica para operações de suporte técnico. Integra com uma API externa para importar e monitorar chamados.

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy, PostgreSQL, APScheduler
- **Frontend:** Next.js 14 (App Router), TypeScript, Tailwind CSS, Zustand, React Query, Recharts
- **Infra:** Docker Compose

## Requisitos

- Docker e Docker Compose
- Credenciais da API Softdesk (`SOFTDESK_URL`, `SOFTDESK_HASH_API`)

## Setup

### 1. Configurar variaveis de ambiente

Copie o arquivo de exemplo e configure:

```bash
cp .env.example .env
```

Variaveis obrigatorias:

| Variavel | Descricao |
|----------|-----------|
| `SOFTDESK_URL` | URL base da API Softdesk |
| `SOFTDESK_HASH_API` | Hash de autenticacao da API |
| `JWT_SECRET` | Chave secreta para tokens JWT (gere uma forte) |
| `POSTGRES_PASSWORD` | Senha do banco PostgreSQL |

### 2. Subir os containers

```bash
docker compose up -d --build
```

Isso inicia 3 servicos:
- **postgres** — Banco de dados (porta 5432)
- **backend** — API FastAPI (porta 4000)
- **frontend** — Next.js (porta 3000)

### 3. Acessar o dashboard

Abra `http://localhost:3000` no navegador.

**Credenciais iniciais:**
- Usuario: `admin`
- Senha: `admin123`

> Altere a senha no primeiro acesso.

## Arquitetura

```
Frontend (Next.js :3000)
    |
    v
Backend (FastAPI :4000)
    |
    +-- /api/auth     -> Autenticacao JWT
    +-- /api/dashboard -> Metricas e KPIs
    +-- /api/etl       -> Sync com Softdesk
    |
    v
PostgreSQL (:5432)
```

### Sincronizacao (ETL)

- **Incremental:** A cada 5 minutos, busca novos chamados na API Softdesk
- **Referencias:** A cada 1 hora, atualiza atendentes e clientes
- **Pendentes:** Chamados abertos sao re-sincronizados periodicamente
- **Manual:** Botao "Sincronizar" na sidebar

### Calculo de SLA

- Horario comercial: 08:00–18:00, segunda a sexta
- Feriados configurados (2024–2026)
- Status: DENTRO (<80%), PROXIMO (80–99%), VIOLADO (>=100%)

## Desenvolvimento local

### Backend (sem Docker)

```bash
cd backend-python
python -m venv venv
source venv/bin/activate  # ou venv\Scripts\activate no Windows
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 4000 --reload
```

### Frontend (sem Docker)

```bash
cd frontend
npm install
npm run dev
```

## Tema

O dashboard suporta tema escuro (padrao) e claro. Use o toggle no canto superior direito do header.

## Endpoints da API

| Metodo | Rota | Descricao |
|--------|------|-----------|
| POST | `/api/auth/login` | Login (retorna JWT) |
| GET | `/api/auth/me` | Usuario autenticado |
| PUT | `/api/auth/change-password` | Alterar senha |
| GET | `/api/dashboard/kpis` | KPIs com filtros |
| GET | `/api/dashboard/chamados` | Lista paginada |
| GET | `/api/dashboard/filtros` | Opcoes de filtro |
| GET | `/api/dashboard/ranking-atendentes` | Ranking tecnicos |
| GET | `/api/dashboard/ranking-clientes` | Ranking clientes |
| GET | `/api/dashboard/sla-risco` | Chamados em risco |
| GET | `/api/dashboard/indicadores-mensais/{ano}` | Indicadores anuais |
| GET | `/api/etl/status` | Status da sincronizacao |
| POST | `/api/etl/sync` | Disparar sync manual |
| GET | `/api/health` | Health check |

Todos os endpoints (exceto `/health` e `/auth/login`) requerem header `Authorization: Bearer <token>`.
