# День 25. Мини-чат с RAG + памятью

**Индекс:** structure
**Порог:** 0.15, LLM-check: включён
**Сценариев:** 2

## Сводка по сценариям

| Сценарий | Всего | Неполных | Raw hit@3 | Recon hit@3 | Win (raw ✗ → recon ✓) | Sources | Refused |
|---|---:|---:|---:|---:|---:|---:|---:|
| transports | 10 | 8 | 7/10 | 8/10 | 1/2 | 7/10 | 3 |
| tools_api | 10 | 8 | 8/10 | 8/10 | 0/1 | 8/10 | 2 |

## Детально по вопросам

### Сценарий: transports

**   Q1.** Что такое MCP транспорты?

- Raw retrieval: ✗ `['01_concepts.md', '05_security.md', '01_concepts.md']` (sim=0.565)
- Recon retrieval: ✗ `['01_concepts.md', '05_security.md', '01_concepts.md']` (sim=0.565)
- Ответ: MCP транспорты — это слой фрейминга (framing layer) протокола. Сам протокол MCP спроектирован как transport-agnostic: один и тот же сервер может быть доступен через stdio для локальных инструментов, через HTTP+SSE для удалённых инструментов или через любой пользовательский транспорт, реализующий JSO
- Sources: [('01_concepts.md', 'What is MCP'), ('05_security.md', 'Glossary')]
- Confidence: high

**   Q2.** Какие есть варианты транспортов?

- 🔄 Восстановлено: *Какие варианты транспортов существуют в протоколе MCP?*
- Raw retrieval: ✓ `['03_transports.md', '03_transports.md', '05_security.md']` (sim=0.33)
- Recon retrieval: ✗ `['01_concepts.md', '05_security.md', '01_concepts.md']` (sim=0.471)
- Ответ: В MCP существует два стандартных транспорта: stdio (для локальных инструментов) и HTTP+SSE (для удалённых инструментов). Протокол также является transport-agnostic, поэтому возможен любой кастомный транспорт, реализующий JSON-RPC framing. Кастомный транспорт должен обрамлять сообщения JSON-RPC явным
- Sources: [('03_transports.md', 'Comparison'), ('01_concepts.md', 'What is MCP'), ('03_transports.md', 'Custom Transports')]
- Confidence: high

**🔗 Q3.** А какой из них выбрать для локальной разработки?

- 🔄 Восстановлено: *Какой транспорт MCP — stdio или HTTP+SSE — выбрать для локальной разработки?*
- Raw retrieval: ✓ `['01_concepts.md', '03_transports.md', '03_transports.md']` (sim=0.358)
- Recon retrieval: ✓ `['03_transports.md', '03_transports.md', '03_transports.md']` (sim=0.634)
- Ответ: Для локальной разработки рекомендуется stdio: его следует использовать, когда сервер запускается на той же машине, что и клиент, когда важна простота настройки и не требуется аутентификация. По таблице сравнения stdio имеет низкую сложность настройки, минимальную задержку и развёртывание как локальн
- Sources: [('03_transports.md', 'Comparison'), ('03_transports.md', 'Comparison'), ('03_transports.md', 'Choosing a Transport')]
- Confidence: high

**🔗 Q4.** А чем он отличается от удалённого варианта?

- 🔄 Восстановлено: *Чем stdio-транспорт для локальной разработки отличается от удалённого варианта HTTP+SSE?*
- Raw retrieval: ✓ `['03_transports.md', '03_transports.md', '01_concepts.md']` (sim=0.211)
- Recon retrieval: ✓ `['03_transports.md', '03_transports.md', '03_transports.md']` (sim=0.632)
- Ответ: Согласно таблице сравнения, stdio и HTTP+SSE различаются по ряду параметров. stdio: низкая сложность настройки (Low), минимальная задержка (Minimal), нет удалённого доступа (Remote access: No), один клиент (Multiplexing: Single client), сложная отладка (Debugging: Hard (stdio)), нативный стриминг (S
- Sources: [('03_transports.md', 'Comparison'), ('03_transports.md', 'Comparison'), ('03_transports.md', 'Comparison'), ('03_transports.md', 'Comparison'), ('03_transports.md', 'Comparison'), ('03_transports.md', 'HTTP+SSE Transport')]
- Confidence: high

**🔗 Q5.** А как это настроить?

- Raw retrieval: ✓ `['03_transports.md', '04_lifecycle.md', '02_api.md']` (sim=0.125)
- Recon retrieval: ✓ `['03_transports.md', '04_lifecycle.md', '02_api.md']` (sim=0.125)
- Ответ: В документации нет ответа. Уточните вопрос.
- Sources: []
- Confidence: unknown

**🔗 Q6.** А в проде так же?

- Raw retrieval: ✗ `['01_concepts.md', '04_lifecycle.md', '02_api.md']` (sim=0.148)
- Recon retrieval: ✗ `['01_concepts.md', '04_lifecycle.md', '02_api.md']` (sim=0.148)
- Ответ: В документации нет ответа. Уточните вопрос.
- Sources: []
- Confidence: unknown

**🔗 Q7.** А что с аутентификацией там?

- Raw retrieval: ✓ `['05_security.md', '03_transports.md', '05_security.md']` (sim=0.311)
- Recon retrieval: ✓ `['05_security.md', '03_transports.md', '05_security.md']` (sim=0.311)
- Ответ: Для HTTP+SSE транспортов сервер должен аутентифицировать клиентов. Поддерживаемые механизмы: bearer-токены (простой общий секрет, подходит для доверенных сетей), OAuth 2.0 (для мультитенантных сред) и mTLS (для взаимодействия между сервисами). Секреты никогда не должны встраиваться в клиент — клиент
- Sources: [('05_security.md', 'Authentication'), ('03_transports.md', 'Choosing a Transport')]
- Confidence: high

**🔗 Q8.** В каком случае лучше выбрать первый вариант?

- 🔄 Восстановлено: *Какой транспорт лучше выбрать — stdio или HTTP+SSE — и в каком случае предпочтителен первый вариант?*
- Raw retrieval: ✓ `['03_transports.md', '03_transports.md', '02_api.md']` (sim=0.232)
- Recon retrieval: ✓ `['03_transports.md', '03_transports.md', '03_transports.md']` (sim=0.672)
- Ответ: Выбор зависит от топологии развёртывания, требований к аутентификации и процесса отладки. stdio предпочтителен, когда сервер запускается на той же машине, что и клиент, когда важна простота настройки и когда аутентификация не требуется. HTTP+SSE используется, когда сервер разделяется между пользоват
- Sources: [('03_transports.md', 'Comparison'), ('03_transports.md', 'Choosing a Transport')]
- Confidence: high

**🔗 Q9.** А если клиентов несколько?

- 🔄 Восстановлено: *Какой транспорт выбрать, если клиентов несколько?*
- Raw retrieval: ✗ `['05_security.md', '04_lifecycle.md', '01_concepts.md']` (sim=0.314)
- Recon retrieval: ✓ `['03_transports.md', '03_transports.md', '05_security.md']` (sim=0.349)
- Ответ: При наличии нескольких клиентов следует выбирать HTTP+SSE: в таблице сравнения транспортов stdio указан как «Single client» по мультиплексированию, а HTTP+SSE — как «Multiple clients». При этом выбор зависит от топологии развёртывания, требований к аутентификации и процесса отладки. Для локальной ра
- Sources: [('03_transports.md', 'Comparison'), ('03_transports.md', 'Comparison'), ('03_transports.md', 'Comparison')]
- Confidence: high

**🔗 Q10.** А как отлаживать это?

- Raw retrieval: ✓ `['04_lifecycle.md', '02_api.md', '03_transports.md']` (sim=0.171)
- Recon retrieval: ✓ `['04_lifecycle.md', '02_api.md', '03_transports.md']` (sim=0.171)
- Ответ: В документации нет ответа. Уточните вопрос.
- Sources: []
- Confidence: unknown

### Сценарий: tools_api

**   Q1.** Что такое tools в MCP?

- Raw retrieval: ✗ `['01_concepts.md', '01_concepts.md', '01_concepts.md']` (sim=0.586)
- Recon retrieval: ✗ `['01_concepts.md', '01_concepts.md', '01_concepts.md']` (sim=0.586)
- Ответ: Tools в MCP — это функции, которые LLM может вызывать с аргументами, получая результаты. Они являются одной из трёх примитивов протокола наряду с resources (данные, читаемые LLM по URI) и prompts (предварительно написанные шаблоны с типизированными аргументами). Один MCP-сервер может предоставлять л
- Sources: [('01_concepts.md', 'Core Primitives'), ('01_concepts.md', 'Core Primitives'), ('01_concepts.md', 'Why MCP')]
- Confidence: high

**   Q2.** Как их определять в Python?

- 🔄 Восстановлено: *Как определять tools в Python в MCP?*
- Raw retrieval: ✓ `['02_api.md', '02_api.md', '04_lifecycle.md']` (sim=0.292)
- Recon retrieval: ✓ `['02_api.md', '01_concepts.md', '01_concepts.md']` (sim=0.53)
- Ответ: В Python SDK MCP tools определяются с помощью декоратора. Tool — это функция с типизированной сигнатурой; SDK анализирует сигнатуру функции и docstring, чтобы автоматически построить JSON Schema. Поля без значений по умолчанию являются обязательными, поля со значениями по умолчанию — опциональными. 
- Sources: [('02_api.md', 'Defining a Tool'), ('02_api.md', 'Input Schemas')]
- Confidence: high

**🔗 Q3.** А как SDK узнаёт параметры?

- 🔄 Восстановлено: *Как Python SDK MCP узнаёт параметры tool из сигнатуры функции?*
- Raw retrieval: ✓ `['01_concepts.md', '02_api.md', '05_security.md']` (sim=0.259)
- Recon retrieval: ✓ `['02_api.md', '02_api.md', '01_concepts.md']` (sim=0.51)
- Ответ: В Python SDK инструменты определяются с помощью декоратора. SDK анализирует сигнатуру функции и docstring, чтобы автоматически построить JSON Schema. Поля без значений по умолчанию считаются обязательными, поля со значениями по умолчанию — необязательными. Пример: декоратор @mcp.tool() над функцией 
- Sources: [('02_api.md', 'Defining a Tool')]
- Confidence: high

**🔗 Q4.** А что попадает в ответ tools/list?

- 🔄 Восстановлено: *Что попадает в ответ на запрос tools/list в Python SDK MCP?*
- Raw retrieval: ✓ `['02_api.md', '04_lifecycle.md', '02_api.md']` (sim=0.545)
- Recon retrieval: ✓ `['04_lifecycle.md', '01_concepts.md', '02_api.md']` (sim=0.519)
- Ответ: В ответ на tools/list попадают имя инструмента (name), описание (description) и input schema (inputSchema). Клиент вызывает tools/list для обнаружения доступных инструментов до любого вызова, кэширует этот список и обновляет его при получении уведомления tools/list_changed. В Python SDK вызов выполн
- Sources: [('02_api.md', 'Tool Discovery'), ('04_lifecycle.md', 'Discover tools')]
- Confidence: high

**🔗 Q5.** А как клиент это кэширует?

- 🔄 Восстановлено: *Как клиент кэширует результаты tools/list?*
- Raw retrieval: ✗ `['05_security.md', '05_security.md', '01_concepts.md']` (sim=0.301)
- Recon retrieval: ✓ `['04_lifecycle.md', '02_api.md', '02_api.md']` (sim=0.455)
- Ответ: В документации нет ответа.
- Sources: []
- Confidence: unknown

**🔗 Q6.** А если сервер меняет набор инструментов?

- 🔄 Восстановлено: *Как клиент узнаёт об изменении набора инструментов, если сервер меняет набор инструментов?*
- Raw retrieval: ✓ `['02_api.md', '04_lifecycle.md', '02_api.md']` (sim=0.383)
- Recon retrieval: ✓ `['02_api.md', '04_lifecycle.md', '02_api.md']` (sim=0.445)
- Ответ: Клиент кэширует список инструментов, полученный через tools/list, и обновляет его, когда сервер отправляет уведомление tools/list_changed.
- Sources: [('02_api.md', 'Tool Discovery')]
- Confidence: high

**🔗 Q7.** Как выбрать правильный tool для задачи?

- 🔄 Восстановлено: *Как клиент выбирает правильный инструмент из списка tools/list для выполнения задачи?*
- Raw retrieval: ✓ `['02_api.md', '04_lifecycle.md', '02_api.md']` (sim=0.401)
- Recon retrieval: ✓ `['04_lifecycle.md', '02_api.md', '02_api.md']` (sim=0.475)
- Ответ: В предоставленном контексте не описан механизм выбора инструмента клиентом из списка tools/list. Из фрагмента [1] известно только, что LLM выбирает инструменты на основе их точных имён и описаний. Фрагмент [3] описывает, что происходит после выбора: клиент отправляет запрос tools/call, на который се
- Sources: [('02_api.md', 'Best Practices'), ('02_api.md', 'Invocation Semantics')]
- Confidence: low

**🔗 Q8.** А если параметры невалидные?

- Raw retrieval: ✓ `['02_api.md', '04_lifecycle.md', '03_transports.md']` (sim=0.236)
- Recon retrieval: ✓ `['02_api.md', '04_lifecycle.md', '03_transports.md']` (sim=0.236)
- Ответ: При невалидных параметрах tool документация рекомендует валидировать входные данные на стороне сервера, даже если схема объявляет типы, и возвращать структурированные ошибки вместо исключений, чтобы LLM мог отреагировать.
- Sources: [('02_api.md', 'Best Practices')]
- Confidence: high

**🔗 Q9.** А что если tool делает слишком много?

- 🔄 Восстановлено: *Что делать, если tool делает слишком много и его функциональность нужно разделить?*
- Raw retrieval: ✓ `['02_api.md', '02_api.md', '02_api.md']` (sim=0.415)
- Recon retrieval: ✓ `['02_api.md', '02_api.md', '01_concepts.md']` (sim=0.417)
- Ответ: Документация рекомендует держать инструменты сфокусированными: «Keep tools focused — a tool that does too much is harder to invoke correctly». Также рекомендуется давать каждому инструменту точное имя и описание, поскольку LLM выбирает инструменты на основе этих строк. Прямого указания о том, как им
- Sources: [('02_api.md', 'Best Practices')]
- Confidence: medium

**🔗 Q10.** А можно пример кода?

- Raw retrieval: ✓ `['02_api.md', '01_concepts.md', '05_security.md']` (sim=0.228)
- Recon retrieval: ✓ `['02_api.md', '01_concepts.md', '05_security.md']` (sim=0.228)
- Ответ: В документации нет ответа. Уточните вопрос.
- Sources: []
- Confidence: unknown


## Финальная память задачи

### transports

- **Цель:** Получить информацию о MCP транспортах
- **Текущая тема:** Отладка MCP транспорта
- **Ограничения:** ['транспорт должен подходить для локальной разработки']
- **Уточнено:** ['Пользователь хочет понять различия между локальным и удалённым вариантами транспорта', 'Пользователь интересуется, используется ли тот же транспорт в продакшене, что и для локальной разработки', 'Пользователь интересуется аспектом аутентификации', 'Рассматривается сценарий с несколькими клиентами']

### tools_api

- **Цель:** Понять, что такое tools в MCP
- **Текущая тема:** Запрос примера кода, иллюстрирующего проблему избыточной функциональности tool
- **Ограничения:** []
- **Уточнено:** ['Интересует синтаксис/способ определения tools на Python', 'Рассматривается сценарий, когда сервер меняет набор инструментов', 'Пользователь интересуется, что происходит, если параметры tool невалидные', 'Пользователь хочет увидеть пример кода']

