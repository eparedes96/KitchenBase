#!/usr/bin/env bash
# Static validation of SQL migrations (D-039).
#   1. File names follow NNN_snake_case.sql (three digits).
#   2. Numbers are unique and contiguous.
#   3. Migrations already merged into the base branch are never modified,
#      renamed or deleted (new files only).
#   4. New migrations start with a comment header.
#   5. A new migration that mentions a frozen semaphore-engine function must be
#      justified by a decision ID (D-NNN) in the PR body.
# Usage: BASE_REF=develop PR_BODY="..." scripts/check-migrations.sh
set -euo pipefail

dir="frontend/src/sql/migrations"
base="origin/${BASE_REF:-develop}"
engine='kb_base_unit_id|kb_convert_to_base|kb_find_pantry_match|compute_recipe_status|compute_library_status'
fail=0

err() { echo "::error::$*"; fail=1; }

# 1 + 2: names, uniqueness, contiguity.
prev=""
while IFS= read -r f; do
  name="$(basename "$f")"
  if ! [[ "$name" =~ ^([0-9]{3})_[a-z0-9_]+\.sql$ ]]; then
    err "Migration name must match NNN_snake_case.sql: $name"
    continue
  fi
  num=$((10#${BASH_REMATCH[1]}))
  if [[ -n "$prev" ]]; then
    if (( num == prev )); then
      err "Duplicate migration number $(printf '%03d' "$num")"
    elif (( num != prev + 1 )); then
      err "Gap in migration numbering: $(printf '%03d' "$prev") -> $(printf '%03d' "$num")"
    fi
  fi
  prev=$num
done < <(find "$dir" -maxdepth 1 -name '*.sql' | sort)

# 3: immutability of merged migrations.
while IFS=$'\t' read -r status path _rest; do
  [[ "$path" == "$dir"/* ]] || continue
  if [[ "$status" != "A" ]]; then
    err "Merged migrations are immutable (status $status): $path. Add a new migration instead."
  fi
done < <(git diff --name-status --no-renames "$base"...HEAD -- "$dir")

# 4 + 5: checks on added files only.
while IFS= read -r path; do
  [[ "$path" == "$dir"/*.sql ]] || continue
  first="$(head -n 1 "$path")"
  if [[ "$first" != --* ]]; then
    err "New migration must start with a comment header: $path"
  fi
  if grep -Eiq "$engine" "$path"; then
    if ! grep -Eq 'D-[0-9]{3}' <<<"${PR_BODY:-}"; then
      err "$path mentions a frozen engine function; the PR body must cite a decision (D-NNN)."
    fi
  fi
done < <(git diff --name-only --diff-filter=A --no-renames "$base"...HEAD -- "$dir")

if (( fail )); then
  exit 1
fi
echo "Migrations OK"
