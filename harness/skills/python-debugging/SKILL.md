---
name: python-debugging
description: Find and fix failing Python tests with minimal, verified changes.
tools: [run_pytest, read_file, grep, edit_file, run_python]
---
# Python debugging

1. Run the whole suite once with `run_pytest` to get the list of failures. Do not guess.
2. Group failures by module. Fix one module at a time.
3. For each failure read the assertion message first, then the function under test with
   `read_file` (use `start_line` to jump; do not re-read files you already have).
4. Before editing, state the root cause in one sentence. Fix the code, never the tests:
   tests are the specification.
5. Use `edit_file` with a small unique snippet. Keep the change to the smallest diff that fixes
   the root cause; do not reformat or refactor surrounding code.
6. Re-run only the affected test file (`run_pytest` with args `["tests/test_x.py"]`), then the
   full suite at the end.
7. If a fix breaks another test, revert it and reconsider the root cause.
8. Money values: use `decimal.Decimal` and `ROUND_HALF_UP` to cents; never compare floats for
   equality. Off-by-one bugs hide in `<` vs `<=`; whitespace bugs in `strip` vs `lstrip`.
