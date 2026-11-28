# Shatra

Две поставки одной игры «Шатра»:

1. **Веб-версия** — онлайн-мультиплеер, бот, хотсит (Kotlin не касается; FastAPI + React PWA). Запуск и деплой — `README.md`, `docs/DEPLOY_RENDER.md`.
2. **Android-приложение** (в разработке) — нативный Kotlin + Jetpack Compose: оффлайн-бот, хотсит, партия по Wi-Fi. Решения: `docs/adr/0004`, `0005`, `0006`. Код: `mobile/` на ветке `feature/mobile-app` (моно-модули `:core` и `:app`). Тикеты: спека #15.

Общие правила для обеих поставок:
- Правила игры существуют зеркалами (Python/JS/Rust/…); любое новое зеркало обязано проходить **конформанс-тесты** против Python-эталона (`backend/ai.py`, `game_engine/`).
- Термины — только из `GLOSSARY.md`; новые термины заносить туда же.

## Agent skills

### Issue tracker

GitHub Issues репозитория `Arunat-25/Shatra` (через `gh` CLI). See `docs/agents/issue-tracker.md`.

### Triage labels

Стандартная пятёрка меток триажа: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` в корне репозитория + `docs/adr/`. See `docs/agents/domain.md`.

### Decisions & deploy

Решения: `docs/adr/` (веб: 0001–0003; Android: 0004–0006). Бесплатный веб-деплой: `docs/DEPLOY_RENDER.md`. Бэкенд-тесты локально: `./scripts/test-backend.sh`. Сборка Android-приложения: `mobile/` (см. ADR-0004; появятся команды по мере каркаса).

### Browser automation

Работа с дашбордами через браузер: `snapshot`/`find` + клики по ref, `evaluate` только для компактного чтения состояния. See `docs/agents/browser.md`.
