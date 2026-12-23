#!/usr/bin/env python3
"""Fetch the browser engine (pygbag 0.9.3 runtime and pygame-ce) into the folder given, to be served as /engine/ beside the games."""
import pathlib
import sys
import urllib.request

CDN = 'https://pygame-web.github.io/cdn/'
FILES = """0.9.3/pythons.js 0.9.3/empty.html 0.9.3/empty.ogg 0.9.3/cpythonrc.py 0.9.3/cpython312/main.js 0.9.3/cpython312/main.data
0.9.3/cpython312/main.wasm vtx.js vt/xterm.css vt/xterm.js vt/xterm-addon-image.js index-0.9.3-cp312.json
cp312/pygame_ce-2.5.7-cp312-cp312-wasm32_bi_emscripten.whl""".split()

if __name__ == '__main__':
    for name in FILES:
        file = pathlib.Path(sys.argv[1]) / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(urllib.request.urlopen(CDN + name).read())
        print(f"{file.stat().st_size:>9}  {name}")
