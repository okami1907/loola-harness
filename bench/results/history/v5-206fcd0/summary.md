| group | success | prompt tok (median) | uncached prompt tok | cached share | completion tok | LLM calls | peak prompt | compactions per run | prefix kept | wall, s | HTTP errors | failures |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| inventory-baseline-16384 | 3/3 | 166,556 | 45,340 | 73% | 2,180 | 22 | 10,903 | 0, 0, 0 | 1.000 | 71 | 0 | - |
| inventory-harness-16384 | 3/3 | 151,252 | 26,463 | 77% | 1,299 | 23 | 8,891 | 0, 0, 0 | 1.000 | 47 | 0 | - |
| inventory_long-baseline-10000 | 0/3 | 161,215 | 18,394 | 88% | 1,929 | 23 | 9,916 | 0, 0, 0 | 1.000 | 74 | 0 | context_overflow, context_overflow, context_overflow |
| inventory_long-baseline-16384 | 3/3 | 295,952 | 26,033 | 88% | 2,597 | 43 | 10,246 | 0, 0, 0 | 1.000 | 126 | 0 | - |
| inventory_long-baseline-8000 | 0/3 | 136,388 | 21,987 | 84% | 1,527 | 23 | 7,911 | 0, 0, 0 | 1.000 | 62 | 0 | context_overflow, context_overflow, context_overflow |
| inventory_long-baseline-nolimit | 3/3 | 361,821 | 59,569 | 85% | 3,063 | 37 | 14,979 | 0, 0, 0 | 1.000 | 116 | 0 | - |
| inventory_long-harness-10000 | 3/3 | 250,809 | 70,257 | 70% | 4,252 | 51 | 8,134 | 3, 2, 2 | 0.959 | 128 | 0 | - |
| inventory_long-harness-16384 | 3/3 | 327,710 | 60,190 | 82% | 2,464 | 45 | 12,364 | 1, 0, 1 | 0.988 | 95 | 0 | - |
| inventory_long-harness-8000 | 2/3 | 215,001 | 63,953 | 68% | 4,761 | 51 | 6,880 | 4, 4, 4 | 0.934 | 135 | 0 | max_turns |

Code version: 206fcd0
