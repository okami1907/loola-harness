| group | success | prompt tok (median) | uncached prompt tok | cached share | completion tok | LLM calls | peak prompt | compactions per run | prefix kept | wall, s | HTTP errors | failures |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| inventory-baseline-16384 | 3/3 | 154,108 | 35,964 | 80% | 1,886 | 22 | 9,155 | 0, 0, 0 | 1.000 | 66 | 0 | - |
| inventory-harness-16384 | 3/3 | 187,276 | 43,404 | 77% | 1,135 | 30 | 8,523 | 0, 0, 0 | 1.000 | 51 | 0 | - |
| inventory_long-baseline-10000 | 1/3 | 185,480 | 29,448 | 84% | 2,118 | 26 | 9,740 | 0, 0, 0 | 1.000 | 83 | 0 | context_overflow, context_overflow |
| inventory_long-baseline-16384 | 3/3 | 244,735 | 34,124 | 85% | 2,644 | 33 | 10,565 | 0, 0, 0 | 1.000 | 103 | 0 | - |
| inventory_long-baseline-8000 | 0/3 | 142,307 | 27,534 | 81% | 1,702 | 24 | 7,973 | 0, 0, 0 | 1.000 | 69 | 0 | context_overflow, context_overflow, context_overflow |
| inventory_long-baseline-nolimit | 3/3 | 283,153 | 75,034 | 82% | 2,398 | 40 | 12,763 | 0, 0, 0 | 1.000 | 106 | 0 | - |
| inventory_long-harness-10000 | 2/3 | 324,961 | 132,065 | 59% | 4,560 | 63 | 8,098 | 3, 3, 3 | 0.956 | 140 | 0 | max_turns |
| inventory_long-harness-16384 | 3/3 | 322,561 | 111,105 | 66% | 2,712 | 39 | 12,432 | 0, 1, 2 | 0.978 | 81 | 0 | - |
| inventory_long-harness-8000 | 2/3 | 187,865 | 103,538 | 45% | 3,998 | 47 | 6,362 | 3, 3, 6 | 0.932 | 98 | 0 | max_turns |

Code version: 0f768db
