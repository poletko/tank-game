#!/usr/bin/env python3
"""Build the V4 browser version into web/tankarena/build/web.

Needs: pip install pygame==2.6.1 pygbag==0.9.3
Runs the normal pygbag build of tanks.py, then adds tools/web_display.js (canvas sizing) and
tools/web_sound.js (sound), tools/web_music.js (music) and tools/web_touch.js (touch controls) to its page.
Stops with an error if the pygbag page no longer looks as expected, rather than producing a half-patched build.
"""
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
APP = ROOT / 'web' / 'tankarena'
TITLE = "Tank Arena V4"
BUILD = "v4.1.3"      # shown by ?info=1, so it is clear which build a device is running

# pygbag's runtime looks for its packages on localhost:8000 when the page is opened as "localhost", which ends in a black
# page unless pygbag's own test server is running; 127.0.0.1 is the same computer without that special case
# The engine (Python and pygame for the browser) is served from ../engine/, fetched once by tools/get_engine.py, so the game
# starts without internet. Python's side of it asks for its packages at the full internet address; those requests are turned.
CDN = 'https://pygame-web.github.io/cdn/'
STYLE = """<script>
        if (location.hostname === 'localhost') location.hostname = '127.0.0.1';
        (() => {
            const far = 'https://pygame-web.github.io/cdn/', near = new URL('../engine/', location.href).href;
            const turn = url => String(url).startsWith(far) ? near + String(url).slice(far.length) : url;
            const get = window.fetch, open = XMLHttpRequest.prototype.open;
            window.fetch = (what, ...rest) => get.call(window, what instanceof Request ? what : turn(what), ...rest);
            XMLHttpRequest.prototype.open = function (how, url, ...rest) { return open.call(this, how, turn(url), ...rest); };
        })();
    </script>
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
    swap(f'<script src="{CDN}0.9.3//browserfs.min.js"></script>', '')      # not there any more, and not needed
    swap(f'cdn : "{CDN}0.9.3/"', "cdn : new URL('../engine/0.9.3/', location.href).href")
    swap(f'src="{CDN}0.9.3/pythons.js"', 'src="../engine/0.9.3/pythons.js"')
    swap(f'src="{CDN}0.9.3/empty.html"', 'src="../engine/0.9.3/empty.html"')
    swap('</head>', STYLE)
    swap('</body>', f'<script>\n{script}</script>\n</body>')
    return html


def main():
    shutil.rmtree(APP, ignore_errors=True)
    APP.mkdir(parents=True)
    shutil.copy(ROOT / 'tanks.py', APP / 'main.py')
    shutil.copytree(ROOT / 'art', APP / 'art', dirs_exist_ok=True)
    # pygbag's page template and icon, kept here so that building needs no internet (pygbag names them by the md5 of their address)
    shutil.copytree(ROOT / 'tools' / 'pygbag_cache', APP / 'build' / 'web-cache')
    shutil.move(APP / 'build' / 'web-cache' / 'version.txt', APP / 'build' / 'version.txt')
    (APP / 'build' / 'web').mkdir()
    subprocess.run([sys.executable, '-m', 'pygbag', '--build', '--title', TITLE, str(APP)], check=True)
    page = APP / 'build' / 'web' / 'index.html'
    shutil.copytree(ROOT / 'tools' / 'tunes', page.parent / 'tunes', dirs_exist_ok=True)
    script = ''.join((ROOT / 'tools' / name).read_text(encoding='utf-8') for name in ('pads.js', 'web_pads.js', 'web_sound.js', 'web_music.js', 'web_display.js', 'web_touch.js')).replace('@BUILD@', BUILD)
    page.write_text(patch(page.read_text(encoding='utf-8'), script), encoding='utf-8')
    print(f"Built {page.parent}")


if __name__ == '__main__':
    main()
