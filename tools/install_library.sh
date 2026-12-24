#!/bin/bash
# Runs on the Pi, started by the command from the chat: sorts the site into one folder per game. Can be run again.
# Nothing is deleted: everything that is replaced goes to _old/<time>.
set -euo pipefail
NEW=$(cd "$(dirname "$0")" && pwd); WEB=$(dirname "$NEW"); OLD=$WEB/_old/$(date +%Y%m%d-%H%M%S)
cd "$NEW"; sha256sum -c --quiet SHA256SUMS         # nothing is changed if the copy is damaged
cd "$WEB"
for d in v2 v3 original engine music; do
    if [ -d "$d" ] && [ -e "tank-arena/$d" ]; then echo "Both $d and tank-arena/$d exist. Nothing changed, please send me this line."; exit 1; fi
    if [ ! -d "$d" ] && [ ! -d "tank-arena/$d" ] && [ "$d" != music ]; then echo "$d is missing. Nothing changed, please send me this line."; exit 1; fi
done
mkdir -p "$OLD" tank-arena
aside() { if [ -e "$1" ]; then mkdir -p "$OLD/$(dirname "$1")"; mv "$1" "$OLD/$1"; fi; }
for d in v2 v3 original engine music; do        # moved, not copied: your songs go along
    if [ -d "$d" ]; then mv "$d" tank-arena/; fi
done
for d in v4 v41 poletko index.html style.css to-https.js; do aside "$d"; done
aside tank-arena/v4; aside tank-arena/index.html
mv "$NEW/tank-arena/v4" "$NEW/tank-arena/index.html" tank-arena/
for g in tromostovje ironclad-arena parna-proga izlet-v-hribe tapkaci powder-panic; do
    mkdir -p "$g"; aside "$g/original"; aside "$g/index.html"; mv "$NEW/$g/original" "$NEW/$g/index.html" "$g/"
done
mkdir -p setup; cp "$NEW"/setup/* setup/ || echo "(setup folder not updated, not important)"
mv "$NEW/style.css" "$NEW/to-https.js" "$NEW/index.html" .
mv "$NEW" "$OLD/package"
ls; echo; ls tank-arena; echo INSTALLED
