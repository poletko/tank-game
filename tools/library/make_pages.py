#!/usr/bin/env python3
"""Write the main page and one page per game: make_pages.py OUT. A new version of a game is one more line in its list here."""
import sys
from pathlib import Path

BY = 'Original by Poletko'
KEYS = 'Play with a controller or keyboard. No touch controls.'
GAMES = [   # folder, name, text on the main page, note on its own page, versions: (folder, name, text)
    ('tank-arena', 'Tank Arena', 'Tank battles, monsters, bosses and races on one screen. 1-6 players.', '', [
        ('v4', 'V4 - modern graphics', 'Everything from V3 with sharp, modern graphics: new tanks, arena, monsters, bosses and race track.'),
        ('v3', 'V3 - auto-aim', 'Everything from V2, plus auto-aim at the nearest enemy and background music, including your own songs.'),
        ('v2', 'V2 - iPad/Mac Edition', 'Made for Safari on iPad and Mac: fits the screen, clean sound, your own keys, volume and other settings.'),
        ('original', BY, 'The original multiplayer tank battle game.')]),
    ('tromostovje', 'Tromostovje', 'Tanks on a real map of the centre of Ljubljana. 1-5 players.', '', [
        ('v4', 'V4 - big map', 'Everything from V3 on a map of your choice: 1 × 1, 3 × 3 or 8 × 8 km of Ljubljana. New race tracks, and a city map (Z) to jump to any place.'),
        ('v3', 'V3 - modern graphics', 'Everything from V2 with the look of Tank Arena V4: new tanks, zombies and monsters. Also your own player names.'),
        ('v2', 'V2 - auto-aim, touch and music', 'Everything from the original, plus auto-aim, touch controls, your own songs and keys, and settings.'),
        ('original', BY, 'Battle, races through the city, zombies and the defence of the castle. Needs a controller or keyboard.')]),
    ('ironclad-arena', 'Ironclad Arena', '3D tank battle on a split screen, also against the computer. 1-4 players.', KEYS, [
        ('original', BY, 'Choose players, computer tanks and graphics in the menu.')]),
    ('parna-proga', 'Parna proga', 'Drive a steam train together from Jesenice to Nova Gorica. 2 players.', KEYS, [
        ('original', BY, 'One drives the engine, the other shovels the coal.')]),
    ('izlet-v-hribe', 'Izlet v hribe', 'From Ljubljana to Triglav by train, horses, gondola and zeppelin. 2 players.', KEYS, [
        ('original', BY, 'Twelve stages, and three songs to sing into the microphone.')]),
    ('tapkaci', 'Tapkači', 'Lead a crowd of little wanderers home. Puzzles for 1-2 players.', KEYS, [
        ('original', BY, 'Puzzles by moonlight, with short maths breaks.')]),
    ('powder-panic', 'Powder Panic', 'Winter games: downhill, halfpipe and a snow brawl. 2 players.', KEYS, [
        ('original', BY, 'Three winter games on one screen.')]),
]
PAGE = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="/style.css">
<script src="/to-https.js"></script>
</head>
<body>
<main class="container">
{body}
  <p class="footer">Hosted on Raspberry Pi 4 · Kingston SSD</p>
</main>
</body>
</html>
'''


def card(name, text, link, button):
    return f'''  <section class="card">
    <h2>{name}</h2>
    <p>{text}</p>
    <a class="button" href="{link}">{button}</a>
  </section>'''


out = Path(sys.argv[1])
body = ['  <h1>🎮 GAME LIBRARY</h1>', '  <p class="subtitle">Raspberry Pi 4</p>', '  <div class="grid">']
body += [card(name, text, f'/{folder}/', 'Open') for folder, name, text, _, _ in GAMES] + ['  </div>']
(out / 'index.html').write_text(PAGE.format(title='Game Library', body='\n'.join(body)))
for folder, name, text, note, versions in GAMES:
    body = ['  <p class="back"><a href="/">← All games</a></p>', f'  <h1>{name.upper()}</h1>', f'  <p class="subtitle">{note or text}</p>']
    body += [card(n, t, f'/{folder}/{v}/', '▶ Start Game') for v, n, t in versions]
    (out / folder).mkdir(exist_ok=True)
    (out / folder / 'index.html').write_text(PAGE.format(title=name, body='\n'.join(body)))
