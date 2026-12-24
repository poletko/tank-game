#!/usr/bin/env python3
"""Copy Poletko's web games into one folder that needs no internet: make_poletko.py REPOS NODE_MODULES OUT
REPOS holds clones of github.com/poletko/{tanks2,tank3d,train,train2,lemmings,ski-or-die}. NODE_MODULES comes from
npm i three@0.160.0 @fontsource/{fredoka,rye,caveat-brush,mystery-quest,eater,luckiest-guy,black-ops-one,rajdhani}
The games themselves are not changed: only the addresses of fonts and three.js point to local copies."""
import re, shutil, subprocess, sys
from pathlib import Path
repos, mods, out = map(Path, sys.argv[1:4])
GAMES = ['tanks2', 'tank3d', 'train', 'train2', 'lemmings', 'ski-or-die']
KEEP = ('index.html', 'js/', 'src/', 'data/', 'vendor/', 'README.md')
shutil.rmtree(out, ignore_errors=True); (out / 'fonts').mkdir(parents=True)
def font(family, weights):
    slug = family.lower().replace(' ', '-'); src = mods / '@fontsource' / slug; css = ''
    for w in weights:
        for block in re.findall(r'(?:/\*.*?\*/\s*)?@font-face\s*{.*?}', (src / f'{w}.css').read_text(), re.S):
            m = re.search(r'files/([\w-]+-latin(?:-ext)?-\d+-normal\.woff2)', block)
            if not m: continue
            shutil.copy(src / 'files' / m[1], out / 'fonts' / m[1])
            css += re.sub(r'src:.*?;', f"src: url(fonts/{m[1]}) format('woff2');", block, flags=re.S) + '\n'
    assert css, family
    return css
for g in GAMES:
    r = repos / g
    for f in subprocess.check_output(['git', '-C', r, 'ls-files'], text=True).split('\n'):
        if f and f.startswith(KEEP):
            t = out / g / f; t.parent.mkdir(parents=True, exist_ok=True); shutil.copy(r / f, t)
    page = out / g / 'index.html'; s = page.read_text()
    m = re.search(r'<link href="https://fonts\.googleapis\.com/css2\?([^"]+)" rel="stylesheet">', s)
    if m:
        css = ''
        for fam in re.findall(r'family=([^&]+)', m[1]):
            name, _, w = fam.partition(':wght@'); css += font(name.replace('+', ' '), w.split(';') if w else ['400'])
        (out / f'{g}.css').write_text(css)
        s = s.replace(m[0], f'<link href="../{g}.css" rel="stylesheet">')
        s = re.sub(r'\s*<link rel="preconnect"[^>]*>', '', s)
    if g == 'tank3d':
        cdn = 'https://cdn.jsdelivr.net/npm/three@0.160.0/'
        three = mods / 'three'; todo = ['build/three.module.js']; seen = set()
        todo += ['examples/jsm/' + a for a in re.findall(r"from 'three/addons/([^']+)'", s)]
        while todo:
            f = todo.pop()
            if f in seen: continue
            seen.add(f); t = out / g / 'three' / f; t.parent.mkdir(parents=True, exist_ok=True); shutil.copy(three / f, t)
            for rel in re.findall(r"from '(\.[^']+)'", (three / f).read_text()):
                todo.append(str((three / f).parent.joinpath(rel).resolve().relative_to(three.resolve())))
        shutil.copy(three / 'LICENSE', out / g / 'three')
        assert cdn in s; s = s.replace(cdn, './three/')
    page.write_text(s)
    left = re.findall(r'(?:src|href)="https?://[^"]+|"https?://(?!www\.w3)[^"]+', s); print(g, 'outside addresses left:', left)
