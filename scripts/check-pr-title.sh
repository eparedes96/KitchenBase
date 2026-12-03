#!/usr/bin/env bash
# Validates the pull request title against the project convention (D-039):
#   type(scope): summary   -- English, imperative, max 72 characters.
# Usage: PR_TITLE="feat(db): add x" scripts/check-pr-title.sh
set -euo pipefail

title="${PR_TITLE:-}"
pattern='^(feat|fix|docs|db|refactor|test|ci|chore|release)(\([a-z0-9-]+\))?: .+$'

if [[ -z "$title" ]]; then
  echo "::error::PR_TITLE is empty."
  exit 1
fi

if (( ${#title} > 72 )); then
  echo "::error::PR title is ${#title} characters long (max 72): $title"
  exit 1
fi

if ! [[ "$title" =~ $pattern ]]; then
  echo "::error::PR title does not follow 'type(scope): summary': $title"
  echo "Allowed types: feat, fix, docs, db, refactor, test, ci, chore, release."
  exit 1
fi

echo "PR title OK: $title"
