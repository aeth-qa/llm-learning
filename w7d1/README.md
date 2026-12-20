# AI Notes — «второй мозг» с локальным агент-помощником

Монорепа сервиса заметок с AI-помощником: **веб + мобильное приложение + бэкенд**.
Заметки хранятся в SQLite, ищутся семантически (embeddings), агент умеет
создавать/искать/обновлять/удалять их через tool calling. Есть «Заметка дня»
с саркастичным AI-комментарием, метрики LLM-вызовов, observer-агент и
автодеплой на VPS.

## 🚀 Live

- **Веб:** https://aeth.space
- **API:** https://aeth.space/api/health
- **Мобильное приложение:** APK собирается через EAS Build (`eas build --platform android --profile preview`), скачивается по QR.

## ✨ Что умеет

**Заметки**
- CRUD (создать / список / получить / обновить / удалить)
- Теги, поиск по подстроке (`/notes?q=...`), фильтр по тегу (`/notes?tag=...`)
- Семантический поиск по смыслу (`/notes/semantic_search`) — embeddings `text-embedding-3-small` через OpenRouter
- «Заметка дня» — случайная (одна на дату) заметка + саркастичный AI-комментарий
- «Режим жены» — batch-комментарии ко всем заметкам (тоггл в UI)

**AI-помощник (агент)**
- 7 инструментов: `create_note`, `search_notes`, `semantic_search_notes`, `get_note`, `update_note`, `delete_note`, `count_notes`
- `create`/`update`/`delete` требуют **подтверждения** (двухфазный flow: `needs_confirmation` → `/agent/confirm`)
- Если данных не хватает — агент **уточняет** (не выдумывает id)
- Если инструмент вернул ошибку — честно сообщает пользователю

**Надёжность и стоимость**
- Кэш `/ask` и `/notes/comment` (in-memory, TTL 3600s) — `cache_hit` в метриках
- Rate limit: 30 req/min на IP
- Daily budget guard: $1/день (порог через env)
- Retry (2 попытки, backoff 1s), timeout 30s, `503` с понятным `detail`

**Мониторинг**
- Все вызовы LLM логируются в SQLite (`llm_calls`): стоимость, токены, latency, tool calls, ошибки, cache_hit
- `/metrics/summary` — агрегаты (total / by_endpoint / by_model / slowest / most_expensive / recent_errors)
- `/observer` — агент-наблюдатель: отвечает на вопросы о состоянии сервиса по метрикам
- `/observer/report` — сводка за период
- `/observer/alerts` — алерты (error_rate > `ALERT_ERROR_RATE`, cost > `ALERT_DAILY_BUDGET_USD`)
- Фоновый loop: раз в `REPORT_INTERVAL_MIN` минут печатает отчёт в лог (и в Telegram, если заданы `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`)

## 🏗 Архитектура

```
             ┌──────────────────────────┐
             │  https://aeth.space      │
             └────────────┬─────────────┘
                          │
                  ┌───────▼────────┐
                  │  Caddy (HTTPS) │  reverse proxy + Let's Encrypt
                  │  :80 / :443    │
                  └───────┬────────┘
            ┌─────────────┴─────────────┐
            │                           │
   /api/*   │                 /* (статика React)
            ▼                           ▼
   ┌─────────────────┐          ┌──────────────┐
   │  FastAPI :8000  │          │  /srv (dist) │
   │  backend        │          │  из web      │
   └───────┬─────────┘          └──────────────┘
           │
   ┌───────┴─────────────────────────────┐
   │  SQLite (/data/notes.db)            │
   │    notes, llm_calls                 │
   │  DeepSeek API (chat)                │
   │  OpenRouter API (embeddings)        │
   └─────────────────────────────────────┘

   Mobile (Expo, APK) ─────► https://aeth.space/api/*
```

## 📦 Структура репо

```
w7d1/
├── apps/
│   ├── backend/          FastAPI + агент + RAG + метрики
│   ├── web/              React + Vite + TS
│   └── mobile/           Expo + React Native + TS
├── packages/
│   └── shared/           TS-типы (AskRequest, AskResponse) — используются в web
├── docker-compose.yml    backend + caddy
├── Caddy.dockerfile      multi-stage: node (web build) → caddy
├── Caddyfile             reverse proxy + SPA fallback
├── .env.example          шаблон переменных
└── .gitignore
```

## 🧰 Стек

| Слой | Технологии |
|---|---|
| Backend | Python 3.12, FastAPI, uvicorn, OpenAI SDK (DeepSeek), httpx |
| Хранение | SQLite (одна таблица `notes` + `llm_calls`) |
| AI | DeepSeek `deepseek-chat` (генерация), OpenRouter `text-embedding-3-small` (эмбеддинги) |
| Web | React 19, Vite, TypeScript |
| Mobile | Expo, React Native, TypeScript |
| Инфра | Docker Compose, Caddy 2, GitHub Actions, VPS (Ubuntu 24.04) |

## 🔌 API (кратко)

Все эндпоинты — под `/api`. Полная схема: `GET /api/openapi.json`.

| Метод | Путь | Что делает |
|---|---|---|
| GET | `/health` | `{"status":"ok"}` |
| POST | `/ask` | Прямой запрос к LLM (с кэшем и лимитами) |
| POST | `/agent` | Диалог с агентом (tool calling) |
| POST | `/agent/confirm` | Подтвердить отложенное действие (`create`/`update`/`delete`) |
| GET | `/notes` | Список заметок (`?tag=`, `?q=`) |
| POST | `/notes` | Создать заметку |
| GET | `/notes/count` | Количество заметок |
| GET | `/notes/daily` | Заметка дня + комментарий |
| GET | `/notes/semantic_search?q=` | Семантический поиск |
| POST | `/notes/comments` | Batch-комментарии `{ids: [...]}` |
| GET | `/notes/{id}` | Получить заметку |
| PUT | `/notes/{id}` | Обновить заметку |
| DELETE | `/notes/{id}` | Удалить заметку |
| GET | `/metrics/summary` | Метрики LLM-вызовов |
| GET | `/metrics/cache_stats` | Состояние кэша |
| GET | `/metrics/limits` | Текущие лимиты |
| POST | `/observer` | Вопрос observer-агенту о состоянии сервиса |
| GET | `/observer/report` | Отчёт observer |
| GET | `/observer/alerts` | Активные алерты |

## 🛠 Локальная разработка

### Требования
- Python 3.12
- Node.js 20+
- Docker (опционально — для prod-режима)

### Бэкенд (без Docker)

```bash
cd apps/backend
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# переменные окружения
export DEEPSEEK_API_KEY=sk-...
export OPENROUTER_API_KEY=sk-or-v1-...
export DOMAIN=localhost
export NOTES_DB_PATH=./notes.db

uvicorn main:app --reload --port 8000
```

### Веб (dev-сервер)

```bash
cd apps/web
npm install
npm run dev
# откройте http://localhost:5173 — /api проксируется на localhost:8000? 
# нет — в dev используйте Vite proxy или запускайте всё через docker compose
```

### Всё вместе (Docker Compose)

```bash
cp .env.example .env
# заполните DEEPSEEK_API_KEY, OPENROUTER_API_KEY, DOMAIN
docker compose up -d --build
# https://<DOMAIN> (Caddy получит сертификат Let's Encrypt)
```

### Мобильное приложение (dev)

```bash
cd apps/mobile
npm install
npx expo start
# QR → Expo Go на Android
# API_URL в App.tsx указывает на https://aeth.space/api (prod)
```

### Мобильное приложение (APK)

```bash
cd apps/mobile
eas build --platform android --profile preview
# 10–15 минут → QR-код → скачать APK
```

## 🚢 Деплой

**Автоматический:** `git push origin main` → GitHub Actions → SSH на VPS →
`git reset --hard origin/main` → `docker compose up -d --build` → Caddy
подхватывает новую статику и перезапускает backend.

Workflow: `.github/workflows/deploy.yml` (в корне репо `llm-learning`, а не в `w7d1/` —
GitHub Actions ищет только там). Триггерится на изменения в `w7d1/**` и на
`.github/workflows/deploy.yml`.

**Секреты (Settings → Secrets and variables → Actions):**

| Имя | Что это |
|---|---|
| `VPS_HOST` | IP VPS |
| `VPS_USER` | SSH-пользователь (`deploy`) |
| `VPS_SSH_KEY` | Приватный SSH-ключ (без passphrase) |

**Секреты на сервере** (`/opt/monorepo/w7d1/.env`, права 600, не в репо):

```env
DEEPSEEK_API_KEY=sk-...
OPENROUTER_API_KEY=sk-or-v1-...
DOMAIN=aeth.space
ALERT_ERROR_RATE=0.1
ALERT_DAILY_BUDGET_USD=1.0
REPORT_INTERVAL_MIN=60
```

**One-command restore** (с нуля):

```bash
ssh deploy@<VPS_HOST>
sudo mkdir -p /opt/monorepo && sudo chown deploy:deploy /opt/monorepo
cd /opt/monorepo
git clone https://github.com/aeth-qa/llm-learning.git .
# создать .env с ключами (см. выше)
cd w7d1 && docker compose up -d --build
```

## ⚠️ Известные ограничения

- **SQLite** — один файл, нет репликации. Для 5-дневного проекта ок, для продакшена нужен Postgres (или Litestream).
- **Кэш и rate limit — in-memory** (dict + `defaultdict`). При перезапуске контейнера сбрасываются. Для persistent — Redis.
- **Rate limit по IP** — за Caddy все запросы идут с одного IP (Caddy в той же docker-сети). В проде нужно `X-Forwarded-For` / `trusted_proxies` в Caddy + `forwarded` в FastAPI (`uvicorn --proxy-headers`).
- **`force_fail` в `/ask`** — тестовый параметр (искусственный 503). Не убирается, чтобы можно было проверить обработку ошибок.
- **Метрики — только для LLM-вызовов** (`llm_calls`), не для HTTP-запросов в целом. Для HTTP — Prometheus middleware (не реализовано).
- **Observer-агент использует `call_llm`** — то есть сам ходит в DeepSeek. Поэтому вызовы `/observer` и фоновый report-loop **тоже попадают в `llm_calls`** (что честно — они тоже стоят денег).
- **`response_format` / structured output** для `/ask` не подключён — там свободный текст. Для агента — tool calling (структурированный).
- **`apps/web` использует `@monorepo/shared`** (импорт `import type`), `apps/mobile` — **нет** (свои типы; Expo не любит `file:`-зависимости). Это компромисс.
- **`apps/mobile` требует `eas build`** — локальная сборка требует Android SDK + JDK, не настроена.
- **Баги в `App.tsx` (web)** после рефакторинга: если что-то «прыгает» по ширине — проверьте, что все секции имеют `boxSizing: 'border-box'`.

## 🗓 Что было сделано за 5 дней

| День | Что добавили |
|---|---|
| **D31** | Монорепа (backend / web / mobile / shared), `/ask`, деплой через GitHub Actions + VPS, HTTPS через Caddy, `docker compose` |
| **D32** | SQLite + CRUD заметок, агент с 7 инструментами, RAG (embeddings + semantic_search), **confirmation** для изменений, UI с табами |
| **D33** | Логирование LLM-вызовов в SQLite, `/metrics/summary`, observer-агент (`/observer`, `/observer/report`, `/observer/alerts`), фоновый report-loop + алерты |
| **D34** | Кэш `/ask` и `/notes/comment`, rate limit per IP, daily budget guard, retry + timeout + `503` |
| **D35** | «Заметка дня» (саммари дня с саркастичным AI-комментарием), «Режим жены» (batch-комментарии ко всем заметкам) |

## 📜 Лицензия

Учебный проект (LLM Learning course, финальный проект недели 7). Не для продакшена.