#!/usr/bin/env python3
"""Headless smoke test: 6 fake players, many random rounds. Prints OK on success.

Usage: python3 tests/smoke_test.py [--shots DIR] [--rows=17|19|21]
"""
import os
import random
import re
import sys
import time

# Slovenian names (RDEČI) in the output; the Windows console is cp1252
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import pygame  # noqa: E402
import tanks   # noqa: E402

shots = sys.argv[sys.argv.index("--shots") + 1] if "--shots" in sys.argv else None
pygame.mixer.pre_init(22050, -16, 2, 512)
pygame.init()
if tanks.sdl_ctrl:
    tanks.sdl_ctrl.init()
random.seed(1)

g = tanks.Game(False)
g.settings.auto_aim = False   # tests aim by hand; auto-aim is tested on its own at the end
g.quiz_clock = -1e9   # keep the math break out of the gameplay runs; it's tested at the end
fake = [f"fake{i}" for i in range(tanks.MAX_PLAYERS)]
for pid in fake:
    g.pads[pid] = tanks.Pad(pid, "kb1")
g.players = [tanks.Player(i, pid) for i, pid in enumerate(fake)]
g.draw()
if shots:
    pygame.image.save(g.screen.s, os.path.join(shots, "lobby.png"))

# spawns must be clear of walls and of each other on every map
for _ in range(30):
    g.new_round()
    pos = set()
    for p in g.players:
        t = p.tank
        assert g.arena.collide_circle(t.x, t.y, tanks.TANK_R) == (t.x, t.y), "tank spawned inside a wall"
        pos.add((round(t.x), round(t.y)))
    assert len(pos) == len(g.players), "two tanks share a spawn"

g.start_match()
crates = kills = frames = 0
t0 = time.time()
for i in range(6000):
    for pid in fake:
        pad = g.pads[pid]
        pad.move = (random.uniform(-1, 1), random.uniform(-1, 1))
        pad.aim = random.uniform(-3.2, 3.2)
        me = g.player_for_pad(pid).tank
        foes = [q.tank for q in g.players if q.tank and q.tank.alive and q.tank is not me]
        if me and foes and random.random() < 0.5:   # half the time, aim at the nearest enemy
            f = min(foes, key=lambda f: (f.x - me.x) ** 2 + (f.y - me.y) ** 2)
            pad.aim = tanks.math.atan2(f.y - me.y, f.x - me.x)
        pad.held = {"fire"} | ({"fire2"} if random.random() < 0.6 else set())   # also exercises the specials
        pad.pressed = {"fire2"} if random.random() < 0.05 else set()
    had_crate = g.crates[:]
    alive_before = sum(1 for p in g.players if p.tank and p.tank.alive)
    g.update(1 / 60)
    g.draw()
    frames += 1
    if g.crates and not had_crate:
        crates += 1
        assert len(g.crates) == 2, "crates come in twos"
        (x1, y1, *_), (x2, y2, *_) = g.crates
        assert tanks.math.hypot(x1 - x2, y1 - y2) > 3 * tanks.T and all(g.arena.tile(c[0], c[1])[2] == tanks.EMPTY for c in g.crates)
    if g.state == "play":
        kills += max(0, alive_before - sum(1 for p in g.players if p.tank and p.tank.alive))
    if shots and i == 400:
        pygame.image.save(g.screen.s, os.path.join(shots, "game.png"))
    for p in g.players:
        assert p.tank is None or 0 <= p.tank.ammo <= tanks.MAX_AMMO
fps = frames / (time.time() - t0)
print(f"versus: frames={frames} fps={fps:.0f} crates={crates} kills={kills} scores={[p.score for p in g.players]}")
assert crates > 0, "no ammo crate ever spawned"
assert kills > 0, "no tank was ever destroyed"

# ---- special weapons
assert tanks.CRATE_RESPAWN == 6.0 and tanks.QUIZ_INTERVAL == 180.0


def open_arena():
    g.arena.grid = [[tanks.EMPTY] * tanks.COLS for _ in range(tanks.ROWS)]
    g.arena.ground = None


def run_missiles():
    for _ in range(300):
        g.update_missiles(1 / 60)
        if not g.missiles:
            return
    raise AssertionError("missile never landed")


# versus: only the players in last place get one, and it recharges every 7 s
for p, sc in zip(g.players, (2, 1, 0, 0, 1, 2)):
    p.score = sc
g.new_round()
for p in g.players:
    assert (p.tank.special is not None) == (p.score == 0), "only the last-placed players get a special"
    assert p.tank.special is None or p.tank.special_recharge == 7.0
for p in g.players:
    p.score = 0
g.new_round()
assert not any(p.tank.special for p in g.players), "nobody is last while everyone is level"

g.state = "play"
open_arena()
me, foe, other = (p.tank for p in g.players[:3])
for t in g.players[3:]:
    t.tank.alive = False
me.x, me.y, me.turret = 200, 300, 0.0
foe.x, foe.y, foe.hp = 600, 300, 3
other.x, other.y, other.hp = 600, 600, 3
me.special, me.special_recharge, me.special_charge = "rocket", 7.0, 0.0
g.fire_special(me)
run_missiles()
assert foe.hp == 1 and other.hp == 3 and me.hp == 3, "rocket: 2 damage in the blast area only"
assert me.special == "rocket" and me.special_charge == 7.0, "versus specials recharge"

# mortar flies over steel and lands on the red circle
g.arena.grid[(300 - tanks.GY) // tanks.T][10] = tanks.STEEL
me.special, me.special_charge = "mortar", 0.0
foe.hp = 3
me.mortar_aim = 400
g.fire_special(me)
assert g.missiles and g.missiles[0].kind == "mortar"
run_missiles()
assert foe.hp == 1, "mortar should land on the target circle and do 2 damage"

# mortar aiming with the pad: hold to walk the circle out, release to fire
pad = g.pads[me.player.pad_id]
me.special_charge = 0.0
pad.move, pad.aim, pad.turret_rot = (0, 0), None, 0.0
pad.held, pad.pressed = {"fire2"}, {"fire2"}
for _ in range(30):
    g.update_tanks(1 / 60)
    pad.pressed = set()
assert me.mortar_aim > tanks.MORTAR_MIN
pad.held = set()
g.update_tanks(1 / 60)
assert me.mortar_aim is None and g.missiles, "releasing the button fires the mortar"
g.missiles.clear()

# co-op: one-shot special packets keep coming; the tesla zaps a chain of touching ghouls
g.to_lobby()
g.mode = "coop"
g.players = g.players[:2]
g.start_match()
g.state = "play"
open_arena()
lone, fallen = g.players[0].tank, g.players[1].tank
fallen.alive = False
g.ghouls = []
for _ in range(60 * 10):
    g.update_packet(1 / 60)
    if g.packet:
        break
assert g.packet, "no special packet for the lone survivor"
g.packet[2] = "tesla"
lone.x, lone.y = g.packet[0], g.packet[1]
g.update_packet(1 / 60)
assert lone.special == "tesla" and g.packet is None
lone.x, lone.y = 300, 300
chain = [tanks.Ghoul("zombie", 400, 300), tanks.Ghoul("mummy", 400 + 2 * tanks.GHOUL_R + 4, 300),
         tanks.Ghoul("ghost", 400 + 4 * tanks.GHOUL_R + 8, 300)]
loner = tanks.Ghoul("vampire", 300, 600)
for gh in chain + [loner]:
    gh.emerge = 0
g.ghouls = chain + [loner]
g.fire_special(lone)
assert all(gh.hp == tanks.GHOUL_HP - 1 for gh in chain), "every ghoul in the touching chain loses 1"
assert loner.hp == tanks.GHOUL_HP, "a ghoul not touching the chain is spared"
assert lone.special is None, "co-op packets are one shot"
g.packet_timer = 0
g.update_packet(1 / 60)
assert g.packet, "packets keep coming"
fallen.alive = True
g.packet = None
g.packet_timer = 0
g.update_packet(1 / 60)
assert g.packet, "packets come while several tanks are alive too"
g.packet = None
g.packet_timer = 0
lone.special = fallen.special = "rocket"
g.update_packet(1 / 60)
assert g.packet is None, "no packets while every live tank holds a special"
lone.special = fallen.special = None
g.players[0].score = g.players[1].score = 0
g.mode = "versus"
g.players = [tanks.Player(i, pid) for i, pid in enumerate(fake)]

# ---- co-op: bots shoot the nearest ghoul at close range
import math  # noqa: E402
g.to_lobby()
g.mode = "coop"
g.players = g.players[:2]
g.start_match()
assert all(p.tank.hp == tanks.COOP_TANK_HP for p in g.players)
wave_sizes = {}
for i in range(60 * 240):
    for p in g.players:
        pad, t = g.pads[p.pad_id], p.tank
        pad.pressed, pad.move, pad.held, pad.aim = set(), (0, 0), set(), None
        if t and t.alive and g.ghouls:
            gh = min(g.ghouls, key=lambda q: (q.x - t.x) ** 2 + (q.y - t.y) ** 2)
            pad.aim = math.atan2(gh.y - t.y, gh.x - t.x)
            if math.hypot(gh.x - t.x, gh.y - t.y) < 200:
                pad.held = {"fire"}
    before = g.wave
    g.update(1 / 60)
    if i % 4 == 0:
        g.draw()
    if shots and len(g.ghouls) >= 3 and not os.path.exists(os.path.join(shots, "coop.png")):
        g.draw()
        pygame.image.save(g.screen.s, os.path.join(shots, "coop.png"))
    if g.wave != before:
        wave_sizes[g.wave] = g.wave_to_spawn
    if g.state == "coopover":
        break
ghoul_kills = sum(p.kills for p in g.players)
print(f"co-op: reached wave {g.wave}, wave sizes {wave_sizes}, ghoul kills {ghoul_kills}")
assert all(n == w for w, n in wave_sizes.items()), "wave N must bring N ghouls"
assert g.wave >= 2 and ghoul_kills > 0

# ghoul rules: 60% speed, 50% slow for 3 s per hit, regen 1 hit / 10 s, 5 hits to kill
g.state = "play"
for p in g.players:
    p.tank = g.make_tank(p)
t = g.players[0].tank
g.players[1].tank.alive = False
gh = tanks.Ghoul("ghost", t.x + 300, t.y)   # ghosts ignore walls, so speed is measurable anywhere
gh.emerge = 0
g.ghouls = [gh]


def speed(dt=0.1):
    x, y = gh.x, gh.y
    g.update_ghouls(dt)
    return math.hypot(gh.x - x, gh.y - y) / dt


assert abs(speed() - tanks.TANK_SPEED * 0.6) < 1
g.hit_ghoul(gh, tanks.Bullet(t, gh.x, gh.y, 0))
assert gh.hp == tanks.GHOUL_HP - 1
assert abs(speed() - tanks.TANK_SPEED * 0.3) < 1
for _ in range(30):
    g.update_ghouls(0.1)
assert abs(speed(0.02) - tanks.TANK_SPEED * 0.6) < 1, "slow should wear off after 3 s"
gh.x, gh.y = t.x + 600, t.y
for _ in range(100):
    gh.x, gh.y = t.x + 600, t.y   # keep it away from the tank
    g.update_ghouls(0.1)
assert gh.hp == tanks.GHOUL_HP, "ghoul should regenerate a hit in 10 s"
for _ in range(tanks.GHOUL_HP):
    g.hit_ghoul(gh, tanks.Bullet(t, gh.x, gh.y, 0))
assert gh.dead and not g.ghouls


# ---- bosses: every third wave, in order, ranged attacks only along rows and columns
g.to_lobby()
g.mode = "coop"
g.players = g.players[:2]
g.start_match()
g.state = "play"
for wave, kind in ((3, "knight"), (6, "spider"), (9, "snake"), (12, "witch"), (15, "knight")):
    g.wave = wave - 1
    g.bosses, g.ghouls = [], []
    g.start_wave()
    assert g.boss_pending and g.boss_pending[0] == kind and g.wave_to_spawn == wave, (wave, g.boss_pending)
assert g.boss_pending[1] == tanks.BOSS_HP + tanks.BOSS_HP_GROWTH, "the second knight is tougher"
g.wave, g.boss_pending = 1, None
g.start_wave()
assert g.boss_pending is None, "no boss on wave 2"


def open_field():
    """An empty arena with the two tanks parked out of the way, for testing one boss at a time."""
    g.arena.grid = [[tanks.STEEL if r in (0, tanks.ROWS - 1) or c in (0, tanks.COLS - 1) else tanks.EMPTY
                     for c in range(tanks.COLS)] for r in range(tanks.ROWS)]
    g.arena.brick_hp = {}
    g.arena.ground = None
    g.flow = None
    g.ghouls, g.bosses, g.boss_shots, g.pickups = [], [], [], []
    g.webs.clear()
    g.boss_pending, g.wave_to_spawn, g.wave_break = None, 0, 0
    for p in g.players:
        p.tank = g.make_tank(p)
        p.tank.invuln = 0
    a, b = g.players[0].tank, g.players[1].tank
    b.alive = False
    return a


def make_boss(kind, x, y):
    bs = tanks.Boss(kind, x, y, tanks.BOSS_HP)
    bs.emerge = 0
    g.bosses.append(bs)
    return bs


a = open_field()
a.x, a.y = tanks.tile_center(8, 8)
bs = make_boss("knight", *tanks.tile_center(20, 4))
assert g.boss_aim(bs, [a]) is None, "never thrown diagonally"
bs.x, bs.y = tanks.tile_center(20, 8)
aim = g.boss_aim(bs, [a])
assert aim and aim[0] == -1 and aim[1] == 0, aim

# each boss throws along its row: the shot stays on that row and hurts the tank
for kind in tanks.BOSS_KINDS:
    a = open_field()
    a.x, a.y = tanks.tile_center(6, 8)
    a.hp = a.max_hp = tanks.COOP_TANK_HP
    bs = make_boss(kind, *tanks.tile_center(16, 8))
    bs.cool = 0
    ys, hit_at = set(), None
    for i in range(400):
        a.x, a.y = tanks.tile_center(6, 8)   # parked
        a.invuln = min(a.invuln, 0.5)
        bs.x, bs.y = tanks.tile_center(16, 8)
        g.update_bosses(1 / 60)
        g.update_boss_shots(1 / 60)
        for sh in g.boss_shots:
            if sh.kind != "cat":
                ys.add(round(sh.y))
        if a.hp < a.max_hp and hit_at is None:
            hit_at = i
        g.draw()
    assert hit_at is not None, f"the {kind}'s ranged attack never hit"
    assert len(ys) <= 1, f"the {kind}'s shot left its row: {ys}"
    if kind == "knight":
        assert bs.armed or any(sh.kind == "sword" for sh in g.boss_shots), "the sword must come back"
    if kind == "spider":
        assert g.webs, "web balls leave webs"

# the knight gets his sword back after it returns
a = open_field()
a.x, a.y = tanks.tile_center(6, 8)
bs = make_boss("knight", *tanks.tile_center(16, 8))
bs.aim = (-1, 0, 400)
g.boss_throw(bs)
assert not bs.armed
for _ in range(400):
    g.update_boss_shots(1 / 60)
assert bs.armed and not g.boss_shots

# the spider leaves webs behind, and webs slow tanks
a = open_field()
a.x, a.y = tanks.tile_center(4, 4)
bs = make_boss("spider", *tanks.tile_center(25, 12))
for _ in range(240):
    a.x, a.y = tanks.tile_center(4, 4)
    g.update_bosses(1 / 60)
assert len(g.webs) >= 4, "the spider should web the tiles she walks over"
web = next(iter(g.webs))
g.state = "play"
pad = g.pads[a.player.pad_id]


def drive(x, y):
    a.x, a.y, a.angle = x, y, 0.0
    pad.move, pad.aim, pad.held, pad.pressed = (1.0, 0.0), None, set(), set()
    g.update_tanks(0.1)
    return a.x - x


free = drive(*tanks.tile_center(4, 4))
on_web = drive(*tanks.tile_center(*web))
assert on_web < free * 0.6, (on_web, free)
pad.move = (0, 0)

# the snake is long, and shooting its body hurts it
a = open_field()
a.x, a.y = tanks.tile_center(3, 3)
bs = make_boss("snake", *tanks.tile_center(28, 13))
for _ in range(300):
    a.x, a.y = tanks.tile_center(3, 3)
    g.update_bosses(1 / 60)
assert len(bs.segs) == tanks.SNAKE_SEGMENTS
assert math.dist(bs.segs[0], bs.segs[-1]) > 100, "the snake should stretch out behind its head"
tail = bs.segs[-2]
hp = bs.hp
g.bullets = [tanks.Bullet(a, tail[0] - 12, tail[1], 0)]
g.update_bullets(1 / 60)
assert bs.hp == hp - 1, "a shot to the body should hurt the snake"

# the witch's cats fly over walls and blow up next to the tank
a = open_field()
for c in range(8, 14):
    g.arena.grid[8][c] = tanks.STEEL
a.x, a.y = tanks.tile_center(5, 8)
bs = make_boss("witch", *tanks.tile_center(16, 8))
bs.aim = g.boss_aim(bs, [a])
assert bs.aim, "the witch throws over walls"
g.boss_throw(bs)
hp = a.hp
for _ in range(240):
    g.update_boss_shots(1 / 60)
assert a.hp == hp - 1 and not g.boss_shots

# killing the boss clears the wave, and a cleared wave repairs the tanks
a = open_field()
a.hp = 1
bs = make_boss("knight", *tanks.tile_center(20, 8))
for _ in range(bs.max_hp):
    g.hit_boss(bs, a.player, bs.x, bs.y)
assert bs.dead and not g.bosses and len(g.pickups) == 3
g.update_waves(1 / 60)
assert a.hp == a.max_hp, "every cleared wave repairs the tanks"

# losing to a boss shows its portrait with a taunt; losing to plain ghouls doesn't
for kind in tanks.BOSS_KINDS + (None,):
    a = open_field()
    if kind:
        make_boss(kind, *tanks.tile_center(20, 8))
    a.alive = False
    g.state, g.ending, g.taunt = "play", None, None
    for _ in range(120):
        g.update(1 / 60)
    assert g.state == "coopover" and bool(g.taunt) == bool(kind), kind
    g.draw()
g.state = "play"
print("bosses ok")

# ---- Santa: one player flies Santa, the others hunt him; beaten, he comes back with 5 more elves each time
g.to_lobby()
g.mode = "santa"
g.players = [tanks.Player(0, fake[0])]
g.pads[fake[0]].pressed = {"start"}
g.update(1 / 60)
assert g.state == "lobby", "Santa needs at least two players"
g.pads[fake[0]].pressed = set()
g.players = [tanks.Player(i, pid) for i, pid in enumerate(fake[:3])]
g.solo_player = None
g.start_match()
first = g.solo_player
hunters = [p for p in g.players if p is not first]
assert first.tank is None and all(p.tank.hp == tanks.COOP_TANK_HP for p in hunters)
for p in g.players:
    g.pads[p.pad_id].move, g.pads[p.pad_id].held, g.pads[p.pad_id].pressed, g.pads[p.pad_id].aim = (0, 0), set(), set(), None
while g.santa is None or g.santa.emerge > 0:
    g.update(1 / 60)
b = g.santa
assert g.wave == 1 and g.wave_to_spawn == 0, "the first round is Santa alone"
assert b.hp == tanks.SANTA_HP + tanks.SANTA_HP_PER_TANK * 2



def walled_field():
    g.arena.grid = [[tanks.STEEL if r in (0, tanks.ROWS - 1) or c in (0, tanks.COLS - 1) else tanks.EMPTY
                     for c in range(tanks.COLS)] for r in range(tanks.ROWS)]
    g.arena.brick_hp = {}
    g.arena.ground = None
    g.flow = None


# he flies over walls, steered by his player's pad
g.arena.grid = [[tanks.STEEL] * tanks.COLS for _ in range(tanks.ROWS)]
spad = g.pads[first.pad_id]
b.x, b.y = 300, 300
spad.move = (1.0, 0.0)
for _ in range(30):
    g.update_santa(1 / 60)
assert abs(b.x - (300 + tanks.SANTA_SPEED * 0.5)) < 2 and b.y == 300, (b.x, b.y)
spad.move = (0, 0)

# hold fire to walk the landing circle out, release to throw: the gift flies over steel and blows up the tank
walled_field()
for r in range(tanks.ROWS):
    g.arena.grid[r][12] = tanks.STEEL
a = hunters[0].tank
a.x, a.y, a.invuln = 400, 300, 0
b.x, b.y, b.cool = 650, 300, 0
spad.aim = math.pi
spad.held = {"fire"}
while b.throw is None or b.throw < 250:
    g.update_santa(1 / 60)
spad.held = set()
g.update_santa(1 / 60)
assert b.throw is None and g.boss_shots and g.boss_shots[0].kind == "gift"
hp = a.hp
for _ in range(240):
    g.update_boss_shots(1 / 60)
assert a.hp == hp - 1 and not g.boss_shots, "the gift should land on the tank and explode"
spad.aim = None

# beaten: elves and gifts vanish, tanks get repaired, and he's back with 5 elves, then 10, every kind each time
hunters[1].tank.alive = False
a.hp = 1
for wave, elves in ((2, 5), (3, 10)):
    for _ in range(g.santa.max_hp):
        g.hit_boss(g.santa, hunters[0], g.santa.x, g.santa.y)
    assert g.santa is None and not g.bosses and not g.ghouls and a.hp == a.max_hp
    g.state = "play"
    while g.wave < wave or g.wave_to_spawn > 0:
        g.update(1 / 60)
        if not hunters[0].tank.alive:
            raise AssertionError("the elves should not win this fast")
    assert all(p.tank.alive for p in hunters), "destroyed tanks come back for the next round"
    assert len(g.ghouls) == elves, (wave, len(g.ghouls))
    assert {gh.kind for gh in g.ghouls} == set(tanks.ELF_KINDS)
    assert all(gh.max_hp == tanks.ELF_STATS[gh.kind][0] for gh in g.ghouls)
    g.draw()
    if shots and wave == 3:
        pygame.image.save(g.screen.s, os.path.join(shots, "santa.png"))

# Santa wins once every tank is gone: his player gets the credit, and the taunt screen shows
kills = first.kills
for p in hunters:
    g.kill(p.tank)
assert first.kills == kills + 2
for _ in range(120):
    g.update(1 / 60)
assert g.state == "coopover" and g.taunt
g.draw()
if shots:
    pygame.image.save(g.screen.s, os.path.join(shots, "santa_taunt.png"))

# the next match, the next player is Santa
g.to_lobby()
g.start_match()
assert g.solo_player is g.players[(g.players.index(first) + 1) % len(g.players)]

# and a stretch with random input, for crashes
t0, frames = time.time(), 0
for i in range(60 * 90):
    for p in g.players:
        pad = g.pads[p.pad_id]
        pad.move = (random.uniform(-1, 1), random.uniform(-1, 1))
        pad.aim = random.uniform(-3.2, 3.2)
        t = p.tank
        if t and t.alive and g.santa:
            pad.aim = math.atan2(g.santa.y - t.y, g.santa.x - t.x)
        pad.held = {"fire"} if random.random() < 0.7 else set()
        pad.pressed = {"fire2"} if random.random() < 0.05 else set()
    g.update(1 / 60)
    g.draw()
    frames += 1
    if g.state == "coopover":
        break
fps = frames / (time.time() - t0)
print(f"santa: frames={frames} fps={fps:.0f} round={g.wave} santa kills={g.solo_player.kills}")
print("santa ok")

# ---- builder: one player lays bricks (never near a tank), the others hold off growing zombie waves
g.to_lobby()
g.mode = "builder"
g.players = [tanks.Player(0, fake[0])]
g.pads[fake[0]].pressed = {"start"}
g.update(1 / 60)
assert g.state == "lobby", "builder mode needs at least two players"
g.pads[fake[0]].pressed = set()
g.players = [tanks.Player(i, pid) for i, pid in enumerate(fake[:3])]
g.solo_player = None
g.start_match()
builder = g.solo_player
defenders = [p for p in g.players if p is not builder]
assert builder.tank is None and all(p.tank.hp == tanks.COOP_TANK_HP for p in defenders)
for p in g.players:
    g.pads[p.pad_id].move, g.pads[p.pad_id].held, g.pads[p.pad_id].pressed, g.pads[p.pad_id].aim = (0, 0), set(), set(), None
while g.state != "play" or g.wave < 1:
    g.update(1 / 60)
assert g.wave_to_spawn + len(g.ghouls) == tanks.BUILDER_WAVE_START and not g.boss_pending
g.ghouls.clear()
g.wave_to_spawn = 0

# placing: a brick at the cursor, but none within BUILDER_MIN_DIST of a tank, and one per BUILDER_PLACE_CD
walled_field()
a = defenders[0].tank
a.x, a.y = tanks.tile_center(5, 5)
defenders[1].tank.x, defenders[1].tank.y = tanks.tile_center(25, 14)
bpad = g.pads[builder.pad_id]
g.cursor = list(tanks.tile_center(15, 5))
g.place_cd = 0
bpad.held = {"fire"}
g.update_builder(1 / 60)
assert g.arena.grid[5][15] == tanks.BRICK and g.arena.brick_hp[(15, 5)] == tanks.BRICK_HP
g.cursor = list(tanks.tile_center(16, 5))
g.update_builder(1 / 60)
assert g.arena.grid[5][16] == tanks.EMPTY, "the next brick has to wait for the cooldown"
for _ in range(int(tanks.BUILDER_PLACE_CD * 60) + 2):
    g.update_builder(1 / 60)
assert g.arena.grid[5][16] == tanks.BRICK, "after the cooldown, holding fire lays the next one"
g.cursor = list(tanks.tile_center(7, 5))   # 80 px from the tank
g.place_cd = 0
g.update_builder(1 / 60)
assert g.arena.grid[5][7] == tanks.EMPTY, "no walls right next to a tank"
bpad.held = set()
g.cursor = list(tanks.tile_center(15, 9))
bpad.move = (1.0, 0.0)
for _ in range(30):
    g.update_builder(1 / 60)
assert abs(g.cursor[0] - (tanks.tile_center(15, 9)[0] + tanks.BUILDER_SPEED * 0.5)) < 2
bpad.move = (0, 0)
g.draw()
if shots:
    pygame.image.save(g.screen.s, os.path.join(shots, "builder.png"))
# the builder's bricks crumble after BUILDER_BRICK_LIFE; the map's own bricks stay
g.arena.grid[3][20] = tanks.BRICK
g.arena.brick_hp[(20, 3)] = tanks.BRICK_HP
for _ in range(int(tanks.BUILDER_BRICK_LIFE * 60) + 2):
    g.update_builder(1 / 60)
assert g.arena.grid[5][15] == tanks.EMPTY and g.arena.grid[5][16] == tanks.EMPTY and not g.built
assert (15, 5) not in g.arena.brick_hp and g.arena.grid[3][20] == tanks.BRICK

# waves grow: wave N brings BUILDER_WAVE_START + BUILDER_WAVE_GROWTH * (N - 1) zombies, never a boss
g.wave_break = 0.01
g.state = "play"
g.update(1 / 60)
assert g.wave == 2 and g.wave_to_spawn == tanks.BUILDER_WAVE_START + tanks.BUILDER_WAVE_GROWTH
assert builder.tank is None, "the builder never gets a tank"

# the builder wins once every tank is gone
kills = builder.kills
for p in defenders:
    g.kill(p.tank)
assert builder.kills == kills + 2
for _ in range(240):
    g.update(1 / 60)
assert g.state == "coopover"
g.draw()

# random soak, for crashes
g.to_lobby()
g.start_match()
assert g.solo_player is g.players[(g.players.index(builder) + 1) % len(g.players)]
t0, frames = time.time(), 0
for i in range(60 * 60):
    for p in g.players:
        pad = g.pads[p.pad_id]
        pad.move = (random.uniform(-1, 1), random.uniform(-1, 1))
        pad.aim = random.uniform(-3.2, 3.2)
        pad.held = {"fire"} if random.random() < 0.7 else set()
        pad.pressed = {"fire2"} if random.random() < 0.05 else set()
    g.update(1 / 60)
    g.draw()
    frames += 1
    if g.state == "coopover":
        break
fps = frames / (time.time() - t0)
print(f"builder: frames={frames} fps={fps:.0f} wave={g.wave} builder kills={g.solo_player.kills}")
print("builder ok")

# ---- race: 6 bots follow the centerline and shoot whoever is close
g.to_lobby()
g.mode = "race"
g.players = [tanks.Player(i, pid) for i, pid in enumerate(fake)]
for _ in range(10):   # every track needs ramps and room for the whole grid
    g.new_round()
    assert g.track.ramps and len(g.spectators) > 20
    for p in g.players:
        assert g.track.onroad(p.tank.x, p.tank.y), "grid slot off the road"
g.start_match()
max_z = max_slide = 0.0
splats_before = 0
t0, frames = time.time(), 0
for i in range(60 * 120):
    tr = g.track
    for p in g.players:
        t, pad = p.tank, g.pads[p.pad_id]
        tx, ty = tr.pts[(t.seg + 9) % tr.n]
        d = math.hypot(tx - t.x, ty - t.y) or 1
        pad.move, pad.pressed, pad.held = ((tx - t.x) / d, (ty - t.y) / d), set(), set()
        o = min((q.tank for q in g.players if q.tank is not t), key=lambda o: (o.x - t.x) ** 2 + (o.y - t.y) ** 2)
        pad.aim = math.atan2(o.y - t.y, o.x - t.x)
        if math.hypot(o.x - t.x, o.y - t.y) < 150 and random.random() < 0.05:
            pad.held = {"fire"}
    g.update(1 / 60)
    g.draw()
    frames += 1
    for p in g.players:
        t = p.tank
        max_z = max(max_z, t.z)
        max_slide = max(max_slide, abs(-t.vx * math.sin(t.angle) + t.vy * math.cos(t.angle)))
        assert 0 <= t.ammo <= tanks.MAX_AMMO and t.hp == tanks.TANK_HP, "race shells must not damage"
    if shots and i == 600:
        pygame.image.save(g.screen.s, os.path.join(shots, "race.png"))
    if g.state == "roundover":
        break
fps = frames / (time.time() - t0)
splats = sum(p.kills for p in g.players)
print(f"race: frames={frames} fps={fps:.0f} winner={g.round_winner and g.round_winner.cname} time={g.race_time:.1f}s "
      f"max height={max_z:.0f} max slide={max_slide:.0f} splats={splats}")
assert g.state == "roundover" and g.round_winner and g.round_winner.tank.lap >= tanks.RACE_LAPS
assert max_z > 15, "nobody jumped"
assert max_slide > 40, "tanks never drifted"

# a shell only bumps: it pushes the target, no damage
g.new_round()
g.state = "play"
a, b = g.players[0].tank, g.players[1].tank
a.vx = a.vy = 0.0
shell = tanks.Bullet(b, a.x - 5, a.y, 0)
g.bump_tank(a, shell)
assert a.vx > 200 and a.hp == tanks.TANK_HP

# touching or shooting a spectator splatters it into limbs
gh = g.spectators[0]
g.spectators = [o for o in g.spectators if o is gh or math.hypot(o.x - gh.x, o.y - gh.y) > 80]   # just this one
b.x, b.y, b.z, b.vx, b.vy = gh.x, gh.y, 0.0, 100.0, 0.0
n_before, kills_before = len(g.spectators), b.player.kills
g.update_spectators(1 / 60)
assert gh not in g.spectators and len(g.spectators) == n_before - 1 and b.player.kills == kills_before + 1
assert g.gibs, "no limbs flew"
gh = g.spectators[0]
g.bullets = [tanks.Bullet(a, gh.x - 10, gh.y, 0)]
g.update_race_bullets(1 / 60)
assert gh not in g.spectators and not g.bullets
for _ in range(200):
    g.update_gibs(1 / 60)
assert not g.gibs, "limbs should land and stay as decals"


# the Ghost Rider lashes whoever tails him, dies to one shell and rides again 3 s later
g.new_round()
g.state = "play"
r = g.rider
g.update_rider(1 / 60)
a = g.players[0].tank
a.x, a.y = r.x - math.cos(r.ang) * 60, r.y - math.sin(r.ang) * 60
a.vx, a.vy, a.invuln, a.z = math.cos(r.ang) * 300, math.sin(r.ang) * 300, 0, 0.0
r.cool = 0
g.update_rider(1 / 60)
assert r.whip and math.hypot(a.vx, a.vy) < 120, "tailing the rider should get you lashed"
g.bullets = [tanks.Bullet(a, r.x - 15 * math.cos(r.ang), r.y - 15 * math.sin(r.ang), r.ang)]
g.update_race_bullets(1 / 60)
assert r.dead > 0 and not g.bullets
for _ in range(int(tanks.RIDER_RESPAWN * 60) + 2):
    g.update_rider(1 / 60)
assert r.dead <= 0, "the rider comes back"
ammo = a.ammo
a.cooldown = 0
g.fire(a)
assert a.ammo == ammo, "race shells are unlimited"
print("ghost rider ok")

# ---- math break: valid 2nd grade questions, one per player, appears only at a break, answerable with a pad
g.quiz = tanks.Quiz(g.players)
cards = g.quiz_cards()
assert len(cards) == len(g.players) and all(g.screen.get_rect().contains(c) for c in cards)
narrow = min(cards, key=lambda c: c.w)
for _ in range(5000):
    text, ans, unit = tanks.make_question()
    assert isinstance(ans, int) and 0 <= ans <= tanks.QUIZ_MAX < 10 ** tanks.QUIZ_DIGITS, (text, ans)
    assert all(0 <= int(n) <= tanks.QUIZ_MAX for n in re.findall(r"\d+", text)), text
    assert len(g.wrap(text, g.quiz_font(narrow, text), narrow.w - 30)) <= 4, text
g.quiz = None
g.state, g.ending = "play", None
g.quiz_clock = tanks.QUIZ_INTERVAL + 1
g.update(1 / 60)
assert g.quiz is None, "the math break must not interrupt a race in progress"
g.state = "roundover"
g.update(1 / 60)
assert g.quiz is not None
quiz = g.quiz
assert [sl.player for sl in quiz.slots] == g.players, "every player gets a question"
assert len({id(sl) for sl in quiz.slots}) == len(g.players)


def press(pid, *names):
    g.pads[pid].pressed = set(names)
    g.update(1 / 60)
    g.pads[pid].pressed = set()


def settle():
    for _ in range(100):
        g.update(1 / 60)


timer = g.timer
first, second = quiz.slots[0], quiz.slots[1]
if first.answer != 0:
    press(first.player.pad_id, "a")
    assert g.quiz and first.tries == 1 and second.tries == 0 and g.timer == timer, "a wrong answer is per player"
for i, d in enumerate(f"{first.answer:0{tanks.QUIZ_DIGITS}d}"):   # dial the answer in with the stick
    while first.cursor > i:
        press(first.player.pad_id, "left")
    while first.cursor < i:
        press(first.player.pad_id, "right")
    while first.digits[i] != int(d):
        press(first.player.pad_id, "up")
assert second.value() == 0, "one player's stick doesn't move another's digits"
press(first.player.pad_id, "a")
assert first.solved > 0
settle()
assert first.done == 1 and second.done == 0
g.draw()
if shots:
    pygame.image.save(g.screen.s, os.path.join(shots, "quiz.png"))
# everyone else answers; the game stays frozen until the last player is done
for _ in range(tanks.QUIZ_QUESTIONS):
    for sl in quiz.slots:
        if sl.finished():
            continue
        sl.digits = [int(c) for c in f"{sl.answer:0{tanks.QUIZ_DIGITS}d}"]
        press(sl.player.pad_id, "a")
    settle()
    assert g.quiz is None or g.quiz_clock > 0
assert g.quiz is None and g.quiz_clock == 0, "solving all questions resets the clock"
# a player without a pad doesn't block the break
g.quiz = tanks.Quiz(g.players)
gone = g.pads.pop(fake[0])
for sl in g.quiz.slots[1:]:
    sl.done = tanks.QUIZ_QUESTIONS
g.update(1 / 60)
assert g.quiz is None
g.pads[fake[0]] = gone
for n in (1, 2, 3, 4, 5):   # the card layout for fewer players
    g.quiz = tanks.Quiz(g.players[:n])
    g.draw()
g.quiz = None

# ---- repainting one brick gives exactly the picture a whole rebuild would
for sway in (True, False):
    a = tanks.Arena()
    a.sway = sway
    for _ in range(12):
        a.generate()
        a.build_ground()
        bricks = list(a.brick_hp)
        for c, r in random.sample(bricks, min(12, len(bricks))):
            a.brick_hp[(c, r)] -= 1
            if a.brick_hp[(c, r)] <= 0 or random.random() < 0.5:
                a.grid[r][c] = tanks.EMPTY
            a.brick_changed(c, r)
        part = pygame.image.tobytes(a.ground.s, "RGB")
        a.build_ground()
        assert part == pygame.image.tobytes(a.ground.s, "RGB"), "partial brick repaint differs from a rebuild"
for _ in range(20):      # the outer wall is half a tile thick on every side, and maps are mirrored both ways
    a.generate()
    assert all(row == row[::-1] for row in a.grid) and a.grid == a.grid[::-1]
h = tanks.T / 2
for x, y in ((h - 1, 300), (tanks.W - h + 1, 300), (300, tanks.HUD + h - 1), (300, tanks.H - h + 1)):
    assert a.tile(x, y)[2] == tanks.STEEL
for x, y in ((h + 1, 300), (tanks.W - h - 1, 300), (300, tanks.HUD + h + 1), (300, tanks.H - h - 1)):
    c, r, _ = a.tile(x, y)
    assert 0 < c < tanks.COLS - 1 and 0 < r < tanks.ROWS - 1
print("brick repaint ok")

# ---- bushes: solid as ever, decals stay hidden under them, but a tank shows through
for sway in (True, False):
    g.to_lobby()
    g.mode = "versus"
    g.start_match()
    while not any(tanks.BUSH in row for row in g.arena.grid):   # now and then a random map has none
        g.arena.generate()
    g.arena.sway = sway
    g.arena.ground = None
    bushes = [(c, r) for r in range(tanks.ROWS) for c in range(tanks.COLS) if g.arena.grid[r][c] == tanks.BUSH]
    cx, cy = (int(v) for v in tanks.tile_center(*bushes[0]))
    t = g.players[0].tank
    for p in g.players:
        p.tank.x, p.tank.y, p.tank.invuln = -500, -500, 0
    g.crates, g.packet, g.shake, g.now = [], None, 0, 0.0
    area = pygame.Rect(cx - 60, max(tanks.HUD, cy - 60), 120, 120).clip(g.world.get_rect())

    def look(near=()):
        """The world around the bush, with nothing there but its cover."""
        g.draw_arena_world(g.world)
        if near:
            g.arena.cover_bushes(g.world, g.now, near)
        return [g.world.s.get_at((round(x * tanks.Q), round(y * tanks.Q)))[:3] for y in range(area.y, area.bottom, 3) for x in range(area.x, area.right, 3)]

    def differ(a, b):
        return max(max(abs(i - j) for i, j in zip(p, q)) for p, q in zip(a, b))

    bare = look()
    if not sway:
        assert differ(bare, look([(cx, cy)])) < 40, "the cover must not change the look of the bushes"
        clean = g.arena.ground.s.get_at((round(cx * tanks.Q), round(cy * tanks.Q)))[:3]
        g.arena.decal(g.arena.scorch[34], cx, cy)
        assert differ([g.arena.ground.s.get_at((round(cx * tanks.Q), round(cy * tanks.Q)))[:3]], [clean]) < 24, "a decal shows through a bush"
    look()
    before = g.world.s.get_at((round(cx * tanks.Q), round(cy * tanks.Q)))[:3]
    t.x, t.y = cx, cy
    look()
    assert differ([g.world.s.get_at((round(cx * tanks.Q), round(cy * tanks.Q)))[:3]], [before]) > 12, "a tank must show through a bush"
    if shots:
        pygame.image.save(g.world.s, os.path.join(shots, f"bush_{'sway' if sway else 'web'}.png"))
g.arena.sway = True
g.arena.ground = None
print("browser drawing path ok")


# ---- raw joystick layouts: Linux xpad and the browser's standard gamepad
class FakeJoy:
    def __init__(self, axes, buttons, hats=0):
        self.axes, self.buttons, self.hats = axes, buttons, hats

    def get_numaxes(self):
        return len(self.axes)

    def get_numbuttons(self):
        return len(self.buttons)

    def get_numhats(self):
        return self.hats

    def get_hat(self, i):
        return (0, 0)

    def get_axis(self, i):
        return self.axes[i]

    def get_button(self, i):
        return self.buttons[i]


saved = tanks.JOY_LAYOUT
tanks.JOY_LAYOUT = tanks.WEB_LAYOUT
web = FakeJoy([0.0, 0.0, 0.0, -1.0], [0] * 17)   # right stick pushed up
pad = tanks.Pad("web", "joy", web)
pad.poll(None)
assert pad.aim is not None and abs(pad.aim + math.pi / 2) < 0.01, "browser right stick must aim the turret"
assert not pad.held, "a resting browser pad presses nothing"
web.buttons[6] = 1   # LT
web.buttons[13] = 1  # D-pad down
pad.poll(None)
assert "fire2" in pad.held and pad.move[1] > 0.9, "browser LT is the special, D-pad drives"
tanks.JOY_LAYOUT = tanks.XPAD_LAYOUT
xpad = FakeJoy([0.0, 0.0, -1.0, 1.0, 0.0, -1.0], [0] * 11, hats=1)   # right stick pushed right, triggers at rest
pad = tanks.Pad("xpad", "joy", xpad)
pad.poll(None)
assert pad.aim is not None and abs(pad.aim) < 0.01 and not pad.held
xpad.axes[2] = 1.0   # LT
pad.poll(None)
assert "fire2" in pad.held
tanks.JOY_LAYOUT = saved
print("joystick layouts ok")

# ---- settings: binding, swapping, refusing, saved data, the screen itself, and what must not leak out of it
class Keys(dict):
    def __missing__(self, k):
        return 0


def frame(keys=()):
    held = Keys({k: 1 for k in keys})
    for p in g.pads.values():
        p.poll(held)
    g.update(1 / 60, bool(keys))
    g.draw()


def click(name):
    pos = g.menu.items[name].center
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        g.pointer(pygame.event.Event(kind, pos=pos, button=1))


g.pads = {k: tanks.Pad(k, k) for k in ("kb1", "kb2")}
g.players = [tanks.Player(0, "kb1"), tanks.Player(1, "kb2")]
g.quiz = None
g.to_lobby()
st = g.settings
assert not st.saved, "tests must not write the player's settings"
g.pointer(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=g.menu_button().center, button=1))
frame()
if shots:
    pygame.image.save(g.screen.s, os.path.join(shots, "settings.png"))
for action, _ in tanks.P1_ACTIONS:     # every action, by mouse, with a key held from before that must not count
    g.menu.wait = 0
    click(action)
    frame([pygame.K_g])
    g.menu.key(pygame.K_g)
    assert g.menu.capture == action, "a key held since before the click must not be taken"
    frame()
    new = pygame.K_KP0 + 1 if action == "fire" else ord("u") if action == "up" else pygame.K_F1 + len(action)
    while new in st.keys.values():
        new += 1
    g.menu.key(new)
    assert g.menu.capture is None and tanks.KB_MAPS["kb1"][action] == new, action
click("fire")
frame()
for bad in (pygame.K_TAB, tanks.MENU_KEY, pygame.K_RETURN, 0):
    before = dict(st.keys)
    g.menu.key(bad)
    assert g.menu.capture == "fire" and st.keys == before and g.menu.msg[0], bad
a, b = st.keys["fire"], st.keys["left"]
g.menu.key(b)
assert (st.keys["fire"], st.keys["left"]) == (b, a), "a key in use is swapped"
click("fire")
frame()
g.menu.key(pygame.K_ESCAPE)
assert g.menu and g.menu.capture is None, "ESC only cancels the capture"
saved = {"version": 1, "keys": dict(st.keys), "volume": 35, "mute": True, "math": False}
other = tanks.Settings()
other.read(saved)
assert (other.keys, other.volume, other.mute, other.math, other.music, other.auto_aim) == (st.keys, 35, True, False, 60, True)
other.read(dict(saved, music=15, auto_aim=False))
assert (other.music, other.auto_aim) == (15, False)
for junk in (None, [], {"version": 2, "volume": 5}, {"version": 1, "volume": "x", "keys": {"up": "w", "down": -4}},
             {"version": 1, "keys": {"up": pygame.K_s}}, {"version": 1, "keys": {"up": pygame.K_UP}},
             {"version": 1, "keys2": {"start": pygame.K_p}}):
    other = tanks.Settings()
    other.read(junk)
    assert other.keys == tanks.Settings.DEFAULT_KEYS and other.volume == 100 and other.math, junk
click("reset")
assert tanks.KB_MAPS["kb1"] == tanks.Settings.DEFAULT_KEYS
for action, key in (("up", pygame.K_UP), ("left", pygame.K_LEFT), ("down", pygame.K_DOWN), ("right", pygame.K_RIGHT)):
    click(action)
    frame()
    g.menu.key(key)                    # player 1 takes the arrows, player 2 gets WASD for them
assert [st.keys2[a] for a in ("up", "left", "down", "right")] == [pygame.K_w, pygame.K_a, pygame.K_s, pygame.K_d]
for pid, key in (("kb1", pygame.K_UP), ("kb2", pygame.K_w)):
    g.pads["kb1"].poll(Keys({key: 1}))
    g.pads["kb2"].poll(Keys({key: 1}))
    assert g.pads[pid].move[1] < 0 and g.pads["kb2" if pid == "kb1" else "kb1"].move == (0, 0)
other = tanks.Settings()
other.read({"version": 1, "keys": dict(st.keys), "keys2": dict(st.keys2)})
assert (other.keys, other.keys2) == (st.keys, st.keys2)
if shots:
    pygame.image.save(g.screen.s, os.path.join(shots, "settings_arrows.png"))
    menu, g.menu = g.menu, None
    g.draw()
    pygame.image.save(g.screen.s, os.path.join(shots, "lobby_arrows.png"))
    g.menu = menu
click("start")
frame()
assert st.usable("start", pygame.K_w)
g.menu.key(pygame.K_w)
assert st.keys["start"] == pygame.K_RETURN, "Enter can't be handed to another action"
click("reset")
assert tanks.KB_MAPS["kb1"] == tanks.Settings.DEFAULT_KEYS and tanks.KB_MAPS["kb2"] == tanks.Settings.DEFAULT_KEYS2
r = g.menu.items["volume"]
g.pointer(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=g.menu.track("volume").center, button=1))
assert st.volume == 50
g.pointer(pygame.event.Event(pygame.MOUSEMOTION, pos=(r.right + 90, r.y), buttons=(1, 0, 0)))
g.pointer(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=r.center, button=1))
assert st.volume == 100
g.pointer(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=g.menu.track("music").midleft, button=1))
g.pointer(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=r.center, button=1))
assert (st.volume, st.music) == (100, 0)
click("auto_aim")
assert st.auto_aim
click("auto_aim")
click("mute")
assert st.loudness() == st.music_loudness() == 0
click("mute")
reached, todo = {g.menu.focus}, [g.menu.focus]
while todo:                            # arrows alone reach everything
    start = todo.pop()
    for key in (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT):
        g.menu.focus = start
        g.menu.key(key)
        if g.menu.focus not in reached:
            reached.add(g.menu.focus)
            todo.append(g.menu.focus)
assert reached == set(g.menu.items), set(g.menu.items) - reached
g.menu.focus = "back"
g.menu.key(pygame.K_RETURN)            # closing with Enter must not also start the match
frame([pygame.K_RETURN])
frame([pygame.K_RETURN])
assert g.menu is None and g.state == "lobby"
frame()
frame([pygame.K_RETURN])
assert g.state == "countdown"
frame()
frame([pygame.K_RETURN])
assert g.paused, "Enter must pause with two keyboard players"
g.menu = tanks.SettingsMenu(g)         # open and close it from the pause: still paused, same match
clock = g.timer
click("math")
g.quiz_clock = 1e9
click("back")
frame()
assert g.menu is None and g.paused and g.timer == clock and not st.math
frame([pygame.K_RETURN])
assert not g.paused
g.state = "roundover"
g.timer = 1.0
frame()
assert g.quiz is None, "no math break when it is switched off"
st.math = True
frame()
assert g.quiz is not None
g.quiz = None
g.quiz_clock = 0.0
for pid, key in (("kb1", pygame.K_x), ("kb1", pygame.K_m), ("kb2", pygame.K_DELETE)):   # leaving a match by keyboard
    if key == pygame.K_m:
        st.bind("leave", key)
        g.apply_keys()
    for mode in ("versus", "coop", "race"):
        g.to_lobby()
        g.mode = mode
        g.start_match()
        g.state = "play"
        frame()
        frame([key])
        assert g.paused and g.state == "play", "the first press pauses"
        frame([key])
        assert g.state == "play", "holding the key is one press"
        frame()
        frame([key])
        assert g.state == "lobby" and not g.paused, "the second press goes to the menu"
        frame()
        g.start_match()
        g.state = "matchover"
        frame([key])
        assert g.state == "lobby"
        frame()
assert len(g.players) == 2, "leaving a match must not also leave the lobby"
g.to_lobby()
g.menu = tanks.SettingsMenu(g)
track = g.menu.every_track()
for x, minutes in ((track.x - 50, 3), (track.right + 50, 15), (track.centerx, 9)):     # the time between math breaks
    g.pointer(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=(track.centerx, track.centery), button=1))
    g.pointer(pygame.event.Event(pygame.MOUSEMOTION, pos=(x, track.centery), buttons=(1, 0, 0)))
    g.pointer(pygame.event.Event(pygame.MOUSEBUTTONUP, pos=(x, track.centery), button=1))
    assert abs(st.math_every - minutes) <= (minutes == 9), (st.math_every, minutes)
click("math")
assert not st.math
g.menu.focus = "math_every"
before = st.math_every
g.menu.key(pygame.K_RIGHT)
assert st.math and st.math_every == before + 1, "choosing a time switches the tasks on"
for minutes in (3, 7):
    g.menu.focus = "math_every"
    for _ in range(abs(st.math_every - minutes)):
        g.menu.key(pygame.K_LEFT if st.math_every > minutes else pygame.K_RIGHT)
    assert st.math_every == minutes
    click("back")
    frame()
    g.start_match()
    for clock, asked in ((minutes * 60 - 1, False), (minutes * 60 + 1, True)):
        g.state, g.timer, g.quiz_clock = "roundover", 1.0, clock
        frame()
        assert (g.quiz is not None) == asked, (minutes, clock)
    g.quiz = None
    g.quiz_clock = 0.0
    g.to_lobby()
    g.menu = tanks.SettingsMenu(g)
g.menu = None
for value, want in ((12, 12), (99, 15), (0, 3), ("5", 3), (None, 3)):
    other = tanks.Settings()
    other.read({"version": 1, "math_every": value})
    assert other.math_every == want
st.math_every = 3


class FakePage:
    """What tools/web_display.js offers for full screen."""
    state, area, toggles = "off", None, 0

    def tankFullscreenState(self):
        return self.state

    def tankFullscreenArea(self, area):
        self.area = area

    def tankFullscreenToggle(self):
        self.toggles += 1


g.quiz = None
g.to_lobby()
assert g.full_button() is None and "fullscreen" not in tanks.SettingsMenu(g).items, "only where a page offers it"
g.page_full = page = FakePage()
g.draw()
g.tell_full_button()
x, y, w, h = (float(v) for v in page.area.split(","))
assert g.full_button().collidepoint((x + w / 2) * tanks.W, (y + h / 2) * tanks.H)
assert not g.full_button().colliderect(g.menu_button())
for label in ("Zapri celozaslonsko", "Celozaslonsko"):
    assert g.font_hud.size(label)[0] < g.full_button().w - 8 and g.font_small.size(label)[0] < 340, label
g.menu = tanks.SettingsMenu(g)
rects = list(g.menu.items.values())
assert all(not a.colliderect(b) for i, a in enumerate(rects) for b in rects[i + 1:]), "no overlapping controls"
click("fullscreen")
assert page.toggles == 0 and g.menu.focus == "fullscreen", "the page answers clicks itself"
g.menu.key(pygame.K_RETURN)
assert page.toggles == 1
page.state = "on"
g.draw()
g.menu = None
g.start_match()
g.tell_full_button()
assert page.area == "", "no hidden button during a match"
g.to_lobby()
g.page_full = None
menu = tanks.SettingsMenu(g)
st = g.settings
st.mute, st.music_on, st.music, st.volume = False, True, 40, 80
menu.activate('music_on')
assert st.music_loudness() == 0 and st.loudness() == 0.8 and st.music == 40, "only the music goes off"
again = tanks.Settings()
again.read({'version': 1, 'music_on': False})
assert not again.music_on and again.music_loudness() == 0
menu.activate('music_on')
assert st.music_loudness() == 0.4
menu.activate('music_on')
menu.set_volume('music', 40)
assert st.music_loudness() == 0.4, "moving the slider switches it on again"
print("settings ok")

# ---- auto-aim: nearest enemy, clear shots first, bushes hide, the player's own aiming wins
g.menu = None
g.pads = {k: tanks.Pad(k, "kb1") for k in ("kb1", "kb2", "x3")}
g.players = [tanks.Player(i, k) for i, k in enumerate(("kb1", "kb2", "x3"))]
g.mode = "versus"
g.settings.auto_aim = True
g.start_match()
g.state = "play"
me, a, b = (p.tank for p in g.players)
for r in range(1, tanks.ROWS - 1):
    for c in range(1, tanks.COLS - 1):
        g.arena.grid[r][c] = tanks.EMPTY
me.x, me.y = tanks.tile_center(5, 8)
a.x, a.y = tanks.tile_center(5, 13)
b.x, b.y = tanks.tile_center(15, 8)


def aim(seconds=1.0):
    for _ in range(int(seconds * 60)):
        g.turn_turret(me, g.pads["kb1"], 1 / 60, True)
    return me.auto_target and me.auto_target[0]


def off(x):
    return abs(tanks.angle_diff(me.turret, tanks.math.atan2(x.y - me.y, x.x - me.x)))


assert aim() is a and off(a) < 0.01, "the nearest enemy"
for c in range(4, 7):
    g.arena.grid[10][c] = tanks.BRICK
assert aim() is b and off(b) < 0.01, "a clear shot beats a nearer enemy behind a wall"
g.arena.grid[8][15] = tanks.BUSH
assert aim() is a and off(a) < 0.01, "a far tank in a bush is not given away"
b.x, b.y = tanks.tile_center(7, 8)
g.arena.grid[8][7] = tanks.BUSH
assert aim() is b, "but it is noticed close by"
before = me.turret
g.pads["kb1"].turret_rot = 1
aim(0.5)
assert me.turret > before + 0.5
g.pads["kb1"].turret_rot = 0
turned = me.turret
aim(tanks.AUTO_AIM_MANUAL * 0.8)
assert me.turret == turned, "auto-aim waits after the player aimed"
assert aim(1.5) is b and off(b) < 0.01
a.alive = b.alive = False
me.angle = 1.0
g.pads["kb1"].move = (1, 0)
assert aim() is None and abs(me.turret - 1.0) < 0.01, "nobody left: the turret follows the tank"
g.settings.auto_aim = False
a.alive = True
assert aim() is None and abs(me.turret - 1.0) < 0.01, "switched off"
g.settings.auto_aim = True
for mode in ("versus", "coop", "race", "santa", "builder"):   # whole rounds of nothing but driving and firing
    g.mode = mode
    g.to_lobby()
    g.mode = mode
    g.quiz_clock = -1e9
    g.start_match()
    aimed = 0
    for i in range(2400):
        for p in g.pads.values():
            if i % 40 == 0:
                p.move = (random.uniform(-1, 1), random.uniform(-1, 1))
            p.aim, p.turret_rot, p.held, p.pressed = None, 0, {"fire"}, set()
        g.update(1 / 60)
        if i % 20 == 0:
            g.draw()
        aimed += any(p.tank and p.tank.auto_target for p in g.players)
        if g.state == "lobby":
            break
    assert aimed > 100, (mode, aimed)
    assert g.wanted_music()[0] in ("lobby", "battle", "race")
print("auto-aim ok")

# ---- two crates: taking one leaves the other, and the next two come 6 s after both are gone
g.menu = g.quiz = None
g.pads = {"kb1": tanks.Pad("kb1", "kb1")}
g.players = [tanks.Player(0, "kb1")]
g.mode = "versus"
g.to_lobby()
g.quiz_clock = -1e9
g.start_match()
g.state = "play"
me = g.players[0].tank
for r in range(1, tanks.ROWS - 1):
    for c in range(1, tanks.COLS - 1):
        g.arena.grid[r][c] = tanks.EMPTY
me.x, me.y = tanks.tile_center(1, 1)


def crates_after(seconds):
    for _ in range(round(seconds * 60)):
        g.update_crates(1 / 60)
    return len(g.crates)


assert crates_after(5.9) == 0 and crates_after(0.2) == 2
me.ammo = 0
me.x, me.y = g.crates[0][:2]
assert crates_after(0.05) == 1 and me.ammo in tanks.CRATE_AMMO
me.x, me.y = tanks.tile_center(1, 1)
g.crates[0][0], g.crates[0][1] = tanks.tile_center(20, 10)
assert crates_after(7) == 1 and crates_after(1.1) == 0
assert crates_after(5.7) == 0 and crates_after(0.4) == 2

# ---- slow frames: the same time passes, and one key press stays one
for frame_time in (1 / 120, 1 / 30, 1 / 12):
    g.now, g.state, g.timer = 0.0, "play", 0.0
    for _ in range(round(1 / frame_time)):
        g.advance(frame_time)
    assert abs(g.now - 1.0) < 0.01, frame_time
g.paused = False
g.pads["kb1"].pressed = {"start"}
g.advance(1 / 10)
assert g.paused, "Enter in a slow frame pauses once, not on and off again"
g.paused = False
me.ammo = 0
me.x, me.y = g.crates[0][:2]
crates_after(0.05)
seen = set()
for _ in range(60):
    me.ammo, g.crates = 7, [[me.x, me.y, 5.0, 0.0]]
    crates_after(0.05)
    seen.add(me.ammo - 7)
assert seen == set(tanks.CRATE_AMMO), "a crate adds 10 or 12 to what is left"
me.ammo = 17
g.pickups = [[me.x, me.y, 5.0]]
g.update_pickups(1 / 60)
assert me.ammo == 17 + tanks.AMMO_DROP
g.crates = [[me.x, me.y, 5.0, 0.0]]
crates_after(0.05)
assert me.ammo == tanks.MAX_AMMO, "never above the maximum"
for amount in (0, 8, 17, 24):
    me.ammo = amount
    g.draw()
    if shots:
        pygame.image.save(g.screen.s, os.path.join(shots, f"ammo{amount}.png"))
print("crates and pace ok")
# ---- touch controls: the page's state in, menus, pause and the math break by finger
g.to_lobby()
g.mode, g.players = 'versus', []
g.settings.math = False
assert 'touch' not in g.pads and not g.touch_buttons()
g.read_touch("")
assert 'touch' not in g.pads, "no finger, no touch controls"


def touch_frame(state="0,0,0,0,,", tap=None):
    g.read_touch(state)
    if tap:
        g.pointer(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=tap, button=1))
    for pad in g.pads.values():
        pad.poll(pygame.key.get_pressed())
    g.update(1 / 60)
    g.draw()


def shot(name):
    if shots:
        pygame.image.save(g.screen.s, os.path.join(shots, f"touch_{name}.png"))


touch_frame()
shot("lobby")
touch_frame(tap=g.lobby_card(2).center)
assert [p.pad_id for p in g.players] == ['touch'] and g.wanted_touch() == ''
touch_frame()
touch_frame(tap=g.lobby_card(0).center)
assert not g.players, "a tap on the own card leaves"
touch_frame()
touch_frame(tap=g.touch_buttons()['y'][1].center)
assert g.mode == 'coop'
g.mode = 'versus'     # practice: no waves that fill up the shells
touch_frame()
touch_frame(tap=g.touch_buttons()['start'][1].center)
assert g.state == 'countdown' and g.players[0].pad_id == 'touch', "start joins and starts"
g.state, g.timer = 'play', 0.0
t = g.players[0].tank
for r in range(1, tanks.ROWS - 1):
    for c in range(1, tanks.COLS - 1):
        g.arena.grid[r][c] = tanks.EMPTY
x, ammo = t.x, t.ammo
t.angle = 0.0 if x < tanks.W / 2 else math.pi
for _ in range(30):
    touch_frame(f"{math.cos(t.angle):.3f},0,0,0,,")
assert abs(t.x - x) > 20 and t.ammo == ammo
touch_frame("0,0,0,0,f,")
assert t.ammo == ammo - 1, "a short tap fires"
for _ in range(60):
    touch_frame("0,0,0,-1,,")
assert abs(tanks.angle_diff(t.turret, -math.pi / 2)) < 0.1, "dragging fire aims"
assert g.wanted_touch() == 'play|'
t.special, t.special_charge = 'rocket', 2.0
assert g.wanted_touch() == f"play|~{tanks.SPECIAL_NAMES['rocket']}"
t.special_charge = 0.0
touch_frame("0,0,0,0,s,")
assert g.missiles, "the special button"
touch_frame("0,0,0,0,,start")
assert g.paused and g.wanted_touch() == ''
shot("pause")
touch_frame()
touch_frame(tap=g.touch_buttons()['start'][1].center)
assert not g.paused
g.quiz = tanks.Quiz(g.players)
touch_frame()
shot("quiz")
assert g.wanted_touch() == 'quiz' and all(r.right <= tanks.W - 230 for r in g.quiz_cards())
sl = g.quiz.slots[0]
touch_frame("0,0,0,0,," + " ".join(str(sl.answer)) + " ok")
assert sl.solved > 0, "the number keys answer"
g.quiz = None
touch_frame("0,0,0,0,,start")
touch_frame()
touch_frame(tap=g.touch_buttons()['b'][1].center)
assert g.state == 'lobby'
for who in range(4):
    g.players = [tanks.Player(i, 'touch' if i == 0 else 'kb1') for i in range(who + 1)]
    g.quiz = tanks.Quiz(g.players)
    narrow = min(g.quiz_cards(), key=lambda c: c.w)
    for _ in range(400):
        text = tanks.make_question()[0]
        assert len(g.wrap(text, g.quiz_font(narrow, text), narrow.w - 30)) <= (4 if who < 2 else 5), text
print("touch ok")

print("OK")
