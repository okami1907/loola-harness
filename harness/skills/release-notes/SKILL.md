---
name: release-notes
description: Release checklist: bump the version and write the CHANGELOG entry after fixes.
tools: [toml_get, bump_version, changelog_add, read_file]
final: changelog_add
---
# Release notes

Follow this checklist exactly after code changes are done and all tests pass.

1. Read the current version: `toml_get` with `key_path` = `project.version`.
2. Decide the bump: bug fixes only -> `patch`; new backwards-compatible features -> `minor`;
   breaking changes -> `major`. Call `bump_version` once.
3. Add exactly one new section with `changelog_add`:
   - `version`: the new version; `date`: the release date given in the task (YYYY-MM-DD);
   - `section`: `Fixed` for bug fixes;
   - `entries`: one entry per fixed bug, each starting with the module name in backticks,
     followed by a colon and a short description of the user-visible effect, e.g.
     "`billing`: invoices no longer drop the last line item".
4. Never edit or reorder existing CHANGELOG sections.
5. Do not commit unless the task asks for it.
6. Finish with a final message listing the new version and the entries.
