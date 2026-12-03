#!/usr/bin/env bash
set -euo pipefail
output="$RUNNER_TEMP/sun-assets"
case "$1" in
  prepare)
    git fetch --quiet --no-tags --depth=1 origin refs/heads/sun-assets
    git worktree add --quiet --detach "$output" FETCH_HEAD
    # Reuse previously fetched official icons while keeping tracked source artwork authoritative.
    for folder in art/logos art/skill-icons; do
      for icon in "$output/$folder/"*.svg; do
        if [[ -f "$icon" && ! -e "$folder/${icon##*/}" ]]; then
          cp "$icon" "$folder/"
        fi
      done
    done
    ;;
  data|hero)
    if [[ "$1" == data ]]; then
      for folder in art/logos art/skill-icons; do
        for icon in "$folder/"*.svg; do
          if [[ -f "$icon" ]] && ! cmp -s "$icon" "$output/$icon"; then
            cp "$icon" "$output/$icon"
          fi
        done
      done
    fi
    git -C "$output" add -- assets data README.md preview/index.html art/logos art/skill-icons
    if git -C "$output" diff --cached --quiet; then
      echo "No $1 changes to publish."
      exit 0
    fi
    git -C "$output" -c user.name='github-actions[bot]' \
      -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
      commit -m "Refresh SUN profile $1"
    git -C "$output" push origin HEAD:refs/heads/sun-assets
    ;;
  *) exit 2 ;;
esac
