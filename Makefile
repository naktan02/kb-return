# 로컬 개발자가 같은 검증 명령을 사용하도록 자주 쓰는 작업만 얇게 묶는다.
.PHONY: install dev test lint build up down smoke

install:
	cd backend && python -m pip install -r requirements.txt -r requirements-dev.txt
	cd frontend && npm ci

dev:
	docker compose up --build

# 정책·API 테스트와 UI 단위 테스트를 모두 통과해야 한다.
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

# 컨테이너 실행 여부와 실제 요청 처리 준비 여부를 분리해 확인한다.
smoke:
	curl -fsS http://localhost:18080/health/live
	curl -fsS http://localhost:18080/health/ready
