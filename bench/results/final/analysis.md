| group | success | median calls | computed with perfect cache | provider misses | reply reserve failing all runs |
|---|---|---|---|---|---|
| inventory-baseline-16384 | 3/3 | 21 | 9,529 | 25/66 (38%) | 8,186 |
| inventory-harness-16384 | 3/3 | 26 | 9,546 | 46/77 (60%) | 8,331 |
| inventory_long-baseline-10000 | 1/3 | 32 | 9,185 | 52/96 (54%) | 872 |
| inventory_long-baseline-16384 | 3/3 | 40 | 13,338 | 54/115 (47%) | 6,729 |
| inventory_long-baseline-8000 | 0/3 | 23 | 7,849 | 35/61 (57%) | 210 |
| inventory_long-baseline-nolimit | 3/3 | 40 | 10,003 | 62/117 (53%) | - |
| inventory_long-harness-10000 | 1/3 | 52 | 24,075 | 79/142 (56%) | 2,324 |
| inventory_long-harness-16384 | 2/3 | 55 | 21,648 | 57/128 (45%) | 7,133 |
| inventory_long-harness-8000 | 2/3 | 52 | 22,387 | 72/139 (52%) | 1,590 |

inventory @ 16384: calls 21 -> 26 (+24%), prompt tokens 160,580 -> 184,692 (+15%)
inventory_long @ 8000: calls 23 -> 52 (+126%), prompt tokens 135,737 -> 204,454 (+51%)
inventory_long @ 10000: calls 32 -> 52 (+62%), prompt tokens 218,696 -> 256,310 (+17%)
inventory_long @ 16384: calls 40 -> 55 (+38%), prompt tokens 360,556 -> 439,784 (+22%)
baseline: 7/12 successful runs with a window limit
harness: 8/12 successful runs with a window limit
