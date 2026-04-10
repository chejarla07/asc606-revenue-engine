# ASC 606 Revenue Recognition Engine - Makefile

.PHONY: help install dev test clean build docker-up docker-down migrate seed

help: ## Show this help message
	@echo "ASC 606 Revenue Recognition Engine"
	@echo ""
	@echo "Usage: make [target]"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ============================================
# Development
# ============================================

install: ## Install Python dependencies
	cd backend && pip install -e ".[dev]"

install-frontend: ## Install frontend dependencies
	cd frontend && npm install

dev: ## Start development servers (backend + frontend)
	docker-compose -f infra/docker-compose.yml up -d
	cd backend && uvicorn app.main:app --reload --port 8000 &
	cd frontend && npm run dev

# ============================================
# Database
# ============================================

migrate: ## Run database migrations
	cd backend && alembic upgrade head

migrate-down: ## Rollback last migration
	cd backend && alembic downgrade -1

migrations: ## Create a new migration
	cd backend && alembic revision --autogenerate -m "$(msg)"

seed: ## Seed demo data
	cd backend && python scripts/seed.py

db-reset: ## Reset database (WARNING: destructive)
	cd backend && alembic downgrade base && alembic upgrade head && python scripts/seed.py

# ============================================
# Docker
# ============================================

docker-up: ## Start all Docker services
	docker-compose -f infra/docker-compose.yml up -d

docker-down: ## Stop all Docker services
	docker-compose -f infra/docker-compose.yml down

docker-logs: ## Show Docker logs
	docker-compose -f infra/docker-compose.yml logs -f

docker-build: ## Build Docker images
	docker-compose -f infra/docker-compose.yml build

# ============================================
# Testing
# ============================================

test: ## Run all tests
	cd backend && pytest -v --cov=app --cov-report=html

test-unit: ## Run unit tests
	cd backend && pytest tests/unit -v

test-integration: ## Run integration tests
	cd backend && pytest tests/integration -v

test-e2e: ## Run end-to-end tests
	cd backend && pytest tests/e2e -v

# ============================================
# Code Quality
# ============================================

lint: ## Run linters
	cd backend && ruff check app tests
	cd backend && black --check app tests
	cd backend && mypy app

format: ## Format code
	cd backend && black app tests
	cd backend && ruff check --fix app tests

type-check: ## Run type checking
	cd backend && mypy app

# ============================================
# Build
# ============================================

build: ## Build production images
	docker-compose -f infra/docker-compose.yml build

build-backend: ## Build backend image
	cd backend && docker build -t asc606-backend:latest .

build-frontend: ## Build frontend
	cd frontend && npm run build

# ============================================
# Clean
# ============================================

clean: ## Clean up generated files
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".ruff_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -type d -name "htmlcov" -exec rm -rf {} +
	find . -type d -name ".coverage" -delete
	rm -rf backend/dist build
	rm -rf frontend/dist frontend/node_modules

# ============================================
# Utilities
# ============================================

shell: ## Open Python shell with app context
	cd backend && python -i -c "from app.main import app; print('App loaded')"

db-shell: ## Open PostgreSQL shell
	docker-compose -f infra/docker-compose.yml exec postgres psql -U postgres -d asc606

redis-shell: ## Open Redis shell
	docker-compose -f infra/docker-compose.yml exec redis redis-cli

logs: ## Show backend logs
	docker-compose -f infra/docker-compose.yml logs -f backend

health: ## Check application health
	curl -s http://localhost:8000/health | python -m json.tool