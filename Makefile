.PHONY: install dev test lint build up down smoke

install:
	cd backend && python -m pip install -r requirements.txt -r requirements-dev.txt
	cd frontend && npm ci

dev:
	docker compose up --build

test:
	cd backend && pytest -q
	cd frontend && npm test -- --run

lint:
	cd backend && ruff check app tests
	cd frontend && npm run lint

build:
	docker compose build

up:
	docker compose up -d --build

down:
	docker compose down

smoke:
	curl -fsS http://localhost:18080/health/live
	curl -fsS http://localhost:18080/health/ready

