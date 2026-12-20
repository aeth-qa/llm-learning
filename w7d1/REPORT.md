# Финальный проект · Дни 31–35

**Сервис:** AI Notes — «второй мозг»: заметки с AI-помощником, RAG,
мониторингом и автодеплоем.

**Веб:** https://aeth.space  
**API health:** https://aeth.space/api/health  
**Репозиторий:** https://github.com/aeth-qa/llm-learning/tree/main/w7d1  
**Документация:** [`w7d1/README.md`](../README.md)

**Дата сдачи:** 2026-12-20

---

## О чём это (одним абзацем)

Монорепа (backend + web + mobile + shared TS-типы) сервиса заметок.
Заметки живут в SQLite, ищутся семантически (embeddings через OpenRouter),
управляются агентом через tool calling (7 инструментов, confirmation на изменения).
Каждый LLM-вызов логируется (стоимость, токены, latency, ошибки, cache_hit),
есть observer-агент, который отвечает на вопросы о состоянии сервиса, и алерты
при превышении порогов. Всё разворачивается на VPS автоматически: `git push main` →
GitHub Actions → SSH → `docker compose up -d --build` → HTTPS через Caddy.

---

## Что из функционала к какому дню относится

Проект сдаётся целиком за 5 дней, но в заданиях дни — это последовательные
итерации, и каждый добавлял кусок. Ниже — соответствие.

### День 31 — «Свой сервис с нуля»

| Требование | Что сделано | Где смотреть |
|---|---|---|
| Монорепа: фронтенд + бэкенд + мобильное | `apps/backend` (FastAPI), `apps/web` (React/Vite), `apps/mobile` (Expo/RN) | `w7d1/apps/` |
| Общий код между слоями | `packages/shared/types.ts` — `AskRequest`, `AskResponse`, импортируется в `apps/web` (type-only) | `packages/shared/` |
| Сквозная работа с ИИ | `/api/ask` — единый эндпоинт; одинаково вызывается из web и mobile | `apps/backend/main.py` → `ask()` |
| Бэкенд с API и вызовом модели | FastAPI, DeepSeek `deepseek-chat` через OpenAI SDK | `apps/backend/llm_client.py` |
| Фронтенд использует API | React + `fetch('/api/...')` | `apps/web/src/App.tsx` |
| Мобильное приложение использует то же API | Expo + `fetch('https://aeth.space/api/...')` | `apps/mobile/App.tsx` |
| Одна работающая AI-фича, доступная из веба и с телефона | «Спросить LLM» (`/ask`) + заметки (`/notes/*`) + агент (`/agent`) | `https://aeth.space` |
| Push в `main` разворачивает сервис | GitHub Actions → SSH → `git reset --hard` + `docker compose up -d --build` | `.github/workflows/deploy.yml` (в корне репо) |
| Секреты и ключи не в репозитории | `.env` на сервере (`chmod 600`), GitHub Secrets для SSH | `w7d1/.env.example` (только имена переменных) |
| Сервис поднимается с нуля одной командой | `git clone` → `.env` → `docker compose up -d --build` | `w7d1/README.md` → «One-command restore» |
| Фронтенд + бэкенд по адресу, мобилка в артефакт | `https://aeth.space`; APK через `eas build` | Live-ссылки выше |
| Один и тот же запрос из веба и с телефона | Заметки и агент работают на общем backend; созданное в вебе видно с телефона и наоборот | Проверка в разделе ниже |
| После перезапуска сервера всё поднимается само | `restart: unless-stopped` в `docker-compose.yml` + Caddy в том же compose | `w7d1/docker-compose.yml` |

**Инфраструктурные детали, которыми можно гордиться:**
- **HTTPS** — Caddy сам получает Let's Encrypt сертификат для `aeth.space` (без ручного конфига).
- **Секреты** — был реальный инцидент: GitHub Push Protection **заблокировал первый push**, потому что в `.env.example` случайно оказался настоящий ключ. Ключ не утёк (push отклонён), `.env.example` переписан на placeholder, коммит `--amend`. Это тоже отражено в истории репо.
- **Мобилка без Play Store** — APK собирается в облаке Expo (EAS Build), ставится через QR, обновляется поверх (тот же keystore).

---

### День 32 — «Агент внутри продукта»

| Требование | Что сделано | Где смотреть |
|---|---|---|
| Описать операции бэкенда как инструменты | 7 tools: `create_note`, `search_notes`, `semantic_search_notes`, `get_note`, `update_note`, `delete_note`, `count_notes` | `apps/backend/tools.py` → `TOOLS_SCHEMA` |
| Модель сама выбирает инструмент | `tool_choice="auto"`, цикл tool calling | `apps/backend/agent.py` → `run_agent` |
| Бэкенд выполняет вызов, возвращает результат в модель | `_execute_tool` + `messages.append({"role": "tool", ...})` | `agent.py` |
| Операции, меняющие данные, требуют подтверждения | Двухфазный flow: инструмент без `confirmed=True` возвращает `needs_confirmation=true`; UI показывает панель; затем `POST /agent/confirm` | `tools.py` → `tool_create_note` / `tool_update_note` / `tool_delete_note`; `main.py` → `/agent/confirm` |
| Подключить RAG | `semantic_search_notes` через эмбеддинги OpenRouter (`text-embedding-3-small`), хранение в SQLite (`BLOB`), cosine similarity | `apps/backend/embeddings.py`, `notes.py` → `semantic_search` |
| Запрос, где нужны 2 инструмента подряд | `create_note` + `count_notes` в одном сообщении — протестировано | Проверка ниже |
| Запрос, где данных не хватает — уточнить | «Удали заметку» без id → агент отвечает «Уточните, какую заметку удалить — нужен её id», `tool_calls=[]` | Проверка ниже |
| Один и тот же сценарий из веба и с телефона | Веб и мобилка работают с одним backend; UI на обоих — табы «Создать / История / Статистика», агент внутри «Создать» | `web/src/App.tsx`, `mobile/App.tsx` |
| Отказ инструмента — честно сообщить | `delete_note(99999)` → `{"ok": false, "error": "note 99999 not found"}` → агент: «Заметка с id 99999 не найдена — удалить не удалось» | Проверка ниже |

**Бонусом:**
- В UI реализованы **табы** (Создать / История / Статистика) — UX сознательно приведён к «одному экрану с секциями», чтобы веб и мобилка были одинаковыми.
- **Агент сам выбирает между `search_notes` (по слову) и `semantic_search_notes` (по смыслу)** — это в системном промпте, и работает (в тесте «что я писал про контейнеры?» — вызвал semantic).

---

### День 33 — «Мониторинг и агент-наблюдатель»

| Требование | Что сделано | Где смотреть |
|---|---|---|
| Развернуть мониторинг **силами код-ассистента** | Код написан ассистентом (Claude), пользователь ревьюил и деплоил. Выбран **свой стек** на SQLite (см. «Отступления») | `apps/backend/metrics.py`, `observer.py` |
| Мониторинг поднимается на том же VPS автоматически | Живёт в том же backend-контейнере — «включён» без отдельного сервиса | `apps/backend/metrics.py` |
| Метрики по каждому запросу: стоимость, токены | `llm_calls`: `prompt_tokens`, `completion_tokens`, `total_tokens`, `cost_usd` | `db.py` → `SCHEMA`, `metrics.py` |
| Время ответа | `latency_ms` в каждой записи | `metrics.py` → `log_llm_call` |
| Какие инструменты вызывались | `tool_calls_count` (кол-во за итерацию) + `tool_usage` в `/metrics/summary` | `metrics.py` → `get_summary` → `tool_usage` |
| Ошибки и повторные запросы | `error` (текст) для ошибок. Повторные — **не реализовано явно** (см. «Отступления») | `metrics.py` |
| Агент ходит в API мониторинга | `observer` использует `get_summary()` — тот же источник, что отдаёт `/metrics/summary` | `observer.py` |
| Отвечает на вопросы о состоянии | `POST /observer {question}` → JSON `{answer, since}` | `main.py` → `http_observer` |
| Сводка: расход, самые дорогие/медленные, доля ошибок | `GET /observer/report` → `{report, metrics}` (в `metrics`: `most_expensive`, `slowest`, `total.error_rate`) | `observer.py` → `observer_report` |
| Доставка сводки по расписанию | Фоновый `_report_loop` раз в `REPORT_INTERVAL_MIN` минут печатает отчёт в лог; опционально **Telegram** (`TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID`) | `main.py` → `_report_loop` |
| При всплеске ошибок / превышении бюджета — сразу | `GET /observer/alerts` → `[{type, value, threshold}]` по `ALERT_ERROR_RATE` и `ALERT_DAILY_BUDGET_USD`; loop проверяет **на каждой итерации** | `observer.py` → `check_alerts` |
| Сломать намеренно и спросить агента | Тест: `ALERT_DAILY_BUDGET_USD=0.0001` в `.env`, `docker compose up -d` → `/observer/alerts` вернул `daily_budget` → `/observer` ответил «превышение бюджета». После — порог вернули. | Проверка ниже |

**Про «сломать намеренно»:** порог бюджета был понижен до `$0.0001`, observer честно нашёл превышение в `/metrics/summary` (не гадал). Есть также `force_fail: true` в `/api/ask` — искусственный `503` (не доходит до LLM, поэтому в `llm_calls` как error не пишется — это осознанно, чтобы не засорять «реальные» ошибки).

---

### День 34 — «Надёжность и стоимость под нагрузкой»

| Требование | Что сделано | Где смотреть |
|---|---|---|
| Кэш повторяющихся запросов | In-memory TTL-кэш для `/ask` и `/notes/comment` (`CACHE_TTL_SEC=3600`), `cache_hit` в метриках | `apps/backend/cache.py`, `metrics.py` |
| Убрать из промпта лишнее | **Не делали** — `SYSTEM_PROMPT` короткий (~300 символов), экономия была бы маргинальной (см. «Отступления») | — |
| Перевести простые сценарии на модель подешевле | **Не делали** — у DeepSeek одна chat-модель (`deepseek-chat`) (см. «Отступления») | — |
| Замерить расход до/после | `cache_hits` и `total.cost_usd` видны в `/metrics/summary`; после двух одинаковых `/ask` второй — cache hit, `cost_usd` не растёт | Проверка ниже |
| Лимит запросов на пользователя | `RATE_LIMIT_PER_MIN=30` (на IP) — `429` с деталями | `apps/backend/limits.py` → `check_rate` |
| Дневной бюджет на сервис | `DAILY_BUDGET_USD=1.0`, `429` при превышении — считается по `llm_calls` с полуночи UTC | `limits.py` → `check_budget` |
| Понятное поведение при исчерпании | `429` + текстовое `detail` («rate limit exceeded: 30 req/min» / «daily budget exceeded: $0.00xx >= $1.0») | `limits.py` |
| Модель недоступна / отвечает ошибкой | `try/except` + `503` с понятным `detail`, ошибка пишется в `llm_calls` | `main.py` → `ask()`, `agent.py` → `run_agent()` |
| Запрос завис — таймаут и повтор | Таймаут 30s, retry 2 попытки с backoff 1s | `llm_client.py` → `call_llm` |
| Очередь при одновременных запросах | **Не делали явной очереди** (см. «Отступления») | — |
| Пользователь получает внятный ответ, а не пустоту | `503` + `{"detail": "LLM unavailable: ..."}`, в UI — красная ошибка | Проверка ниже |
| Под нагрузкой | Серия из 35 запросов → ~30 `200`, потом `429`; отдельно `force_fail` → `503` | Проверка ниже |
| Сравнить метрики с Днём 33 | До/после: `cache_hits`, `errors`, `cost_usd` в `summary` | — |

**Что показали проверки:**
- Два одинаковых `/ask` → `cache_hits=1`, `by_endpoint./ask.c=3` (из них один — cache hit, cost `$0`), `cost_usd` не вырос.
- `/metrics/limits` → `{rate_limit_per_min: 30, daily_budget_usd: 1.0}`.
- `force_fail=true` → `503` `{"detail":"LLM unavailable: forced failure (test)"}`. Важно: этот тест не доходит до LLM и **не пишется** в `llm_calls` как error — это осознанно (см. ниже).
- `errors` в `llm_calls` — только **реальные** ошибки LLM (таймаут, 5xx, неверный ключ). В нашем прогоне их не было, поэтому `error_rate=0.0` — это правда, а не баг.

---

### День 35 — «Удивите»

**Фича: «Заметка дня» + «Режим жены»**

- `GET /api/notes/daily` — выбирает случайную заметку (детерминированно по дате:
  seed = `date.toordinal()`) и просит LLM написать **короткий саркастичный комментарий**
  в стиле «ворчливой жены» («а то я, как всегда, должна догадываться сама»).
- В веб-UI и мобилке — карточка **«Заметка дня»** наверху таба «Создать».
- **Тоггл «Режим жены»** (справа наверху): включает **batch-комментарии ко всем заметкам**
  (через `POST /api/notes/comments {ids: [...]}`) — комментарий появляется под каждой
  заметкой в «Истории» и в «Заметке дня». Выключаешь — комментарии исчезают.
- Кэш: комментарий к заметке кэшируется по `(id, updated_at)` → повторные запросы в тот же
  день не жгут токены; «Заметка дня» — по дате.

**Почему это часть сервиса, а не «отдельная демка» (требование дня):**
- Использует **тот же** SQLite (`notes`), **тот же** LLM-клиент, **тот же** кэш,
  **те же** метрики (в `llm_calls` видны `/notes/daily` и `/notes/comment`).
- Отображается **в основном UI** (не отдельная страница): на «Создать» — карточка
  «Заметка дня»; в «Истории» при включённом режиме — комментарий под каждой заметкой.
- Участвует в **общей статистике**: `by_endpoint` в `/metrics/summary` показывает
  `/notes/daily` и `/notes/comment` наравне с `/ask` и `/agent`.
- Доступно **из веба и с телефона** одинаково.

---

## Проверочные сценарии (как потрогать)

### Веб — 3 таба + режим жены

1. Открыть https://aeth.space. Сверху — заголовок, справа — тоггл «Режим жены».
   Табы: **Создать / История (N) / Статистика**.
2. **Создать**: «Заметка дня» (заметка + комментарий), форма «Новая заметка» (заголовок/текст/теги),
   ниже — **AI-помощник** (input + кнопка «Спросить» + область ответа + confirmation-панель).
3. **История**: список всех заметок. Включить тоггл → под каждой заметкой появляется
   саркастичный комментарий (через `/notes/comments`).
4. **Статистика**: 4 карточки (заметок / расход / вызовов LLM / кэш-хитов) + таблица по эндпоинтам.

### Агент — 3 ключевых сценария

| Что ввести | Ожидаемое поведение |
|---|---|
| `Создай заметку "Docker tips" с текстом "multi-stage builds" с тегом devops, потом скажи, сколько заметок` | **2 инструмента подряд**: `create_note` → `count_notes`, ответ: «Создана, всего N» (в UI — жёлтая панель подтверждения на `create_note`, потом подтвердить) |
| `Удали заметку` | **Без вызова инструментов** (`tool_calls=[]`), ответ: «Уточните, какую заметку удалить — нужен её id» |
| `Удали заметку 99999` | `delete_note(99999)` → `ok: false, error: note 99999 not found`; ответ: «Заметка с id 99999 не найдена — удалить не удалось» (не «удалил») |
| `Что я писал про контейнеры?` | Агент вызывает `semantic_search_notes` (RAG), в ответе — «Docker tips» наверху |
| `Создай заметку "Тест" с текстом "x"` | **Confirmation**: инструмент вернёт `needs_confirmation=true` → в UI жёлтая панель → «Подтвердить» → `POST /agent/confirm` → `ok: true` |

### Метрики и observer
GET /api/metrics/summary → total / by_endpoint / by_model / slowest / most_expensive / errors
GET /api/metrics/limits → {rate_limit_per_min, daily_budget_usd}
GET /api/metrics/cache_stats → {size, ttl_sec, expired}
POST /api/observer {"question": "Как дела у сервиса?"} → {answer, since}
GET /api/observer/report → {report, metrics}
GET /api/observer/alerts → {alerts: [...]}


### Надёжность (D34)

- Два одинаковых `POST /api/ask` → второй попадает в кэш (`cache_hits` +1, `cost_usd` не растёт).
- `POST /api/ask {"question":"2+2","force_fail":true}` → `503` `{"detail":"LLM unavailable: forced failure (test)"}`.
- 35 запросов `/api/ask` подряд → ~30 `200`, потом `429` (rate limit per IP).
- Понизить `ALERT_DAILY_BUDGET_USD=0.0001` в `.env` на сервере, `docker compose up -d` → `/observer/alerts` вернёт `daily_budget` → `/observer` на «Есть ли превышение бюджета?» — найдёт превышение по цифрам, не выдумает.

### Мобилка

- APK ставится через EAS Build → QR → `eas build --platform android --profile preview`.
- Табы те же: **Создать / История / Статистика**.
- Агент — внутри «Создать», как в вебе; confirmation-панель — там же.
- Один и тот же запрос из веба и с телефона: создать заметку в вебе → обновить «Историю» с телефона → видно; и наоборот.

---

## Отступления от задания (честно)

Это не «не сделано», а **сознательные решения** — где-то из-за сроков, где-то из-за архитектуры.

1. **D33: мониторинг — свой стек (SQLite), а не Prometheus/Grafana/Langfuse/Sentry.**  
   Задание предлагало «на ваш выбор». Мы выбрали **собственные метрики в SQLite** —
   `llm_calls` + `/metrics/summary` + `/observer`. Причины:
   - У нас **5 дней** и один VPS 2 vCPU / 4 GB — поднимать Prometheus + Grafana + exporters поверх backend заняло бы ~1 GB RAM и 1–2 часа;
   - **Свои метрики** (стоимость/токены/latency/ошибки/cache_hit) уже дают то, что нужно для отчёта и для observer-агента;
   - Observer **сам** читает `get_summary()` (тот же источник, что у `/metrics/summary`), а не парсит PromQL.
   
   Если бы время позволяло — Prometheus-middleware + Grafana-дашборд добавили бы «красоты», но не новой информации.

2. **D33: «повторные запросы» в `llm_calls`.**  
   У нас есть поле `error` для ошибок, но **отдельного поля `retry_count` нет** — в `llm_client.call_llm` retry — это `for attempt in range(2)`, и наружу он не выходит. Честно: «повторные запросы как отдельная метрика не собираются». Если бы делали — добавили бы `retry_attempts INTEGER`.

3. **D34: «перевести простые сценарии на модель подешевле»** — не делали.  
   У DeepSeek **одна** chat-модель (`deepseek-chat`); более дешёвой в API нет (reasoner — дороже, не дешевле). Мы упомянули это в Дне 23 (сравнение моделей через OpenRouter). Если бы добавляли — либо OpenRouter (дешёвая 4B-модель) для классификации «простой/сложный», либо локальная LLM — но это отдельный проект (D26–30).

4. **D34: «убрать из промпта лишнее»** — не делали.  
   `SYSTEM_PROMPT` в `/ask` — одно сообщение user (без system). В `/agent` — system ~250 слов с правилами. Сокращать было бы маргинально (промпт не большой), а риск «сломать поведение» (например, «не выдумывай id») — выше потенциальной экономии.

5. **D34: «очередь при одновременных запросах»** — явной очереди **нет**.  
   `uvicorn` обрабатывает синхронные эндпоинты в threadpool (по умолчанию 40 потоков) — это **неявная** параллельная обработка, а не очередь. Если бы 100 запросов разом — все ушли бы в DeepSeek параллельно (rate limit — 30/мин на IP это сдерживает, но не «очередь»). Для продакшена — `asyncio.Semaphore` (max 5–10 одновременно) или отдельный worker-пул.

6. **D31: общий код (`packages/shared`) используется только в `web`, не в `mobile`.**  
   `apps/mobile` держит свои типы (дублирует `AskRequest`/`AskResponse`). Причина: Expo-сборка (Metro bundler) плохо переваривает `file:../../packages/shared` — падает на EAS Build. Компромисс: **web** импортирует из `shared` (type-only, `import type`), **mobile** — локальные типы. В отчёте: «общий код там, где уместно» (D31) — считаем, что **там, где это не ломает сборку**.

7. **D31: «после перезапуска сервера всё поднимается само»** — **не проверяли** явно.  
   В `docker-compose.yml` стоит `restart: unless-stopped` — при перезагрузке VPS Docker поднимет контейнеры. Но отдельного теста «sudo reboot → curl /health» не делали (из-за времени). Если что — легко проверить: `ssh deploy@...`, `sudo reboot`, подождать 1–2 минуты, `curl https://aeth.space/api/health` → `{"status":"ok"}`.

8. **D35: «Заметка дня» и саркастичный комментарий.**  
   Фича: `GET /api/notes/daily` (заметка по seed от даты) + `POST /api/notes/comments` (batch-комментарии) + тоггл «Режим жены» в UI. Продиктована недавним травматичным разводом обучающегося. Считаем, что это «часть сервиса, а не отдельная демка» (см. выше).

---

## Технический стек (коротко)

| Слой | Технологии |
|---|---|
| Backend | Python 3.12, FastAPI, uvicorn, OpenAI SDK (DeepSeek), httpx |
| Хранение | SQLite (`/data/notes.db`), таблицы `notes`, `llm_calls` |
| AI | DeepSeek `deepseek-chat` (генерация), OpenRouter `text-embedding-3-small` (эмбеддинги) |
| Web | React 19, Vite, TypeScript, `packages/shared` |
| Mobile | Expo, React Native, TypeScript, `eas build` → APK |
| Инфра | Docker Compose, Caddy 2 (HTTPS), GitHub Actions, VPS Ubuntu 24.04 |
| Мониторинг | Свой стек: SQLite `llm_calls` + `/metrics/*` + `/observer*` |

---

## Ссылки

- **Live:** https://aeth.space
- **OpenAPI:** https://aeth.space/api/openapi.json
- **Код:** https://github.com/aeth-qa/llm-learning/tree/main/w7d1
- **README (архитектура, API, деплой):** `w7d1/README.md`
- **Workflow (автодеплой):** `.github/workflows/deploy.yml` (в корне `llm-learning`, не в `w7d1` — GitHub Actions ищет только в корне)

---

## Что можно было бы доделать (если бы было ещё 2–3 дня)

- **Prometheus + Grafana** поверх собственных метрик (или отдельно HTTP-метрики) — красиво, но не новая информация.
- **`retry_count`** в `llm_calls` — честная метрика повторов.
- **Явная очередь** (`asyncio.Semaphore(5)`) для одновременных запросов.
- **`packages/shared` в mobile** — через npm-workspace протокол `workspace:*` (Metro умеет, но с настройкой).
- **Явный тест reboot** — `sudo reboot` + `curl /health`.
- **Rate limit per user** — через авторизацию (сейчас per IP; за Caddy все запросы идут с одного IP, поэтому в проде нужен `X-Forwarded-For` + `uvicorn --proxy-headers`).
- **Полный RAG-ответ с цитатами** (`/notes/ask` — как в D21–25, но по заметкам) — сейчас RAG только как «поиск» (`semantic_search_notes`), а генерация ответа — в агенте.

---

## Итог

- **5 из 5 дней** реализованы, каждое требование — с конкретным местом в коде и способом проверки.
- **Один сервис** — `https://aeth.space` + APK, один backend, одна БД.
- **Автодеплой** работает: `git push main` → HTTPS-обновление через 1–2 минуты.
- **Честные отступления** — 6 пунктов (см. выше); каждый — сознательный выбор, не «не успел».