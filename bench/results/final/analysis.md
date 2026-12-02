| group | success | median calls | computed with perfect cache | provider misses | reply reserve failing all runs |
|---|---|---|---|---|---|
| inventory-baseline-16384 | 2/3 | 17 | 9,432 | 22/53 (42%) | 9,054 |
| inventory-harness-16384 | 3/3 | 23 | 9,241 | 32/71 (45%) | 7,248 |
| inventory_long-baseline-10000 | 0/3 | 24 | 9,855 | 26/64 (41%) | 444 |
| inventory_long-baseline-16384 | 3/3 | 37 | 12,775 | 44/111 (40%) | 6,938 |
| inventory_long-baseline-8000 | 0/3 | 25 | 7,907 | 33/65 (51%) | 138 |
| inventory_long-baseline-nolimit | 2/3 | 36 | 9,688 | 59/115 (51%) | - |
| inventory_long-harness-10000 | 3/3 | 56 | 24,852 | 71/143 (50%) | 2,235 |
| inventory_long-harness-16384 | 2/3 | 54 | 21,763 | 72/150 (48%) | 3,899 |
| inventory_long-harness-8000 | 1/3 | 63 | 20,849 | 82/170 (48%) | 1,726 |

inventory @ 16384: calls 17 -> 23 (+35%), prompt tokens 96,762 -> 156,842 (+62%)
inventory_long @ 8000: calls 25 -> 63 (+152%), prompt tokens 145,027 -> 260,395 (+80%)
inventory_long @ 10000: calls 24 -> 56 (+133%), prompt tokens 163,243 -> 290,416 (+78%)
inventory_long @ 16384: calls 37 -> 54 (+46%), prompt tokens 319,438 -> 440,433 (+38%)
baseline: 5/12 successful runs with a window limit
harness: 9/12 successful runs with a window limit
