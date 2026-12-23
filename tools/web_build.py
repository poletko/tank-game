#!/usr/bin/env python3
"""Build the V3 browser version into web/tankarena/build/web.

Needs: pip install pygame==2.6.1 pygbag==0.9.3
Runs the normal pygbag build of tanks.py, then adds tools/web_display.js (canvas sizing) and
tools/web_sound.js (sound) and tools/web_music.js (music) to its page.
Stops with an error if the pygbag page no longer looks as expected, rather than producing a half-patched build.
"""
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP = ROOT / 'web' / 'tankarena'
TITLE = "Tank Arena V3 - auto-aim"
BUILD = "v3.0.7"      # shown by ?info=1, so it is clear which build a device is running

# pygbag's runtime looks for its packages on localhost:8000 when the page is opened as "localhost", which ends in a black
# page unless pygbag's own test server is running; 127.0.0.1 is the same computer without that special case
STYLE = """<script>if (location.hostname === 'localhost') location.hostname = '127.0.0.1'</script>
    <style>
        html, body { background: #000 !important; overflow: hidden; height: 100%; touch-action: none; }
        canvas.emscripten { touch-action: none; outline: none; }
        #infobox { pointer-events: none; }
    </style>
</head>"""


def patch(html, script):
    def swap(old, new):
        nonlocal html
        if html.count(old) != 1:
            sys.exit(f"pygbag page changed: expected exactly one {old!r}, found {html.count(old)}")
        html = html.replace(old, new)

    swap('user_canvas_managed : 0', 'user_canvas_managed : 1')
    swap('<meta name="viewport" content="height=device-height, initial-scale=1.0">', '')
    swap('<meta name="viewport" content="width=device-width, initial-scale=1.0">',
         '<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">')
    swap('</head>', STYLE)
    swap('</body>', f'<script>\n{script}</script>\n</body>')
    return html


def main():
    shutil.rmtree(APP, ignore_errors=True)
    APP.mkdir(parents=True)
    shutil.copy(ROOT / 'tanks.py', APP / 'main.py')
    subprocess.run([sys.executable, '-m', 'pygbag', '--build', '--title', TITLE, str(APP)], check=True)
    page = APP / 'build' / 'web' / 'index.html'
    shutil.copytree(ROOT / 'tools' / 'tunes', page.parent / 'tunes', dirs_exist_ok=True)
    script = ''.join((ROOT / 'tools' / name).read_text(encoding='utf-8') for name in ('web_sound.js', 'web_music.js', 'web_display.js')).replace('@BUILD@', BUILD)
    page.write_text(patch(page.read_text(encoding='utf-8'), script), encoding='utf-8')
    print(f"Built {page.parent}")


if __name__ == '__main__':
    main()
