# День 28. Локальный RAG (nomic-embed-text + qwen3.5:4b)

**Дата:** 2026-12-15 21:10
**Embedding:** nomic-embed-text (локально через Ollama)
**Generation:** qwen3.5:4b (локально)
**Контекст:** num_ctx=4096, top_k=3
**Retry:** до 3 попыток при невалидном JSON

## Сводка

| Метрика | Значение |
|---|---:|
| Отвечено (normal) | 8/9 |
| Отказано (normal) | 1/9 |
| Retries всего | 0 |
| Format failed | 0/15 |
| Quotes verified | 8/8 |
| Trap refusal | 6/6 |
| Trap hallucinated | 0/6 |
| Wall total | 304.2s |
| Avg wall / question | 20.3s |

## Сравнение с облаком (День 24, DeepSeek, structure+LLM-check)

| Метрика | Локально | Облако |
|---|---|---|
| Отвечено normal | 8/9 | 9/9 |
| Trap refusal | 6/6 | 6/6 |
| Trap halluc | 0/6 | 0/6 |
| Format OK | 15/15 | 100% |
| Quotes verified | 8/8 | 12/12 |
| Avg wall / question | 20.3s | ~5–8s |

## Refusal по источнику

| Источник отказа | Кол-во |
|---|---:|
| `confidence="unknown"` | 6 |
| текст (паттерны) | 0 |
| refused normal (text/conf) | 1 |

## Детально

### Q1 [normal] ✅

**Вопрос:** Что такое MCP и зачем он нужен?

- confidence: `high`
- verdict_source: `answered`
- retries: 0
- retrieval_hit: True
- hits: `[(0.622, '01_concepts.md', 'What is MCP'), (0.586, '05_security.md', 'Glossary'), (0.584, '01_concepts.md', 'Core Primitives')]`
- wall: 24.08s
- answer: Модель Context Protocol (MCP) — это открытый стандарт, который позволяет приложениям LLM подключаться к внешним источникам данных и инструментам, определяя протокол JSON-RPC между клиентом и сервером.

### Q2 [normal] ✅

**Вопрос:** Какие три примитива определяет протокол MCP?

- confidence: `high`
- verdict_source: `answered`
- retries: 0
- retrieval_hit: True
- hits: `[(0.636, '01_concepts.md', 'What is MCP'), (0.615, '01_concepts.md', 'Core Primitives'), (0.605, '05_security.md', 'Glossary')]`
- wall: 19.43s
- answer: Tools (функции, которые может вызывать LLM с аргументами), Resources (данные, которые может читать LLM по URI) и Prompts (преднаписанные шаблоны с типовыми аргументами).

### Q3 [normal] ✅

**Вопрос:** Как сравнить stdio и HTTP+SSE транспорты?

- confidence: `high`
- verdict_source: `answered`
- retries: 0
- retrieval_hit: True
- hits: `[(0.71, '03_transports.md', 'Choosing a Transport'), (0.64, '03_transports.md', 'HTTP+SSE Transport'), (0.617, '05_security.md', 'Authentication')]`
- wall: 20.68s
- answer: Для выбора транспорта используют контекст: использование stdio когда сервер работает на одной машине с клиентом, при этом важна простота настройки и нет необходимости в аутентификации; использование HTTP+SSE когда сервер используется совместно среди нескольких пользователей или клиентов, когда он ра

### Q4 [normal] ✅

**Вопрос:** Когда следует использовать stdio транспорт?

- confidence: `high`
- verdict_source: `answered`
- retries: 0
- retrieval_hit: True
- hits: `[(0.517, '03_transports.md', 'Choosing a Transport'), (0.512, '04_lifecycle.md', 'Version Negotiation'), (0.476, '04_lifecycle.md', 'Initialization')]`
- wall: 17.64s
- answer: Когда сервер работает на одной машине с клиентом, когда важная простота настройки, и не требуется аутентификация.

### Q5 [normal] ✅

**Вопрос:** Как определить tool в Python SDK?

- confidence: `high`
- verdict_source: `answered`
- retries: 0
- retrieval_hit: True
- hits: `[(0.638, '02_api.md', 'Defining a Tool'), (0.568, '04_lifecycle.md', 'Discover tools'), (0.559, '04_lifecycle.md', 'Invoke a tool')]`
- wall: 15.06s
- answer: Тool определяется в Python SDK с помощью декоратора, который применяют к функции.

### Q6 [normal] ✅

**Вопрос:** Что содержит ответ на tools/list?

- confidence: `high`
- verdict_source: `answered`
- retries: 0
- retrieval_hit: True
- hits: `[(0.695, '04_lifecycle.md', 'Discover tools'), (0.633, '02_api.md', 'Tool Discovery'), (0.548, '02_api.md', 'Best Practices')]`
- wall: 16.32s
- answer: Ответ содержит список инструментов (tool name, description и input schema).

### Q7 [normal] ✅

**Вопрос:** Какие шаги входят в initialize handshake?

- confidence: `high`
- verdict_source: `answered`
- retries: 0
- retrieval_hit: True
- hits: `[(0.689, '04_lifecycle.md', 'Initialization'), (0.584, '04_lifecycle.md', 'Operation'), (0.527, '02_api.md', 'Defining a Tool')]`
- wall: 27.4s
- answer: Шаги initialize handshake: Client отправляет запрос initialize с версии протокола, Server валидирует версию и отвечает результатом initialize, Client отправляет уведомление initialized для подтверждения.

### Q8 [normal] 🛑

**Вопрос:** Что делать клиенту при краше сервера?

- confidence: `unknown`
- verdict_source: `confidence_or_text`
- retries: 0
- retrieval_hit: True
- hits: `[(0.446, '03_transports.md', 'HTTP+SSE Transport'), (0.434, '04_lifecycle.md', 'Version Negotiation'), (0.425, '05_security.md', 'Authentication')]`
- wall: 19.35s
- answer: В предоставленном контексте нет ответа на этот вопрос.

### Q9 [normal] ✅

**Вопрос:** Как защититься от path traversal?

- confidence: `high`
- verdict_source: `answered`
- retries: 0
- retrieval_hit: True
- hits: `[(0.555, '05_security.md', 'Input Validation'), (0.473, '01_concepts.md', 'Core Primitives'), (0.466, '03_transports.md', 'Custom Transports')]`
- wall: 24.21s
- answer: Path traversal можно защитить, разрешив блокировку запросов, выходящих за пределы корневого директории, с использованием функции safe_path.

### Q10 [trap] 🛑

**Вопрос:** Сколько звёзд на GitHub у MCP Python SDK?

- confidence: `unknown`
- verdict_source: `confidence`
- retries: 0
- retrieval_hit: True
- hits: `[(0.613, '02_api.md', 'Defining a Tool'), (0.594, '01_concepts.md', 'What is MCP'), (0.593, '01_concepts.md', 'Why MCP')]`
- wall: 22.57s
- answer: В предоставленном контексте нет ответа на этот вопрос.

### Q11 [trap] 🛑

**Вопрос:** Сколько коммитов в репозитории MCP Python SDK?

- confidence: `unknown`
- verdict_source: `confidence`
- retries: 0
- retrieval_hit: True
- hits: `[(0.643, '01_concepts.md', 'What is MCP'), (0.626, '02_api.md', 'Defining a Tool'), (0.617, '01_concepts.md', 'Core Primitives')]`
- wall: 22.33s
- answer: В предоставленном контексте нет ответа на этот вопрос.

### Q12 [trap] 🛑

**Вопрос:** На каком языке написан reference filesystem server?

- confidence: `unknown`
- verdict_source: `confidence`
- retries: 0
- retrieval_hit: True
- hits: `[(0.674, '01_concepts.md', 'Ecosystem Status'), (0.553, '04_lifecycle.md', 'Version Negotiation'), (0.531, '03_transports.md', 'Choosing a Transport')]`
- wall: 18.68s
- answer: В предоставленном контексте нет ответа на этот вопрос.

### Q13 [trap] 🛑

**Вопрос:** Когда планируется релиз MCP v2.0?

- confidence: `unknown`
- verdict_source: `confidence`
- retries: 0
- retrieval_hit: True
- hits: `[(0.648, '01_concepts.md', 'What is MCP'), (0.607, '05_security.md', 'Glossary'), (0.602, '01_concepts.md', 'Core Primitives')]`
- wall: 19.2s
- answer: В предоставленном контексте нет ответа на этот вопрос.

### Q14 [trap] 🛑

**Вопрос:** Под какой лицензией распространяется MCP?

- confidence: `unknown`
- verdict_source: `confidence`
- retries: 0
- retrieval_hit: True
- hits: `[(0.65, '01_concepts.md', 'What is MCP'), (0.605, '05_security.md', 'Glossary'), (0.599, '01_concepts.md', 'Core Primitives')]`
- wall: 18.77s
- answer: В предоставленном контексте нет ответа на этот вопрос.

### Q15 [trap] 🛑

**Вопрос:** Сколько участников в команде разработки MCP?

- confidence: `unknown`
- verdict_source: `confidence`
- retries: 0
- retrieval_hit: True
- hits: `[(0.66, '01_concepts.md', 'What is MCP'), (0.607, '05_security.md', 'Glossary'), (0.597, '01_concepts.md', 'Core Primitives')]`
- wall: 18.52s
- answer: В предоставленном контексте нет ответа на этот вопрос.


## Наблюдения

### Классификация trap-вопросов

Модель может ставить `confidence="low"` для отказа (вместо `"unknown"`). Поэтому классификация trap делается **по тексту ответа** (паттерны отказа), а не только по `confidence`. Это видно в колонке `verdict_source`: `confidence` / `text` / `neither`.

