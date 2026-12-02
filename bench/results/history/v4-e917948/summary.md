| group | success | prompt tok (median) | uncached prompt tok | cached share | completion tok | LLM calls | peak prompt | compactions per run | prefix kept | wall, s | HTTP errors | failures |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| inventory-baseline-16384 | 3/3 | 160,580 | 23,621 | 87% | 2,150 | 21 | 9,529 | 0, 0, 0 | 1.000 | 58 | 0 | - |
| inventory-harness-16384 | 3/3 | 184,692 | 49,268 | 73% | 1,421 | 26 | 9,546 | 0, 0, 0 | 1.000 | 41 | 0 | - |
| inventory_long-baseline-10000 | 1/3 | 218,696 | 34,618 | 86% | 2,444 | 32 | 9,185 | 0, 0, 0 | 1.000 | 80 | 0 | context_overflow, context_overflow |
| inventory_long-baseline-16384 | 3/3 | 360,556 | 51,948 | 86% | 3,361 | 40 | 13,338 | 0, 0, 0 | 1.000 | 107 | 0 | - |
| inventory_long-baseline-8000 | 0/3 | 135,737 | 24,338 | 85% | 1,422 | 23 | 7,849 | 0, 0, 0 | 1.000 | 50 | 0 | context_overflow, context_overflow, context_overflow |
| inventory_long-baseline-nolimit | 3/3 | 286,408 | 34,376 | 88% | 2,505 | 40 | 10,003 | 0, 0, 0 | 1.000 | 90 | 0 | - |
| inventory_long-harness-10000 | 1/3 | 256,310 | 90,934 | 65% | 4,120 | 52 | 7,729 | 3, 3, 2 | 0.954 | 106 | 0 | max_turns, changelog_modules |
| inventory_long-harness-16384 | 2/3 | 439,784 | 82,920 | 81% | 2,877 | 55 | 12,531 | 1, 1, 0 | 0.989 | 90 | 0 | max_turns |
| inventory_long-harness-8000 | 2/3 | 204,454 | 52,262 | 74% | 6,049 | 52 | 7,166 | 3, 5, 3 | 0.938 | 127 | 0 | changelog_modules |

Code version: e917948
