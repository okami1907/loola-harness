| group | success | median calls | computed with perfect cache | provider misses | reply reserve failing all runs |
|---|---|---|---|---|---|
| inventory-baseline-16384 | 3/3 | 22 | 10,903 | 30/63 (48%) | 8,348 |
| inventory-harness-16384 | 3/3 | 23 | 8,891 | 37/64 (58%) | 7,862 |
| inventory_long-baseline-10000 | 0/3 | 23 | 9,916 | 29/71 (41%) | 122 |
| inventory_long-baseline-16384 | 3/3 | 43 | 10,246 | 50/113 (44%) | 6,504 |
| inventory_long-baseline-8000 | 0/3 | 23 | 7,911 | 30/60 (50%) | 118 |
| inventory_long-baseline-nolimit | 3/3 | 37 | 14,979 | 51/108 (47%) | - |
| inventory_long-harness-10000 | 3/3 | 51 | 19,860 | 68/140 (49%) | 2,043 |
| inventory_long-harness-16384 | 3/3 | 45 | 17,156 | 46/112 (41%) | 7,921 |
| inventory_long-harness-8000 | 2/3 | 51 | 26,722 | 69/144 (48%) | 1,648 |

inventory @ 16384: calls 22 -> 23 (+5%), prompt tokens 166,556 -> 151,252 (-9%)
inventory_long @ 8000: calls 23 -> 51 (+122%), prompt tokens 136,388 -> 215,001 (+58%)
inventory_long @ 10000: calls 23 -> 51 (+122%), prompt tokens 161,215 -> 250,809 (+56%)
inventory_long @ 16384: calls 43 -> 45 (+5%), prompt tokens 295,952 -> 327,710 (+11%)
baseline: 6/12 successful runs with a window limit
harness: 11/12 successful runs with a window limit
