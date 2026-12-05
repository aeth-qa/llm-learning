# День 23. Реранкинг + BM25 + Query Rewrite

**Вопросов:** 13 (10 стандартных + 3 лексических)
**Индексов:** 2 (fixed, structure)
**Вариантов:** 5 (baseline, threshold, hybrid_bm25, rewrite, rerank)

## Retrieval-метрики

| Индекс | Вариант | Hit@3 | Precision | MRR | Stale | Correct |
|---|---|---:|---:|---:|---:|---:|
| fixed | baseline | 13/13 | 0.67 | 0.96 | 13 | 10/13 |
| fixed | threshold | 12/13 | 0.79 | 0.92 | 6 | 8/13 |
| fixed | hybrid_bm25 | 13/13 | 0.62 | 0.95 | 15 | 10/13 |
| fixed | rewrite | 13/13 | 0.62 | 0.96 | 15 | 9/13 |
| fixed | rerank | 13/13 | 0.69 | 1.0 | 12 | 10/13 |
| structure | baseline | 13/13 | 0.77 | 0.88 | 9 | 10/13 |
| structure | threshold | 13/13 | 0.81 | 0.88 | 7 | 10/13 |
| structure | hybrid_bm25 | 12/13 | 0.72 | 0.92 | 11 | 10/13 |
| structure | rewrite | 13/13 | 0.74 | 0.88 | 10 | 10/13 |
| structure | rerank | 13/13 | 0.77 | 1.0 | 9 | 10/13 |

## Детально: лексические вопросы (id 11-13)

### fixed / baseline: 3/3

- Q11: ✓ retrieval=['05_security.md', '05_security.md', '05_security.md']
- Q12: ✓ retrieval=['02_api.md', '02_api.md', '01_concepts.md']
- Q13: ✓ retrieval=['04_lifecycle.md', '01_concepts.md', '01_concepts.md']

### fixed / threshold: 3/3

- Q11: ✓ retrieval=['05_security.md', '05_security.md']
- Q12: ✓ retrieval=['02_api.md', '02_api.md']
- Q13: ✓ retrieval=['04_lifecycle.md']

### fixed / hybrid_bm25: 3/3

- Q11: ✓ retrieval=['05_security.md', '05_security.md', '01_concepts.md']
- Q12: ✓ retrieval=['02_api.md', '02_api.md', '01_concepts.md']
- Q13: ✓ retrieval=['04_lifecycle.md', '01_concepts.md', '01_concepts.md']

### fixed / rewrite: 3/3

- Q11: ✓ retrieval=['05_security.md', '05_security.md', '05_security.md']
- Q12: ✓ retrieval=['02_api.md', '02_api.md', '04_lifecycle.md']
- Q13: ✓ retrieval=['04_lifecycle.md', '01_concepts.md', '01_concepts.md']

### fixed / rerank: 3/3

- Q11: ✓ retrieval=['05_security.md', '05_security.md', '05_security.md']
- Q12: ✓ retrieval=['02_api.md', '02_api.md', '04_lifecycle.md']
- Q13: ✓ retrieval=['04_lifecycle.md', '01_concepts.md', '01_concepts.md']

### structure / baseline: 3/3

- Q11: ✓ retrieval=['05_security.md', '05_security.md', '01_concepts.md']
- Q12: ✓ retrieval=['02_api.md', '04_lifecycle.md', '02_api.md']
- Q13: ✓ retrieval=['04_lifecycle.md', '01_concepts.md', '03_transports.md']

### structure / threshold: 3/3

- Q11: ✓ retrieval=['05_security.md']
- Q12: ✓ retrieval=['02_api.md', '04_lifecycle.md', '02_api.md']
- Q13: ✓ retrieval=['04_lifecycle.md', '01_concepts.md']

### structure / hybrid_bm25: 2/3

- Q11: ✓ retrieval=['05_security.md', '01_concepts.md', '01_concepts.md']
- Q12: ✓ retrieval=['02_api.md', '02_api.md', '04_lifecycle.md']
- Q13: ✗ retrieval=['01_concepts.md', '01_concepts.md', '01_concepts.md']

### structure / rewrite: 3/3

- Q11: ✓ retrieval=['05_security.md', '05_security.md', '01_concepts.md']
- Q12: ✓ retrieval=['04_lifecycle.md', '02_api.md', '02_api.md']
- Q13: ✓ retrieval=['04_lifecycle.md', '01_concepts.md', '02_api.md']

### structure / rerank: 3/3

- Q11: ✓ retrieval=['05_security.md', '02_api.md', '05_security.md']
- Q12: ✓ retrieval=['02_api.md', '04_lifecycle.md', '02_api.md']
- Q13: ✓ retrieval=['04_lifecycle.md', '01_concepts.md', '03_transports.md']

