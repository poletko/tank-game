# Tank Arena: notes for editing

A local multiplayer top-down tank shooter for Linux, Windows and the browser in a single Python file using pygame. There are no asset files: graphics and sounds are generated in code at startup.

## This version
V4 "modern graphics" (branch `dev-v4`) = V3 with new graphics, realistic but clean, as the user chose. Rules are meant to stay the same as in V3.
- The game still thinks in units of a 1280 wide picture. `Pic`, `draw`, `transform` and `Font` in tanks.py draw them with `Q` = 2 pixels
  per unit; never call pygame.draw or pygame.transform directly in game code. `?sharp=0` gives Q = 1; `watch_speed` notes slow devices.
- `art/` is painted by `tools/make_art.py` (cairo, OpenCV; not needed to build or play). 
- Monsters, elves, bosses, presents and gibs come from `tools/make_figures.py`: exactly V3's simple flat shapes and faces in fresher colours with one dark outline. The user asked for that
  look; do not add details or change features. Trees, rider and race ground come from `tools/make_monsters.py` (DEPTH near 0).
  `hit_flash` lights a figure up when hit instead of painting it white.
- The desktop needs pygame-ce 2.5.7, the version the web engine has: `pip install pygame-ce==2.5.7 pygbag==0.9.3`.
- `?info=1` in a browser without a graphics card shows few fps; judge by "game" ms. Still in V3's look: Santa's game over portrait.

Older versions:
V3 "auto-aim" (branch `dev-v3`) and V2 "iPad/Mac Edition" (`dev-v2`) grew out of https://github.com/poletko/tank-game (`main`), which stays
as it was. V3 = V2 + auto-aim + music; changes to the rules go into both. `tools/make_site.sh` builds all that the Pi serves.
Raise `BUILD` in `tools/web_build.py` with every release, so `?info=1` tells which one a device runs. The GitHub workflows below
belong to the original.

## The site on the Pi
`/` lists all games, `/<game>/` lists the versions of one game, `/<game>/<version>/` is the game: `/tank-arena/v4/`, `/parna-proga/original/`.
`tools/library/make_pages.py` writes these pages. Tank Arena's versions find the engine and the songs at `../engine/` and `../music/`.
`tools/make_poletko.py` copies Poletko's six other games as `original`, unchanged except for local fonts and three.js. The user will want
modified versions of them too: add those beside `original` as `v2` and so on, never change `original`. Tromostovje V2 has its own
repository (a clone of `poletko/tanks2`, branch `v2`, notes in `README_V2.md`).

## Files
- `tanks.py`: the whole game.
- `run.sh` / `run.bat`: Linux / Windows launchers; they check that pygame is installed and pass args through (`--windowed`).
- `.github/workflows/windows.yml`: on every push to `main`, GitHub runs the smoke test on Windows, builds `TankArena.exe` with
  PyInstaller, runs `TankArena.exe --check` (`Game.self_check`: a few seconds of every mode), and replaces the
  `latest` release with it. If the build fails, the old release stays. Check the Actions tab after pushing.
- `.github/workflows/web.yml`: on every push to `main`, builds the browser version with pygbag (the game copied in as
  `main.py`) and deploys it to GitHub Pages: https://poletko.github.io/tank-game/
- `tests/smoke_test.py`: headless test that runs the game with fake players and random inputs.
- `README.md`: player-facing docs (controls, rules). Keep it in sync when controls or rules change.

## Running
    ./run.sh --windowed        # play
    python3 tests/smoke_test.py # headless check; must print "OK" (takes about 30 s)

Always run the smoke test after changes. For visual changes, also look at the screenshots it saves
(`--shots DIR` writes `lobby.png` and `game.png`).

## Layout of tanks.py (top to bottom)
1. **Constants:** screen 1280x720, 40 px tiles, 32x17 grid under a 40 px HUD bar. Tuning values:
   `TANK_SPEED`, `FIRE_COOLDOWN`, `START_AMMO`, `CRATE_AMMO`, `MAX_AMMO` (two HUD rows of 12), `CRATE_LIFE`, `CRATE_RESPAWN`, `WIN_SCORE`, `MAX_PLAYERS` (6).
   Race tuning is in the `RACE_*`, `TRACK_*`, `RAMP_*` constants.
   `PLAYER_COLORS` needs at least `MAX_PLAYERS` entries. `CORNER_SPAWNS` are used first, then `SIDE_SPAWNS`.
   `KB_MAPS` holds the two keyboard players' bindings.
2. **Helpers:** angle math, `add_glow` (additive light, cached per color and radius), `make_vignette`.
3. **`Sounds`:** procedural sound bank (`self.snd[name] = self.make(duration, fn(t), vol)`); play with `self.sounds.play(name)`.
4. **`Pad`:** one input device, read every frame by `poll()` into `move`, `aim`, `turret_rot`, `held`
   and `pressed` (edge-triggered). Kinds are `ctrl` (SDL GameController, the normal path for Xbox pads),
   `joy` (raw fallback using `JOY_LAYOUT`: `XPAD_LAYOUT` on desktop, `WEB_LAYOUT` in a browser, where pads always use the W3C standard layout and never go through `ctrl`), and `kb1`/`kb2`. Button names used by game logic:
   `fire`, `a`, `b`, `start`, `back`.
5. **Sprite builders:** drawn at 3x (`SS`) and smooth-scaled down for antialiasing. Always call
   `.convert()` or `.convert_alpha()` on finished surfaces, because unconverted surfaces made the game
   drop below 120 FPS.
6. **`Arena`:** grid (`EMPTY, BRICK, STEEL, WATER, BUSH`), symmetric random map `generate()` with a
   connectivity check, tank-vs-wall collision. Rendering layers:
   - `static`: floor, steel and baked shadows; rebuilt each round.
   - `ground`: a cache of `static` plus bricks and the vignette. Call `arena.brick_changed(c, r)` when one brick changes;
     it repaints just that tile. A whole rebuild (`arena.ground = None`) freezes a browser for a moment.
   - `decal()`: permanent marks (treads, scorch, wrecks). It paints into both `static` and `ground`.
   - Each frame: animated water, then (in `Game`) tanks, bullets, particles, then bushes on top.
7. **Entities:** `Player` (color, score, sprites, `pad_id`), `Tank`, `Bullet`.
8. **`Game`:**
   - **State machine:** `lobby → countdown → play → roundover → (new round | matchover → lobby)`,
     plus a `paused` flag.
   - **Update:** `update_tanks`, `update_bullets`, `update_crates` and `update_effects` each own their own concern.
   - **Effects lists:** `particles` (list-based: `[x, y, vx, vy, life, max_life, kind, size, (color)]`, where
     kind is `fire`, `smoke`, `spark` or `debris`), `rings`, `flashes`, `texts`, `wrecks`.
   - **Drawing:** `draw_world` (shaken by `self.shake`), then `draw_hud`, then `draw_overlay`; the lobby uses `draw_lobby`.
   - **Controller hot-plug:** handled in `run()` via `scan_pads()` and `remove_pad()`. In a match, a new
     pad pressing A takes over a player whose pad disconnected (`claim_orphans`).

## Co-op mode
- `Game.mode` is `'versus'`, `'coop'`, `'race'`, `'santa'` or `'builder'`. `HORDE_MODES` (coop, santa, builder) share the co-op rules; `SOLO_MODES` (santa, builder) have one tankless `solo_player`. It's cycled in the lobby by the Y button (the `'y'` pad button) or Tab (handled as a KEYDOWN event, because both keyboard pads would otherwise toggle it twice).
- Tuning lives in the `COOP_*`, `GHOUL_*`, `WAVE_BREAK` and `AMMO_DROP*` constants. The user specified these rules, so keep them unless asked: wave N spawns N ghouls; ghouls take 5 hits, regenerate 1 hit per 10 s, slow to 50% for 3 s per hit, move at 60% of tank speed and chase the closest tank.
- `Ghoul` is the entity. The logic is in `update_waves` → `start_wave` / `spawn_ghoul`, then `update_ghouls`, `hit_ghoul`, `kill_ghoul` and `update_pickups`.
- Pathing: `compute_flow` is a Dijkstra distance field from all live tanks (bricks cost 6, steel and water are blocked), recomputed every 0.25 s. Walkers step to the downhill neighbour tile (`ghoul_step_target`) and claw bricks in the way. Ghosts ignore walls and are drawn above bushes.
- In co-op, bullets skip tanks entirely (no friendly fire) and don't cancel each other. The `coopover` state shows the results.

### Bosses
- `Boss` objects live in `self.bosses`. `start_wave` sets `boss_pending` every `BOSS_EVERY` (3) waves, in `BOSS_KINDS`
  order (knight, spider, snake, witch, then round again with `BOSS_HP_GROWTH`). `update_waves` spawns it first, and
  a wave is only cleared once ghouls and bosses are gone. Every cleared wave restores all live tanks to full HP.
- The user asked for these rules: bosses are slightly bigger (`BOSS_R`) and faster (`BOSS_SPEED`) than ghouls, and
  their ranged attacks are **never diagonal**. `boss_aim` only fires along a row or column at a tank within
  `BOSS_ALIGN` of it, and `BossShot`s move along exactly one axis. There's a `BOSS_WINDUP` with a dashed line first.
- Knight: the sword flies out and back on the same line (`shot.back`); `boss.armed` blocks throwing until it returns.
  Spider: `self.webs` maps tiles to time left; tanks on a web move at `WEB_SLOW`, and web balls set `Tank.stuck`.
  Snake: `trail` keeps head positions every `SNAKE_TRAIL_STEP` px; `segs` (head first) are solid for tanks and
  count for bullets, `targets()` and blasts (deduplicated per boss). Witch (flying, like Santa: `FLYING_BOSSES`): flies like a ghost, lines up via
  `witch_target`, and her cats arc over walls and go off through `explode(x, y, r, None)`, which hurts tanks.
- Losing with a boss alive (or pending) sets `self.taunt` = `make_taunt_screen(kind)`: an opaque full-screen portrait
  (`make_boss_sprites(kind, 9)`) with a random line from `BOSS_TAUNTS`, drawn instead of the world in `coopover`.

## Santa mode
- `mode == 'santa'` reuses the co-op machinery (tank HP, no friendly fire, `targets()`, crates, packets, `coopover`).
  `start_match` picks `self.solo_player` with `pick_solo` (players take turns); that player has no tank. Needs
  2+ players (`update_lobby` refuses to start otherwise).
- The user asked for these rules: Santa is player-controlled, flies like the witch, throws exploding gifts and
  laughs. Each time the tanks beat him he returns with `SANTA_HELPERS` (5) more elves, until he wins (all tanks
  destroyed). The game over screen shows a laughing, classic red-and-white Santa (`make_santa_portrait`).
- Santa is a `Boss` of kind `'santa'` in `self.bosses` and `self.santa`, so bullets, specials and the health bar
  work as for bosses. `update_bosses` doesn't run in this mode; `update_santa` moves him from his pad. Fire is
  hold-to-aim like the mortar (`Boss.throw` grows by `SANTA_AIM_SPEED`), and release calls `santa_throw`. Gifts are
  `BossShot('gift')`, lobbed like the witch's cats and going off through `explode(..., None)`. Unlike AI bosses, his
  throws can be diagonal.
- Rounds: `update_santa_round` / `start_santa_round` use `wave`, `wave_break` and `wave_to_spawn` as in co-op.
  `kill_boss` on Santa calls `santa_beaten` (elves and gifts vanish, tanks repaired). Every tank killed in this mode
  counts for `solo_player.kills` and makes him laugh (`santa_laugh`, rate-limited by `SANTA_LAUGH_GAP`).
- Elves are `Ghoul`s with kinds from `ELF_KINDS`, drawn in `make_ghoul_sprites` (smaller, `N = 28`); hits and speed
  come from `ELF_STATS` through `Ghoul.max_hp` and `Ghoul.speed`.

## Builder mode
- `mode == 'builder'` (NAGAJIVEC on screen) is co-op waves (`update_waves`/`start_wave`) with a tankless `solo_player`
  (picked with `pick_solo`, like Santa). The user asked for these rules: waves keep growing
  (`BUILDER_WAVE_START` + `BUILDER_WAVE_GROWTH` per wave, no bosses), and the solo player lays brick walls but
  never within `BUILDER_MIN_DIST` of a tank. Bricks come one per `BUILDER_PLACE_CD` (2 s) and crumble after
  `BUILDER_BRICK_LIFE` (30 s).
- `update_builder` moves `self.cursor` from the pad, and holding fire calls `build` when `can_build` allows it (an empty
  interior tile with no tank within `BUILDER_MIN_DIST` and no ghoul, crate, packet or pickup on it) and
  `place_cd` has run out. `build` sets the grid and `brick_hp`, clears `arena.ground` and `flow`, and records the
  brick in `self.built` (tile to seconds left). At zero, `crumble` removes it, unless the tile is no longer a brick. `draw_builder_cursor` and `draw_builder_hud` draw it.

## Special weapons
- `Tank.special` is `'rocket'`, `'mortar'` or `'tesla'`. `special_recharge` is 0 for co-op packets (one shot, then
  the special is cleared) and `SPECIAL_RECHARGE` (7 s) for the versus catch-up weapon. `special_charge` counts down
  to ready. The user asked for these rules: co-op packets keep appearing (one at a time, `SPECIAL_PACKET_DELAY`
  apart) while any live tank has no special (`update_packet`); in versus, the lowest-score players get a random rechargeable special in `new_round`, but
  only once someone is ahead.
- Input: the `'fire2'` pad button (LT/LB/X, keyboard F and `/`) goes to `special_input`. The mortar is
  hold-to-aim (`Tank.mortar_aim` grows by `MORTAR_AIM_SPEED`) and fires on release.
- `targets(owner)` lists what specials hurt: ghouls in co-op, enemy tanks in versus (never the shooter or allies).
  Rockets and mortars are `Missile`s in `self.missiles` and end in `explode()` (2 damage in the radius, and bricks).
  `tesla()` floods outward through touching targets; bolts live in `self.zaps`.

## Race mode
- `mode == 'race'` swaps the arena for a `Track` (built lazily in `new_race`): a closed Catmull-Rom loop resampled
  every `TRACK_STEP` px into `pts`/`ang`/`nx`/`ny`, rotated so index 0 is the start line on the straightest stretch.
  `valid()` rejects loops that leave the screen, have corners tighter than ~50 px radius, or come within
  `TRACK_W + 34` of themselves. `render()` bakes grass, curbs, asphalt, grid, ramps and tree shadows into
  `track.surface`; `track.decal()` paints skid marks, blood and limbs onto it. `track.mask` answers `onroad()`.
- Tracks come from `outline_track`: `blob_outline` grows a random hole-free blob of cells on a 6-8 x 3-4 grid and
  returns its outline corners, which go onto uneven grid lines, and `fillet_loop` rounds every corner into an exact
  arc (as wide as the legs allow). Arcs need many points, or resampling sees kinks and `valid()` rejects the curve.
  About 1 in 5 tries pass `valid()`. A track without room for a ramp is regenerated.
- Physics live in `update_race_tanks`: velocity `vx, vy` split into forward and sideways parts in the heading frame.
  Sideways decays at `RACE_GRIP` (times `RACE_DRIFT_GRIP` when turning hard at speed), and that lag is the drift.
- Pseudo-3D: `Tank.z`/`vz` are height. Anything at height z is drawn `z` px higher on screen, with its shadow left
  at ground level. Ramps (`(x, y, cos, sin, index)`) set z while a tank drives up them; leaving the lip sets
  `vz = forward speed * RAMP_KICK`. Ramps are drawn as wedges with that same projection (`Track.draw_ramp`).
- Progress: `Tank.seg` comes from a local search around the previous index (`Track.nearest`), so shortcuts gain
  nothing. `Tank.dist` accumulates the wrapped index deltas; `dist // n` is laps done. Far off track for
  `RACE_LOST_TIME` puts the tank back at `seg`.
- Shells inherit the tank's velocity, never damage, and call `bump_tank`. Spectators are `Ghoul` objects in
  `self.spectators` (static, shadows baked into the track). `kill_spectator` paints `make_blood_splat` and launches
  `self.gibs` (limbs from `make_gib_sprites`) that become decals when they land.
- `self.rider` (`Rider`) rides the centerline at `RIDER_SPEED` with a wandering lane offset (`update_rider`). A tank
  within `RIDER_REACH` behind him, close to his line, gets lashed: speed cut, spun, popped up. One shell kills him
  (`kill_rider`); he comes back at the same spot after `RIDER_RESPAWN`. Race shells are unlimited (`fire` skips ammo).
- Race tanks draw from `Player.race_sprite` (pre-rotated in 5 degree steps). Rotating them live each frame dropped
  the race below 120 FPS. They're only rotated live while airborne, because of the scaling.

## Math break
- `quiz_clock` counts seconds in `countdown`/`play`. Once it passes `settings.math_every` minutes (default 3), `update()` opens a
  `Quiz` at the next `at_break()`: lobby, roundover, matchover, coopover, or an empty co-op wave break (only with
  players). While `self.quiz` is set, `update()` only runs `update_quiz`, so the game is frozen. The user asked for
  this: keep it mandatory and never open it mid-action.
- The user asked for this: 2nd grade level, adding and subtracting within `QUIZ_MAX` (30) plus word problems of the
  same difficulty, and **every player gets their own question**. `Quiz.slots` holds one `QuizSlot` per player (own
  question, digits, cursor, tries, `msg`), driven only by that player's pad; `QUIZ_QUESTIONS` (3) each. The break
  ends when every slot is finished; `quiz_slots()` skips players whose pad is gone. Keyboard digits (KEYDOWN in
  `run()`) go to `quiz_keyboard_slot()`, the first unfinished kb player.
- `make_question()` returns `(text, answer, unit)`; word problems (`make_word_problem`) use `count()` for the
  Slovenian dual/plural (1 bonbon, 2 bonbona, 3 bonbone, 5 bonbonov) with `QUIZ_NOUNS` in the accusative, and
  present tense so verbs don't depend on gender. The smoke test checks 5000 questions: all numbers within 30 and
  the text fits the narrowest card. Cards are laid out by `quiz_cards()` (up to 3 x 2).

## Browser version (pygbag)
- pygbag runs CPython and pygame-ce compiled to WebAssembly. `WEB` (`sys.platform == 'emscripten'`) gates the few
  differences: no fullscreen at start, no quit or F11 handling (the browser owns those), no frame limit in
  `clock.tick` (the browser paces frames), and `Arena.sway = False`.
- `run()` and `main()` are async: the browser only gets to show a frame at `await asyncio.sleep(0)`. Never add a
  blocking loop that runs across frames.
- Speed in the browser, measured: plain Python is about 3x slower than desktop, opaque blits about the same, but
  **alpha blits are 10-20x slower** (a full-screen alpha blit is ~60 ms, a full-screen `fill` ~4 ms). So: no
  full-screen alpha layers (`dim()` uses a `BLEND_RGB_MULT` fill), no full-screen fill under a world that covers
  the screen, static screens are cached as opaque surfaces (`lobby_cache`), sprites are pre-rotated
  (`Player.rotated`), and without sway, bushes are baked into `arena.ground`; `cover_bushes` puts a see-through copy (`BUSH_COVER`) over moving things.
  Frame draw time in headless Chrome: versus ~7 ms, co-op ~10 ms, race ~12 ms. Keep it under ~12 ms.
- To test locally: `pip install pygbag`, copy `tanks.py` to `somedir/main.py`, run `python -m pygbag somedir`
  and open http://localhost:8000. Python output goes to the page's built-in terminal, not the JS console.

## V2 web page (tools/)
- `python tools/web_build.py` builds the V2 browser version and adds two scripts to pygbag's page. `web_display.js` fits
  the picture without distortion (pygbag can measure its 1x1 placeholder) and reports a failed start; `?info=1` shows
  sizes, frame rate and sound state. `web_sound.js` plays sounds with Web Audio: pygame's mixer goes through a
  ScriptProcessorNode on the game's thread and crackles in Safari. `Sounds` uses it when the page has it, else the mixer.

- The arena is 17, 19 or 21 rows high (`pick_rows`, once at startup; the window decides in a browser, 17 on the
  desktop). `H` and `ROWS` follow from it, and menus add `OY` to positions laid out for a height of 720. Run the smoke
  test with `--rows=17`, `--rows=19` and `--rows=21`. In a browser `?rows=19` forces a height.
- `Settings` (both keyboard players' keys, volume, mute, math break) is the only owner of those values; it is saved as versioned JSON
  in `localStorage['tankarena.v3.settings']`, or `~/.tankarena_v3.json` on the desktop. `apply_keys()` copies the keys into
  `KB_MAPS`. Player 1 may take any of Player 2's keys; Player 2 then gets the key Player 1 gave up. Only `main()` loads and saves, so tests use the defaults. Enter always starts and pauses.
- `SettingsMenu` is drawn by the game: the runtime takes every key press on the page, so HTML fields get none. In a browser
  its clicks come from `tankPointerTake` in `web_display.js`; pygame's mouse positions are wrong when the canvas is scaled.
- iPad keyboards: `web_display.js` completes arrow-key events that arrive without `code` or without a press (Logitech
  keyboard, up and down). `?info=1` shows the last key.
- With the page's sound player, `main()` never opens pygame's mixer; opening and closing it caused a popup on the iPad.
- V3 auto-aim: `turn_turret` (the player's own aiming wins for `AUTO_AIM_MANUAL` s) and `pick_target` (nearest enemy, clear
  shots first; in versus, bushes hide). Switched in the settings for all tanks; the smoke test turns it off for its aimed runs.
- V3 music: `tools/web_music.js` plays the files in `/music/` beside the game folder (names starting with lobby, battle or race
  only there), else `tools/tunes/*.mp3`. `Game.wanted_music` decides what fits the moment. It must stop when the page isn't
  drawn, and never compute sound on the device: rendering tunes there halved the frame rate. The desktop version has no music.
- V3 touch controls: `tools/web_touch.js` draws the stick, fire (dragging it aims), special weapon, pause and the number keys, and only
  after a finger was used. `Game.wanted_touch` tells it what to offer, `read_touch` feeds `Pad('touch')`; menu buttons for a finger are
  `touch_buttons`. One touch player per device. In Chrome's test protocol `touchEnd` lists the lifted fingers, not the remaining ones.
- Full screen in a browser: the game draws the button (`full_button`) and tells the page its place; `web_display.js` answers the
  click or touch itself, since browsers refuse a request that comes later. Hidden in a home-screen app, which is full screen.
- Slow frames: `advance()` splits a long frame into several `update()` calls, so the game never runs in slow motion; key presses
  count in the first one only. Never do anything slow in a `keydown` listener without checking `e.repeat`.

## Conventions
- Keep it a single file with no dependencies beyond pygame and no external assets.
- All on-screen text is in Slovenian (the user asked for it). Keep new text Slovenian, and check it fits: it's
  often longer than the English. Code, comments and docs stay in English.
- Match the existing style: plain classes, short comments only where something is non-obvious.
- Must work on Linux, Windows and in the browser: no shell calls, OS paths, threads, files or platform-specific APIs. Controller support relies on SDL's GameController
  mappings, so test new input features against `ctrl` pads first.
- Performance budget: 120 FPS. Avoid per-frame full-screen alpha blits and per-tile alpha blits;
  bake them into cached layers instead. Measure with the smoke test's FPS line.

## Hosting
- Hosting: the engine is served from `/engine/` (made by `tools/get_engine.py`), not from the internet. `tools/pi/` sets up https on the
  Pi: Safari 27 runs plain http pages without its fast compiler, about ten times slower. 127.0.0.1 is exempt, so test at the real address.
- The outermost tiles are half outside the picture: walls half a tile thick, as the user wanted. Tile (0, 0) begins at (GX, GY), so use
  `tile_center`, `Arena.tile` or GX/GY and never c * T alone. ROWS is one more than the tiles that fit (SHOWN).

## Controller buttons
`tools/web_pads.js` lets only the buttons through that the player gave to something (Nastavitve, Gumbi kontrolerja) and puts them on the numbers of
`WEB_LAYOUT`; `tools/pads.js` is the same file as Tromostovje's `src/pads.js`. Texts name buttons with `pad_name()`. The choice (`tankarena.pad`) is shared by V2, V3, V4.
