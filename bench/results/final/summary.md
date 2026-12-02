| group | success | prompt tok (median) | uncached prompt tok | cached share | completion tok | LLM calls | peak prompt | compactions per run | prefix kept | wall, s | HTTP errors | failures |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| inventory-baseline-16384 | 2/3 | 142,122 | 24,234 | 83% | 1,969 | 22 | 9,651 | 0, 0, 0 | 1.000 | 72 | 0 | changelog_section+changelog_modules |
| inventory-harness-16384 | 3/3 | 231,210 | 25,967 | 86% | 1,908 | 29 | 11,305 | 0, 0, 0 | 1.000 | 60 | 0 | - |
| inventory_long-baseline-10000 | 3/3 | 260,004 | 26,916 | 89% | 2,548 | 38 | 9,852 | 0, 0, 0 | 1.000 | 109 | 0 | - |
| inventory_long-baseline-16384 | 2/3 | 271,674 | 41,745 | 83% | 2,781 | 36 | 11,468 | 0, 0, 0 | 1.000 | 98 | 0 | context_overflow |
| inventory_long-baseline-nolimit | 3/3 | 294,674 | 42,002 | 86% | 2,691 | 41 | 11,125 | 0, 0, 0 | 1.000 | 114 | 0 | - |
| inventory_long-harness-10000 | 2/3 | 275,874 | 60,875 | 76% | 3,761 | 54 | 7,754 | 4, 2, 2 | 0.957 | 108 | 0 | changelog_modules |
| inventory_long-harness-16384 | 3/3 | 309,255 | 49,159 | 84% | 2,281 | 42 | 11,103 | 0, 0, 1 | 0.993 | 88 | 0 | - |

Code version: 8f524e6
