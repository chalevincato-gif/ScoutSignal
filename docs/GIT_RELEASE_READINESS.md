# Git release readiness

The candidate is a local working-tree snapshot. Read-only Git inspection found an unborn `main`, no staged entries, no configured remote and no stale lock files. The managed session grants read access to `.git`. Local staging and the initial commit require an authorized environment with repository metadata write access.

## Candidate inventory

Use `git ls-files --cached --others --exclude-standard` to reproduce the candidate inventory, then check each path against the intended release. This includes application sources, migrations, tests, deployment definitions, lockfiles, environment examples and public documentation. The private working inventory is at `.runtime/release-candidate-files.txt`. It reflects the scan point during the sprint. Regenerate it after edits.

Ignore rules excluded the private runtime and cache paths, SQLite runtime database, frontend dependencies and build output. Checks also confirmed that the prepared review database and frozen benchmark result file are ignored. Keep coordinator files, backups, model files, exports, screenshots with private information and real environment files outside the release tree.

A working-tree scan checked candidate file paths and content for common credential formats, private-key headers and credential-bearing URLs. It returned no hits. This heuristic scan has limited coverage. Inspect the environment template, screenshots and candidate documents manually, then audit the exact staged tree before committing.

## Local commit gate

1. Use an authorized local Git session with write access to this repository's metadata. Confirm the intended repository path and approved author identity before staging.
2. Stage the reviewed candidate paths explicitly. Review `git diff --cached --name-status` and `git diff --cached --check`. Scan the staged content for secrets and confirm ignored runtime material is absent.
3. Run the release checks for the staged candidate. If the initial commit is authorized, create it locally and verify its SHA, author and tree. Audit all history proposed for publication at that point.
4. Keep remote creation, upload and publication pending explicit approval.
