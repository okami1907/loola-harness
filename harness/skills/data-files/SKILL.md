---
name: data-files
description: Inspect and edit JSON, CSV and SQLite data files safely.
tools: [json_get, json_set, csv_summary, sqlite_query]
---
# Data files

1. Inspect before editing: `json_get` with an empty `key_path` for small files, a dotted path
   for large ones; `csv_summary` for CSV files instead of reading them whole.
2. `sqlite_query` is read-only; use `SELECT ... LIMIT 50` and select only needed columns.
3. Edit JSON with `json_set`, passing the value as JSON text (`"\"text\""`, `42`, `true`).
4. Never rewrite a data file by hand with `write_file` unless it is new.
5. After editing, read the changed key back to verify.
