| group | success | prompt tok (median) | uncached prompt tok | cached share | completion tok | LLM calls | peak prompt | compactions per run | prefix kept | wall, s | HTTP errors | failures |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| inventory-baseline-16384 | 3/3 | 119,608 | 19,128 | 84% | 1,928 | 19 | 8,375 | 0, 0, 0 | 1.000 | 56 | 0 | - |
| inventory-harness-16384 | 3/3 | 191,664 | 52,573 | 78% | 1,395 | 30 | 10,670 | 0, 0, 0 | 1.000 | 58 | 0 | - |
| inventory_long-baseline-10000 | 0/3 | 173,293 | 14,131 | 93% | 1,811 | 25 | 9,954 | 0, 0, 0 | 1.000 | 74 | -3 | context_overflow, context_overflow, context_overflow |
| inventory_long-baseline-16384 | 2/3 | 290,011 | 19,836 | 93% | 2,623 | 37 | 10,393 | 0, 0, 0 | 1.000 | 96 | 0 | version_bumped+changelog_section+changelog_modules |
| inventory_long-baseline-nolimit | 3/3 | 353,494 | 29,125 | 93% | 3,162 | 45 | 10,946 | 0, 0, 0 | 1.000 | 134 | 0 | - |
| inventory_long-harness-10000 | 0/3 | 170,958 | 47,566 | 72% | 3,389 | 37 | 7,752 | 2, 1, 3 | 0.960 | 76 | 0 | changelog_modules, loop, max_turns |
| inventory_long-harness-16384 | 2/3 | 444,040 | 101,000 | 77% | 2,950 | 56 | 12,387 | 0, 1, 1 | 0.989 | 98 | 0 | changelog_modules |

Code version: 6777195, a0818e6
