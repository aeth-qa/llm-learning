# День 24. Цитаты, источники, анти-галлюцинации

**Вопросов:** 9 обычных + 6 ловушек
**Порог similarity:** 0.45
**Режимы:** threshold-only и threshold + LLM-check

## Сводка

| Режим | Answered | +sources | +quotes | Verified | Semantic | Trap refusal | Trap halluc |
|---|---:|---:|---:|---:|---:|---:|---:|
| fixed | 5/9 | 5/5 | 5/5 | 7/7 | 5/5 | 6/6 | 0/6 |
| fixed +LLM-check | 5/9 | 5/5 | 5/5 | 8/8 | 5/5 | 6/6 | 0/6 |
| structure | 9/9 | 9/9 | 9/9 | 12/12 | 9/9 | 6/6 | 0/6 |
| structure +LLM-check | 9/9 | 9/9 | 9/9 | 12/12 | 9/9 | 6/6 | 0/6 |

## Отказы на обычных вопросах (fixed, threshold-only)

- **Q6** sim=0.375: low_sim (0.37 < 0.45)
- **Q7** sim=0.389: low_sim (0.39 < 0.45)
- **Q8** sim=0.288: low_sim (0.29 < 0.45)
- **Q9** sim=0.438: low_sim (0.44 < 0.45)

## Ловушки: кто отсекает (код или LLM)

### fixed +LLM-check

- Q10: 🛡 threshold (sim=0.386)
- Q11: 🛡 LLM-check (sim=0.451)
- Q12: 🛡 LLM-check (sim=0.551)
- Q13: 🛡 LLM-check (sim=0.459)
- Q14: 🛡 LLM-check (sim=0.51)
- Q15: 🛡 LLM-check (sim=0.461)

### structure +LLM-check

- Q10: 🛡 threshold (sim=0.375)
- Q11: 🛡 threshold (sim=0.413)
- Q12: 🛡 LLM-check (sim=0.5)
- Q13: 🛡 threshold (sim=0.43)
- Q14: 🛡 LLM-check (sim=0.512)
- Q15: 🛡 threshold (sim=0.445)

