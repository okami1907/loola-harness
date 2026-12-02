| group | success | prompt tok (median) | uncached prompt tok | cached share | completion tok | LLM calls | peak prompt | compactions per run | prefix kept | wall, s | HTTP errors | failures |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| inventory-baseline-16384 | 2/3 | 96,762 | 22,778 | 78% | 1,748 | 17 | 9,432 | 0, 0, 0 | 1.000 | 57 | 0 | changelog_section+changelog_modules |
| inventory-harness-16384 | 3/3 | 156,842 | 33,520 | 80% | 1,352 | 23 | 9,241 | 0, 0, 0 | 1.000 | 63 | 0 | - |
| inventory_long-baseline-10000 | 0/3 | 163,243 | 31,787 | 82% | 1,437 | 24 | 9,855 | 0, 0, 0 | 1.000 | 60 | 0 | context_overflow, context_overflow, context_overflow |
| inventory_long-baseline-16384 | 3/3 | 319,438 | 40,964 | 84% | 3,001 | 37 | 12,775 | 0, 0, 0 | 1.000 | 114 | 0 | - |
| inventory_long-baseline-8000 | 0/3 | 145,027 | 23,194 | 84% | 1,636 | 25 | 7,907 | 0, 0, 0 | 1.000 | 82 | 0 | context_overflow, context_overflow, context_overflow |
| inventory_long-baseline-nolimit | 2/3 | 243,930 | 36,851 | 84% | 2,495 | 36 | 9,688 | 0, 0, 0 | 1.000 | 106 | 0 | changelog_section+changelog_modules |
| inventory_long-harness-10000 | 3/3 | 290,416 | 82,209 | 72% | 4,011 | 56 | 7,789 | 1, 3, 3 | 0.961 | 132 | 0 | - |
| inventory_long-harness-16384 | 2/3 | 440,433 | 84,716 | 75% | 3,038 | 54 | 12,493 | 1, 1, 1 | 0.982 | 148 | 0 | max_turns |
| inventory_long-harness-8000 | 1/3 | 260,395 | 68,849 | 73% | 4,521 | 63 | 6,319 | 3, 3, 4 | 0.953 | 155 | 0 | max_turns, max_turns |

Code version: 4151296
