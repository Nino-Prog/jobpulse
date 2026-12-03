#!/usr/bin/env bash
# Copy the freshly built dashboard into the portfolio site repo and push it (GitHub Pages serves it).
set -euo pipefail
SRC="$HOME/apps/jobpulse/site"
SITE="$HOME/apps/portfolio-site"
mkdir -p "$SITE/jobpulse"
cp "$SRC/index.html" "$SRC/data.json" "$SITE/jobpulse/"
cd "$SITE"
git pull -q --rebase || true
git add jobpulse
if git diff --cached --quiet; then echo "no changes"; exit 0; fi
git commit -q -m "JobPulse snapshot $(date -u +%F)"
git push -q
echo "published"
