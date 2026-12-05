# День 21. Индексация документов

**Документов:** 5, символов: 11374

## Размеры индексов

| Стратегия | Чанков | Средний размер | Файл |
|---|---:|---:|---|
| fixed | 12 | 1064 симв. | index_fixed.json (378 KB) |
| structure | 29 | 368 симв. | index_structure.json (894 KB) |

## Разорванность (эвристики по всем, LLM по подвыборке)

| Метрика | Fixed эвр | Fixed LLM | Structure эвр | Structure LLM |
|---|---:|---:|---:|---:|
| breaks_sentence | 1/12 | 10/12 | 0/29 | 0/15 |
| breaks_function | 0/12 | 2/12 | 0/29 | 0/15 |
| breaks_table | 0/12 | 2/12 | 0/29 | 0/15 |
| breaks_list | 0/12 | 0/12 | 0/29 | 0/15 |
| missing_context | 5/12 | 5/12 | 0/29 | 0/15 |

## Сравнение эвристик vs LLM-судья

### Fixed

| Метрика | Только эвр | Только LLM | Оба |
|---|---:|---:|---:|
| breaks_sentence | 0 | 9 | 1 |
| breaks_function | 0 | 2 | 0 |
| breaks_table | 0 | 2 | 0 |
| breaks_list | 0 | 0 | 0 |
| missing_context | 1 | 1 | 4 |

### Structure

| Метрика | Только эвр | Только LLM | Оба |
|---|---:|---:|---:|
| breaks_sentence | 0 | 0 | 0 |
| breaks_function | 0 | 0 | 0 |
| breaks_table | 0 | 0 | 0 |
| breaks_list | 0 | 0 | 0 |
| missing_context | 0 | 0 | 0 |

