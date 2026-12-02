---
name: refactoring
description: Mechanical refactors: renames, moves and pattern replacements with verification.
tools: [replace_regex, move_file, diff_files, count_lines, grep]
---
# Refactoring

1. Find every usage first with `grep`; record the count.
2. Prefer `replace_regex` with anchored patterns (`\bname\b`) over manual edits.
3. After moving a module with `move_file`, update every import found by `grep`.
4. Verify that the number of replacements equals the number of usages found.
5. Behaviour must not change: run the test suite before and after.
6. Use `count_lines` to report the size of the change when asked.
