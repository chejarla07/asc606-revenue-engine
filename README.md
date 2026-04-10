# ASC 606 Revenue Recognition Engine

A production-grade Revenue Recognition Engine following ASC 606/IFRS 15 standards. This system achieves feature parity with Zuora Revenue (RevPro) and adds AI capabilities.

## Features

- **Complete ASC 606/IFRS 15 Compliance**: All 5 steps of revenue recognition
- **Multi-tenant Architecture**: Row-Level Security (RLS) for tenant isolation
- **High Performance**: Handles 10M+ contracts, 100M+ schedule rows
- **Multiple Recognition Methods**: Straight-line, Point-in-Time, Milestone, Usage-based, etc.
- **Variable Consideration**: Constraint analysis, estimation, and allocation
- **Contract Modifications**: Prospective, Cumulative Catch-up, Retrospective
- **SSP Analyzer**: Median, Regression, and Optimizer methods
- **60+ Reports**: Revenue, Transaction, Accounting, and Disclosure reports
- **AI-Powered**: POB disaggregation, SSP regression, anomaly detection
- **ERP Integrations**: Oracle, SAP, Workday, Zuora, Salesforce, Stripe, and more

## Tech Stack

### Backend
- Python 3.12 with FastAPI (async)
- Pydantic v2 for validation
- SQLAlchemy 2.0 (async) with PostgreSQL 16
- Apache Kafka for event streaming
- Redis for caching and rate limiting
- Celery for background jobs

### Frontend
- React 18 with TypeScript
- Vite for bundling
- TanStack Query for data fetching
- TanStack Table for data grids
- Tailwind CSS + Radix UI

### Infrastructure
- Docker Compose for local development
- Kubernetes-ready with Helm charts
- PostgreSQL partitioning for scale
- Row-Level Security for multi-tenancy

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.12+ (for local development)
- Node.js 18+ (for frontend development)

### Running with Docker

```bash
# Clone the repository
cd asc606-revenue-engine

# Start all services
docker-compose -f infra/docker-compose.yml up -d

# Run migrations
docker-compose -f infra/docker-compose.yml exec backend alembic upgrade head

# Seed demo data
docker-compose -f infra/docker-compose.yml exec backend python scripts/seed.py
```

### Accessing the Application

- **Frontend**: http://localhost:5173
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs
- **Flower (Celery Monitor)**: http://localhost:5555

### Local Development

```bash
# Backend
cd backend
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows
pip install -e .
uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

## Project Structure

```
asc606-revenue-engine/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI entry point
│   │   ├── config.py               # Configuration settings
│   │   ├── database.py              # Database connection
│   │   ├── models/                  # SQLAlchemy ORM models
│   │   ├── schemas/                 # Pydantic schemas
│   │   ├── services/                # Business logic
│   │   ├── routers/                 # API endpoints
│   │   ├── integrations/            # ERP connectors
│   │   ├── ai/                      # AI/ML services
│   │   └── reports/                 # Report generators
│   ├── alembic/                     # Database migrations
│   ├── tests/                       # Test suite
│   └── scripts/                     # Utility scripts
├── frontend/
│   └── src/
│       ├── pages/                   # Page components
│       ├── components/              # Reusable components
│       ├── services/                # API clients
│       └── stores/                  # Zustand stores
├── infra/
│   ├── docker-compose.yml           # Local development
│   ├── kubernetes/                  # K8s manifests
│   └── terraform/                   # Infrastructure as code
└── docs/                            # Documentation
```

## Database Schema

The system uses 45 tables organized into:

1. **System Configuration** (5 tables): Calendar, currencies, organizations, users, permissions
2. **Policy Configuration** (10 tables): RC grouping, POB templates, SSP, VC rules, holds
3. **Transaction Staging** (2 tables): Raw transactions, normalized lines
4. **Revenue Contracts** (4 tables): Contracts, lines, POBs, schedules
5. **Accounting** (4 tables): Journal entries, lines, segments, billing
6. **Workflow** (3 tables): Holds, approvals, actions
7. **Cost Amortization** (2 tables): Cost templates, schedules
8. **Reporting** (2 tables): Netting status, rollforward details
9. **Audit** (1 table): Immutable audit log

## API Endpoints

### System Configuration
- `GET/POST /api/v1/admin/calendar` - Accounting calendar
- `GET/POST /api/v1/admin/orgs` - Organizations
- `GET/POST /api/v1/admin/currencies` - Currencies and FX rates

### Policy Management
- `GET/POST /api/v1/policy/rc-grouping` - RC grouping templates
- `GET/POST /api/v1/policy/pob-templates` - POB templates
- `GET/POST /api/v1/policy/ssp` - SSP catalog and analyzer
- `GET/POST /api/v1/policy/vc-rules` - Variable consideration rules

### Revenue Contracts
- `GET/POST /api/v1/contracts` - Revenue contracts CRUD
- `GET /api/v1/contracts/{id}` - Contract details
- `GET /api/v1/contracts/{id}/waterfall` - Revenue waterfall
- `GET /api/v1/contracts/{id}/journal` - Journal entries

### Recognition
- `POST /api/v1/recognition/release` - Mass release
- `POST /api/v1/recognition/close` - Period close

### Reports
- `GET /api/v1/reports/{code}` - Generate reports

## ASC 606 Steps Implementation

### Step 1: Identify the Contract
- `RCGroupingEngine` groups transactions into revenue contracts
- SHA256 hashing for grouping keys
- Support for amendments and credit memos

### Step 2: Identify Performance Obligations
- `POBAssignmentEngine` assigns POB templates
- Rule-based assignment with priority
- Support for second-level allocation

### Step 3: Determine Transaction Price
- `SSPCatalog` manages SSP prices
- `SSPAnalyzer` calculates SSP using regression
- `VariableConsiderationEngine` handles VC constraints

### Step 4: Allocate Transaction Price
- `AllocationEngine` performs proportional allocation
- Residual SSP allocation for bundles
- Carve adjustment tracking

### Step 5: Recognize Revenue
- `RecognitionEngine` with 6 methods
- `SchedulingEngine` generates period schedules
- Mass release and period close

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

MIT License - see [LICENSE](LICENSE) for details.

## Support

For questions and support, please open an issue in the repository.