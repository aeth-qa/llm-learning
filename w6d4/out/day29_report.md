# День 29. Оптимизация локальной LLM

**Дата:** 2026-12-15 22:00

**Метрика success** = correct + correct_refusal

## Сводная таблица

| Вариант | Success | Correct | Refusal | Partial | TTFT cold | TTFT warm | tok/s | RAM (MB) | Errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 4b-q4-json | **6/10** | 5 | 1 | 3 | 2.27s | 8.6s | 10.06 | 4798.2 | 0 |
| 4b-q4-plain | **7/10** | 6 | 1 | 3 | 11.0s | 10.45s | 9.06 | 5816.4 | 0 |
| 4b-q4-cot | **4/10** | 3 | 1 | 6 | 12.38s | 12.16s | 8.7 | 6869.1 | 0 |
| 4b-q4-fewshot | **4/10** | 3 | 1 | 6 | 14.55s | 14.31s | 8.89 | 7855.3 | 0 |
| 4b-q8-json | **4/10** | 3 | 1 | 5 | 25.11s | 19.38s | 6.6 | 6542.6 | 0 |
| 9b-q4-json | **6/10** | 5 | 1 | 3 | 32.03s | 20.67s | 5.05 | 7908.9 | 0 |

## Детально по вариантам

### 4b-q4-json

**Config:** model=`qwen3.5:4b`, ctx=4096, template=`json`

- success: 6/10
- ttft cold: 2.27s, warm avg: 8.6s
- tok/s: 10.06
- RAM peak: 4798.2 MB
- errors: 0

### 4b-q4-plain

**Config:** model=`qwen3.5:4b`, ctx=4096, template=`plain`

- success: 7/10
- ttft cold: 11.0s, warm avg: 10.45s
- tok/s: 9.06
- RAM peak: 5816.4 MB
- errors: 0

### 4b-q4-cot

**Config:** model=`qwen3.5:4b`, ctx=4096, template=`cot`

- success: 4/10
- ttft cold: 12.38s, warm avg: 12.16s
- tok/s: 8.7
- RAM peak: 6869.1 MB
- errors: 0

### 4b-q4-fewshot

**Config:** model=`qwen3.5:4b`, ctx=4096, template=`fewshot`

- success: 4/10
- ttft cold: 14.55s, warm avg: 14.31s
- tok/s: 8.89
- RAM peak: 7855.3 MB
- errors: 0

### 4b-q8-json

**Config:** model=`qwen3.5:4b-q8_0`, ctx=4096, template=`json`

- success: 4/10
- ttft cold: 25.11s, warm avg: 19.38s
- tok/s: 6.6
- RAM peak: 6542.6 MB
- errors: 0

### 9b-q4-json

**Config:** model=`qwen3.5:9b`, ctx=4096, template=`json`

- success: 6/10
- ttft cold: 32.03s, warm avg: 20.67s
- tok/s: 5.05
- RAM peak: 7908.9 MB
- errors: 0

