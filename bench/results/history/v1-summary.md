| group | success | prompt tok (median) | uncached prompt tok | cached share | completion tok | LLM calls | peak prompt | compactions per run | prefix kept | wall, s | HTTP errors | failures |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| inventory-baseline-16384 | 3/3 | 193,713 | 34,677 | 81% | 2,252 | 26 | 10,199 | 0, 0, 0 | 1.000 | 57 | 0 | - |
| inventory-harness-16384 | 3/3 | 196,159 | 29,020 | 80% | 1,582 | 32 | 9,085 | 0, 0, 0 | 1.000 | 48 | 0 | - |
| inventory_long-baseline-10000 | 0/3 | 214,328 | 27,924 | 89% | 2,589 | 31 | 10,037 | 0, 0, 0 | 1.000 | 76 | 0 | context_overflow, context_overflow, context_overflow |
| inventory_long-baseline-16384 | 3/3 | 346,098 | 28,110 | 92% | 2,990 | 40 | 12,490 | 0, 0, 0 | 1.000 | 95 | 0 | - |
| inventory_long-baseline-nolimit | 3/3 | 352,968 | 18,167 | 94% | 3,363 | 40 | 13,700 | 0, 0, 0 | 1.000 | 103 | 0 | - |
| inventory_long-harness-10000 | 1/3 | 284,653 | 35,901 | 78% | 4,347 | 56 | 7,729 | 2, 3, 1 | 0.962 | 114 | 0 | max_turns, loop |
| inventory_long-harness-16384 | 2/3 | 321,182 | 44,386 | 85% | 3,974 | 43 | 12,560 | 0, 1, 2 | 0.981 | 89 | 0 | max_turns |

Code version: ?
