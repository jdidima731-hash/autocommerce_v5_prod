.PHONY: help up down build logs migrate shell fernet worker lint test test-unit test-integration coverage monitor rollback rotate

help:
	@echo "AutoCommerce V5 P2 — Commands"
	@echo ""
	@echo "  make up              Start all services"
	@echo "  make down            Stop all services"
	@echo "  make build           Rebuild images"
	@echo "  make logs            Follow logs (api + workers)"
	@echo "  make migrate         Run Alembic migrations"
	@echo "  make shell           Open API shell"
	@echo "  make fernet          Generate Fernet key"
	@echo "  make worker          Start Celery worker locally"
	@echo ""
	@echo "  make lint            Run ruff linter"
	@echo "  make test            Run all tests"
	@echo "  make test-unit       Run unit tests only"
	@echo "  make test-integration Run integration tests only"
	@echo "  make coverage        Generate HTML coverage report"
	@echo ""
	@echo "  make monitor         Start Prometheus + Grafana monitoring"
	@echo "  make rollback        Roll back last DB migration"
	@echo "  make rotate          Rotate JWT + Fernet secrets"

up:
	docker compose -f docker-compose.yml up -d

down:
	docker compose -f docker-compose.yml down

build:
	docker compose -f docker-compose.yml build --no-cache

logs:
	docker compose -f docker-compose.yml logs -f api worker_whatsapp worker_payments

migrate:
	docker compose -f docker-compose.yml exec api alembic upgrade head

shell:
	docker compose -f docker-compose.yml exec api bash

fernet:
	@python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

worker:
	cd backend && celery -A services.celery_app.celery_app worker \
		--queues=whatsapp,payments,embeddings --loglevel=info

lint:
	cd backend && ruff check . --exclude alembic/versions --select E,W,F --ignore E501 && echo "✅ Lint OK"

test:
	cd backend && pytest tests/ -v --tb=short

test-unit:
	cd backend && pytest tests/unit/ -v --tb=short

test-integration:
	cd backend && pytest tests/integration/ -v --tb=short

coverage:
	cd backend && pytest tests/ --cov=. --cov-report=html:htmlcov --cov-report=term
	@echo "Coverage report: backend/htmlcov/index.html"

monitor:
	docker compose -f docker-compose.yml -f deploy/docker-compose.monitoring.yml up -d prometheus grafana redis_exporter postgres_exporter
	@echo "Prometheus: http://localhost:9090"
	@echo "Grafana:    http://localhost:3001 (admin / changeme)"

rollback:
	./deploy/scripts/rollback.sh

rotate:
	./deploy/scripts/rotate_secrets.sh
