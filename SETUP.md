# Dashboard V2 - Guia de Setup

Dashboard gerencial moderno com Next.js, React e PostgreSQL.

## Pré-requisitos

- Node.js 18+
- Docker (para PostgreSQL)
- npm ou yarn

## Instalação

### 1. Clonar o repositório
```bash
git clone https://github.com/seu-usuario/dashboard-v2.git
cd dashboard-v2
```

### 2. Configurar variáveis de ambiente
```bash
cp .env.example .env.local
```

Edite `.env.local`:
```env
SOFTDESK_URL=https://seu-softdesk-url.com
SOFTDESK_HASH_API=sua-api-key
POSTGRES_DB=dashboard_gerencial
POSTGRES_USER=seu-usuario
POSTGRES_PASSWORD=sua-senha-segura
JWT_SECRET=uma-chave-secreta-forte
FRONTEND_URL=http://localhost:3000
NEXT_PUBLIC_API_URL=http://localhost:4000/api
```

### 3. Iniciar PostgreSQL (Docker)
```bash
docker run --name dashboard-postgres \
  -e POSTGRES_DB=dashboard_gerencial \
  -e POSTGRES_USER=dg_user \
  -e POSTGRES_PASSWORD=sua-senha \
  -p 5432:5432 \
  -d postgres:15
```

### 4. Instalar dependências
```bash
# Frontend
cd frontend
npm install

# Backend
cd ../backend
npm install
```

### 5. Executar
```bash
# Terminal 1 - Frontend
cd frontend
npm run dev

# Terminal 2 - Backend
cd backend
npm start
```

- Frontend: http://localhost:3000
- Backend: http://localhost:4000

## Estrutura

```
dashboard-v2/
├── frontend/        # Next.js + React
│   ├── app/        # Pages e layouts
│   ├── components/ # Componentes React
│   ├── lib/        # Utilidades
│   └── public/     # Assets estáticos
├── backend/        # Node.js + Express
│   ├── routes/     # Rotas da API
│   └── models/     # Modelos do banco
└── docker-compose.yml
```

## Segurança

- Nunca commite `.env` com dados sensíveis
- Use `.env.local` para desenvolvimento
- Configure JWT_SECRET com valor aleatório forte
- Em produção, use variáveis de ambiente do servidor

