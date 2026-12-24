#!/bin/bash
# Builds everything the Pi serves into OUT:  tools/make_site.sh OUT [ENGINE_FOLDER]
# V2, V3 and V4 are built from the branches dev-v2, dev-v3 and dev-v4, so commit first. PYTHON=... chooses the Python that has pygbag.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=${1:?where to?}; ENGINE=${2:-}; PYTHON=${PYTHON:-python3}
mkdir -p "$OUT/tank-arena"; SITE=$(cd "$OUT" && pwd); OUT=$SITE/tank-arena      # versions, engine and music stay side by side
sums() { if command -v sha256sum >/dev/null; then sha256sum "$@"; else shasum -a 256 "$@"; fi; }     # Linux, Mac
seal() { (cd "$1" && rm -f SHA256SUMS && find . -type f | sort | while read -r f; do sums "$f"; done > /tmp/sums.$$ && mv /tmp/sums.$$ SHA256SUMS); }
for v in v2 v3 v4; do
    git worktree prune; T=$(mktemp -d); git worktree add -q --detach "$T/w" "dev-$v"
    "$PYTHON" "$T/w/tools/web_build.py" > "$T/log" 2>&1 || { cat "$T/log"; exit 1; }
    rm -rf "${OUT:?}/$v"; cp -R "$T/w/web/tankarena/build/web" "$OUT/$v"; seal "$OUT/$v"
    git worktree remove --force "$T/w"; rm -rf "$T"
    echo "$v: $(grep -o "$v\.[0-9.]*[0-9]" "$OUT/$v/index.html" | head -1)"
done
if [ ! -d "$OUT/engine" ]; then
    if [ -n "$ENGINE" ]; then cp -R "$ENGINE" "$OUT/engine"; else "$PYTHON" tools/get_engine.py "$OUT/engine"; fi
    seal "$OUT/engine"
fi
rm -rf "$SITE/setup"; cp -R tools/pi "$SITE/setup"
cp tools/library/*.css tools/library/*.js "$SITE/"; python3 tools/library/make_pages.py "$SITE"
echo "Done: $SITE (Poletko's other games: tools/make_poletko.py)"
