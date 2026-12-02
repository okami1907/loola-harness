| group | success | prefix tok (1st request) | prompt tok (median) | cached share | cost $/run (median) | LLM calls | distractor calls (per run) | search_tools: calls, real among returned |
|---|---|---|---|---|---|---|---|---|
| inventory-baseline-nolimit-cat92 | 3/3 | 5,389 | 223,160 | 95% | 0.0281 | 22 | 0, 0, 0 | - |
| inventory-harness-nolimit-cat92 | 3/3 | 757 | 112,719 | 86% | 0.0182 | 22 | 0, 0, 0 | 0, 0/0 |

Distractors called: none
Code version: 98bea21

search_tools probe (offline, same 120-tool catalog):
- `run tests` -> `run_pytest`: rank 2; top 5: ['run_unit_tests_remote', 'run_pytest', 'python_debugger_attach', 'run_python', 'sqlite_query']
- `edit a file` -> `edit_file`: rank 1; top 5: ['edit_file', 'append_file', 'csv_summary', 'delete_file', 'diff_files']
- `read file` -> `read_file`: rank 2; top 5: ['file_read_lines', 'read_file', 'image_read', 'json_get', 'append_file']
- `search code for text` -> `grep`: rank 2; top 5: ['search_code_index', 'grep', 'count_lines', 'docker_search', 'email_search']
- `bump version` -> `bump_version`: rank 1; top 5: ['bump_version', 'version_bump_npm', 'changelog_add']
- `add changelog entry` -> `changelog_add`: rank 1; top 5: ['changelog_add', 'changelog_generate']
- `git diff` -> `git_diff`: rank 1; top 5: ['git_diff', 'git_commit', 'git_status', 'diff_files', 'git_log']
- `query sqlite database` -> `sqlite_query`: rank 1; top 5: ['sqlite_query', 'redis_delete', 'redis_describe', 'redis_list', 'redis_read']
