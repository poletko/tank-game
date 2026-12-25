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
    ('tromostovje', 'Tromostovje', 'Tanks on a real map, of Ljubljana, Piran or Želiv (CZ). 1-5 players.', '', [
        ('v3', 'V3 - Ljubljana and Želiv (CZ)', 'Everything from V2 with modern graphics, on two real maps. Switch between them on the start screen, with K or L3. Ljubljana: 1 × 1, 3 × 3 or 8 × 8 km, with the castle to defend and races through the city. Želiv and its surroundings: 1.6 × 1.6, 3 × 3, 8 × 7 or 19.5 × 12.3 km, up to Humpolec, Hojanovice and Vystrkov, with the monastery to defend and races across the fields. New race tracks, a full map (Z), your own controller buttons, names and tank sounds.'),
        ('v2', 'V2 - auto-aim, touch and music', 'Everything from the original, plus auto-aim, touch controls, your own songs and keys, and settings.'),
        ('piran', 'Piran by Poletko', 'The newest version by Poletko: Ljubljana and Piran, snow, a mechanic for your tank, jumps through burning rings, castle towers and an English quiz. Needs a controller or keyboard.'),
        ('original', BY, 'Battle, races through the city, zombies and the defence of the castle. Needs a controller or keyboard.')]),
    ('ironclad-arena', 'Ironclad Arena', '3D tank battle on a split screen, also against the computer. 1-4 players.', '', [
        ('v4', 'V4 - 10 km map, villages and weather', 'Everything from V3 on maps up to 10 × 10 km with roads and bridges: take the villages, choose your tank, two kinds of shells, mines, smoke and air strikes, rain, fog and night.'),
        ('v3', 'V3 - maps, teams and waves', 'Everything from V2, plus maps up to 3 km, winter, desert and evening maps, teams, waves of enemies with bosses, three levels of computer tanks, and tanks with more detail and visible damage.'),
        ('v2', 'V2 - new look, touch and music', 'New light, trees, ground and water, a view from behind the tank, touch controls, your own controller buttons and your songs.'),
        ('original', BY, 'Choose players, computer tanks and graphics in the menu. Needs a controller or keyboard.')]),
    ('parna-proga', 'Parna proga', 'Drive a steam train together from Jesenice to Nova Gorica. 2 players.', '', [
        ('v2', 'V2 - saved ride, touch and own buttons', 'The ride is saved at every station, so a crash no longer costs the whole trip. Touch for both players on one iPad, your own controller buttons and keys, a sharp picture, easier or no maths, your own songs and best scores.'),
        ('original', BY, 'One drives the engine, the other shovels the coal. Needs controllers or a keyboard.')]),
    ('izlet-v-hribe', 'Izlet v hribe', 'From Ljubljana to Triglav by train, horses, gondola and zeppelin. 2 players.', KEYS, [
        ('v2', 'V2 - turnouts repaired', 'The original with working turnouts in Radovljica and Jesenice: they cannot be switched under a train, an engine stops before a wrong one, and the track plan shows the real way.'),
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
