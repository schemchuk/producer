#!/usr/bin/env bash
# Bring every neighbour's local `main` level with `origin/main` (his word 2026-12-15).
# Runs at the start of every producer session (.claude/settings.json); safe to run by hand.
#
# Per repository:
#   behind only          -> fast-forward (checked out and clean: merge --ff-only; else fetch main:main)
#   ahead by content:     -> merge origin/main, push main (the service's own commits, never a task)
#   anything else ahead  -> left alone and named: an agent takes it to a PR
#   dirty, mid-operation -> left alone and named
# The brain is only ever fast-forwarded: the producer never pushes there.
# Prints one line per repository that is not level, and "mains: all level" when all are.
#
# Usage: sync-mains.sh [repo ...]   (no args: the studio's neighbours, relative to this repo)

set -u
here="$(cd "$(dirname "$0")/.." && pwd)"

if [ "$#" -eq 0 ]; then
  set -- "$here" \
    "$here/../director" "$here/../assembly" "$here/../postpilot" "$here/../brain" \
    "$here/../../../hivewood" "$here/../../../beekeeper-ai-integrator"
fi

notes=()
failed="$(mktemp -d)"; trap 'rm -rf "$failed"' EXIT
i=0
for repo in "$@"; do  # fetch all at once: a session should not wait on them one by one
  i=$((i + 1))
  ( timeout 60 git -C "$repo" fetch --prune -q origin 2>/dev/null || touch "$failed/$i" ) &
done
wait
note() { notes+=("$1: $2"); }

i=0
for repo in "$@"; do
  i=$((i + 1))
  [ -d "$repo/.git" ] || [ -f "$repo/.git" ] || continue
  name="$(basename "$(cd "$repo" && pwd)")"
  g() { git -C "$repo" "$@"; }

  if [ -e "$(g rev-parse --git-path index.lock)" ] || [ -e "$(g rev-parse --git-path MERGE_HEAD)" ] \
     || [ -d "$(g rev-parse --git-path rebase-merge)" ] || [ -d "$(g rev-parse --git-path rebase-apply)" ]; then
    note "$name" "a git operation is in progress, not touched"; continue
  fi
  if [ -e "$failed/$i" ]; then
    note "$name" "fetch failed, not touched"; continue
  fi
  g rev-parse -q --verify refs/heads/main >/dev/null && g rev-parse -q --verify refs/remotes/origin/main >/dev/null \
    || { note "$name" "no main or origin/main"; continue; }

  ahead=$(g rev-list --count origin/main..main)
  behind=$(g rev-list --count main..origin/main)
  [ "$ahead" -eq 0 ] && [ "$behind" -eq 0 ] && continue

  current="$(g branch --show-current)"
  clean=1; [ -n "$(g status --porcelain --untracked-files=no)" ] && clean=0
  # main checked out in another worktree of this repo?
  elsewhere=0
  while read -r wt; do
    [ "$wt" = "$(cd "$repo" && pwd)" ] && continue
    [ "$(git -C "$wt" branch --show-current 2>/dev/null)" = main ] && elsewhere=1
  done < <(g worktree list --porcelain | sed -n 's/^worktree //p')

  if [ "$ahead" -eq 0 ]; then
    if [ "$current" = main ]; then
      if [ "$clean" -eq 1 ] && g merge -q --ff-only origin/main 2>/dev/null; then
        note "$name" "fast-forwarded $behind"
      else
        note "$name" "main is $behind behind but has uncommitted changes: the agent there pulls"
      fi
    elif [ "$elsewhere" -eq 1 ]; then
      note "$name" "main is $behind behind and checked out in another worktree, not touched"
    elif g fetch -q . origin/main:main 2>/dev/null; then
      note "$name" "fast-forwarded $behind (main not checked out)"
    else
      note "$name" "main is $behind behind and would not fast-forward"
    fi
    continue
  fi

  # ahead: only the service's content commits (and merges of origin) are pushed by this script
  other=$(g log --no-merges --format=%s origin/main..main | grep -vc '^content: ')
  if [ "$name" = brain ]; then
    note "$name" "local main has $ahead commits not on origin: his, the producer never pushes there"
  elif [ "$other" -gt 0 ]; then
    note "$name" "local main has $other commits not on origin that are not content: take them to a PR"
  elif [ "$current" != main ] || [ "$clean" -eq 0 ]; then
    note "$name" "$ahead content commits on main to push, but main is not checked out clean"
  elif [ "$behind" -gt 0 ] && ! g merge -q --no-edit origin/main >/dev/null 2>&1; then
    g merge --abort 2>/dev/null
    note "$name" "content commits conflict with origin/main: merge by hand"
  elif timeout 60 git -C "$repo" push -q origin main 2>/dev/null; then
    merged=""; [ "$behind" -gt 0 ] && merged=", merged $behind from origin"
    note "$name" "pushed $ahead content commits$merged"
  else
    note "$name" "push of $ahead content commits failed"
  fi
done

if [ "${#notes[@]}" -eq 0 ]; then
  echo "mains: all level"
else
  echo "mains (local main vs origin/main):"
  printf '  %s\n' "${notes[@]}"
fi
