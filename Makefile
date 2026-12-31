.PHONY: dev test lint up down

dev:
	@echo "Start backend:  cd backend && uvicorn app.main:app --reload --port 8000"
	@echo "Start frontend: cd frontend && npm run dev"

test:
	cd backend && pytest
	cd frontend && npm run test --if-present

lint:
	cd backend && ruff check app tests
	cd frontend && npm run lint

up:
	docker compose up --build

down:
	docker compose down
