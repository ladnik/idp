#!/bin/bash

cd "$(dirname "$(realpath "$0")")"

# Update with figures from analysis dir
rsync -a --delete --exclude='.git' --exclude='replays/' --exclude='old/' --include='*/' --include='*.png' --exclude='*' ../idp/analysis/ ./

# Put everything into a README
{
    printf "# Figures (%s)\n\n" "$(date -I)"
    for f in */*.png; do printf "### %s\n![](%s)\n\n" "$f" "$f"; done
} > README.md

# Create new orphan commit to overwrite the previous one (don't keep outdated blobs)
git checkout --orphan update
git add --all
git commit -m "Sync figures $(date -I)" --no-verify
git branch --move --force update figures
git push --force origin figures