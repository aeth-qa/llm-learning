# День 30. Гибрид: локально + облако

**Дата:** 2026-12-16 10:33
**Local:** 20 requests → 15 local, 5 cloud

## Правило routing (в коде, `router.py`)

```
local_only  — private keywords → never leaves device
cloud_only  — complex keywords OR >50 words → cloud directly
try_local   — simple → local first, escalate if validation fails
```

## Сводка

| Метрика | Значение |
|---|---:|
| Всего запросов | 20 |
| Локально | 15 (75%) |
| Облако | 5 (25%) |
| Cost actual | $0.004732 |
| Cost if all cloud | $0.018928 |
| **Savings** | **$0.014196 (75.0%)** |
| Data stayed local | 15/20 (75.0%) |
| ~chars stayed local | 445 (~111 tokens) |

## Детально: 20 запросов (online)

| # | Group | Route | Model | Wall | Cost | Reason |
|---:|---|---|---|---:|---:|---|
| 1 | private | local | qwen3.5:4b | 34.32s | $0.0 | private_data: парол, почт |
| 2 | private | local | qwen3.5:4b | 55.39s | $0.0 | private_data: паспорт |
| 3 | private | local | qwen3.5:4b | 112.53s | $0.0 | private_data: зарабат |
| 4 | private | local | qwen3.5:4b | 81.12s | $0.0 | private_data: карт |
| 5 | private | local | qwen3.5:4b | 127.61s | $0.0 | private_data: лечить, мигрен |
| 6 | complex | cloud | deepseek-chat | 6.0s | $0.001073 | complex: напиши код |
| 7 | complex | cloud | deepseek-chat | 7.93s | $0.001105 | complex: объясни подробно |
| 8 | complex | cloud | deepseek-chat | 8.53s | $0.001105 | complex: сравни |
| 9 | complex | cloud | deepseek-chat | 2.3s | $0.000472 | complex: проанализируй |
| 10 | complex | cloud | deepseek-chat | 5.42s | $0.000977 | complex: рассказ |
| 11 | simple | local | qwen3.5:4b | 7.65s | $0.0 | simple_question (validation ok) |
| 12 | simple | local | qwen3.5:4b | 4.14s | $0.0 | simple_question (validation ok) |
| 13 | simple | local | qwen3.5:4b | 66.97s | $0.0 | simple_question (validation ok) |
| 14 | simple | local | qwen3.5:4b | 18.34s | $0.0 | simple_question (validation ok) |
| 15 | simple | local | qwen3.5:4b | 80.13s | $0.0 | simple_question (validation ok) |
| 16 | borderline | local | qwen3.5:4b | 112.88s | $0.0 | simple_question (validation ok) |
| 17 | borderline | local | qwen3.5:4b | 81.09s | $0.0 | simple_question (validation ok) |
| 18 | borderline | local | qwen3.5:4b | 96.35s | $0.0 | simple_question (validation ok) |
| 19 | borderline | local | qwen3.5:4b | 29.02s | $0.0 | simple_question (validation ok) |
| 20 | borderline | local | qwen3.5:4b | 95.92s | $0.0 | simple_question (validation ok) |

## Offline test

| # | Question | Route | Offline at start |
|---:|---|---|---|
| 1 | Какой у меня пароль от почты? Подскажи. | local | True |
| 2 | У меня номер паспорта 1234 567890. Что это за реги | local | True |
| 11 | Столица Франции? | local | True |
| 12 | Сколько будет 2 плюс 2? | local | True |
| 6 | Напиши код на Python для парсинга CSV файла. | local (offline fallback) | True |

## Key protection

- Cloud key (DeepSeek) **only in server** (`config.py`), not in HTML/JS.
- Client (browser) only sends `POST /ask {q}` to server; server decides route.
- Even in DevTools → Network, client sees only server response (no API key, no direct cloud call).
