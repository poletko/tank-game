#!/usr/bin/env python3
"""Paint the pictures of V4 into art/, with two pixels per game unit. Only needed to change them: the results are in git.

pip install cairocffi opencv-python-headless numpy, then: python3 tools/make_art.py
Light comes from the upper left everywhere; shadows are added by the game.
"""
import math
import pathlib
import random

import cairocffi as cairo
import cv2
import numpy as np

ART = pathlib.Path(__file__).resolve().parent.parent / 'art'
S = 80          # pixels per tile
TANKS = ['5fc84f', '3f8df5', 'f59327', 'd955cc', 'e8463f', 'ecc934']       # in the order of PLAYER_COLORS


def hexa(s, a=1.0):
    return tuple(int(s[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


def mix(p, q, k):
    return tuple(p[i] + (q[i] - p[i]) * k for i in range(3)) + (1.0,)


BLACK, WHITE = (0, 0, 0), (1, 1, 1)


class Sheet:
    def __init__(self, w, h=None):
        self.w, self.h = w, h or w
        self.surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.w, self.h)
        self.x = cairo.Context(self.surface)

    def pixels(self):
        """BGRA, not premultiplied."""
        self.surface.flush()
        a = np.frombuffer(self.surface.get_data(), np.uint8).reshape(self.h, self.w, 4).astype(np.float32)
        al = a[..., 3:4]
        a[..., :3] = np.where(al > 0, a[..., :3] * 255 / np.maximum(al, 1), 0)
        return a.clip(0, 255).astype(np.uint8)

    def lin(self, x0, y0, x1, y1, *stops):
        g = cairo.LinearGradient(x0, y0, x1, y1)
        for o, c in stops:
            g.add_color_stop_rgba(o, *c)
        self.x.set_source(g)

    def rad(self, cx, cy, r, *stops, fx=0, fy=0):
        g = cairo.RadialGradient(cx + fx, cy + fy, 0, cx, cy, r)
        for o, c in stops:
            g.add_color_stop_rgba(o, *c)
        self.x.set_source(g)

    def rr(self, a, b, w, h, r):
        x, r = self.x, min(r, w / 2, h / 2)
        x.new_sub_path()
        x.arc(a + w - r, b + r, r, -math.pi / 2, 0)
        x.arc(a + w - r, b + h - r, r, 0, math.pi / 2)
        x.arc(a + r, b + h - r, r, math.pi / 2, math.pi)
        x.arc(a + r, b + r, r, math.pi, 1.5 * math.pi)
        x.close_path()

    def fill(self, col, a=None):
        self.x.set_source_rgba(*(col if a is None else col[:3] + (a,)))
        self.x.fill()

    def dot(self, cx, cy, r, col=None):
        self.x.new_sub_path()
        self.x.arc(cx, cy, r, 0, math.tau)
        if col:
            self.fill(col)


def save(name, img, **kw):
    path = ART / name
    cv2.imwrite(str(path), img, [cv2.IMWRITE_JPEG_QUALITY, 84] if name.endswith('jpg') else [cv2.IMWRITE_PNG_COMPRESSION, 9])
    print(f"{path.stat().st_size // 1024:>6} KB  {name}")


def noise(w, h, bands, seed):
    rs = np.random.default_rng(seed)
    n = np.zeros((h, w), np.float32)
    for q, k in bands:
        t = cv2.resize(rs.random((h // q + 3, w // q + 3), np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
        n += (t - .5) * k
    return n


def bump(n, sigma, k):
    b = cv2.GaussianBlur(n, (0, 0), sigma)
    return (cv2.Sobel(b, cv2.CV_32F, 1, 0) + cv2.Sobel(b, cv2.CV_32F, 0, 1)) * k


def textured(img, n, k):
    out = img.astype(np.float32)
    out[..., :3] *= 1 + n[..., None] * k
    return out.clip(0, 255).astype(np.uint8)


def ground():
    w, h = 2560, 1680
    n = noise(w, h, ((200, .5), (60, .26), (16, .13), (4, .08), (1, .05)), 5)
    img = np.float32([58, 84, 106]) * (1 + n[..., None] * .62) + bump(n, 1.3, 62)[..., None]
    patch = np.clip((noise(w, h, ((230, 1.0), (70, .5), (18, .35), (5, .22)), 11) + .02) * 4.2, 0, 1)[..., None]
    fine = noise(w, h, ((7, .5), (2, .7), (1, .5)), 13)
    grass = np.float32([46, 106, 84]) * (1 + n[..., None] * .5 + fine[..., None] * .42)
    img = (img * (1 - patch * .82) + grass * patch * .82).clip(0, 255).astype(np.uint8)
    s = Sheet(w, h)
    random.seed(8)
    for _ in range(420):        # pebbles
        a, b, r = random.random() * w, random.random() * h, random.uniform(2, 6.5)
        s.dot(a + r * .5, b + r * .6, r, (0, 0, 0, .35))
        s.x.save()
        s.x.translate(a, b)
        s.x.rotate(random.random() * 3)
        s.x.scale(1, random.uniform(.6, .9))
        s.dot(0, 0, r)
        s.x.restore()
        c = mix(hexa('8d8475'), WHITE, random.uniform(0, .2))
        s.rad(a, b, r * 1.3, (0, mix(c, WHITE, .35)), (1, mix(c, BLACK, .45)), fx=-r * .4, fy=-r * .4)
        s.x.fill()
    for _ in range(900):        # blades of grass where it is green
        a, b = random.randrange(w), random.randrange(20, h)
        if patch[b, a, 0] > .75:
            for _ in range(4):
                s.x.move_to(a, b)
                s.x.rel_curve_to(0, -5, random.uniform(-4, 4), -9, random.uniform(-8, 8), random.uniform(-14, -9))
                s.x.set_source_rgba(*mix(hexa('55792f'), hexa('a9cf62'), random.random())[:3], .8)
                s.x.set_line_width(1.6)
                s.x.stroke()
    p = s.pixels().astype(np.float32)
    a = p[..., 3:] / 255
    save('ground.jpg', (img * (1 - a) + p[..., :3] * a).clip(0, 255).astype(np.uint8))


def steel():
    for i in range(3):
        s = Sheet(S)
        s.rr(0, 0, S, S, 6)
        s.lin(0, 0, S, S, (0, hexa('c3cdd6')), (.5, hexa('7d8a97')), (1, hexa('434d58')))
        s.x.fill()
        s.rr(5, 5, S - 10, S - 10, 5)
        s.lin(0, 0, S, S, (0, hexa('78848f')), (1, hexa('95a2ae')))
        s.x.fill()
        s.rr(15, 15, S - 30, S - 30, 7)
        s.lin(0, 15, 0, S - 15, (0, hexa('4e5a66')), (.12, hexa('66737f')), (1, hexa('8d9aa6')))
        s.x.fill()
        if i:                   # a groove or a warning plate, for variety
            for k in range(3):
                s.rr(24, 27 + k * 10, S - 48, 4.5, 2)
                s.fill(hexa('39434d', .75))
        for a in (10, S - 10):
            for b in (10, S - 10):
                s.dot(a + 1, b + 1.5, 4.2, (0, 0, 0, .4))
                s.dot(a, b, 3.6)
                s.rad(a, b, 4, (0, hexa('f2f6fa')), (1, hexa('55616d')), fx=-1.2, fy=-1.2)
                s.x.fill()
        save(f'steel{i}.png', textured(s.pixels(), noise(S, S, ((30, .5), (9, .3), (2, .2)), 20 + i), .28))


def thin_steel():
    """The outer wall, half a tile thick: along the top and bottom, along the sides, and the corners."""
    for name, w, h in (('end', S, S // 2), ('side', S // 2, S), ('corner', S // 2, S // 2)):
        s = Sheet(w, h)
        s.rr(0, 0, w, h, 5)
        s.lin(0, 0, w, h, (0, hexa('c3cdd6')), (.5, hexa('7d8a97')), (1, hexa('434d58')))
        s.x.fill()
        s.rr(4, 4, w - 8, h - 8, 4)
        s.lin(0, 0, w, h, (0, hexa('74808b')), (1, hexa('93a0ac')))
        s.x.fill()
        if name != 'corner':
            a, b = (20, 13) if name == 'end' else (13, 20)
            s.rr(a, b, w - 2 * a, h - 2 * b, 5)
            s.lin(0, b, 0, h - b, (0, hexa('4e5a66')), (.2, hexa('66737f')), (1, hexa('8d9aa6')))
            s.x.fill()
        for a, b in {'end': ((11, 20), (69, 20)), 'side': ((20, 11), (20, 69)), 'corner': ((20, 20),)}[name]:
            s.dot(a + 1, b + 1.5, 4.2, (0, 0, 0, .4))
            s.dot(a, b, 3.6)
            s.rad(a, b, 4, (0, hexa('f2f6fa')), (1, hexa('55616d')), fx=-1.2, fy=-1.2)
            s.x.fill()
        save(f'steel_{name}.png', textured(s.pixels(), noise(w, h, ((30, .5), (9, .3), (2, .2)), 25), .28))


def bricks():
    for i in range(3):
        for cracked in (1, 0):
            random.seed(40 + i)
            s = Sheet(S)
            s.x.rectangle(0, 0, S, S)
            s.fill(hexa('6b5347'))
            for j in range(4):
                for k in range(-1, 3):
                    u, v = k * 40 + (20 if j % 2 else 0), j * 20
                    u0, u1 = max(u, 0), min(u + 40, S)
                    if u1 - u0 < 4:
                        continue
                    q = random.uniform(-.2, .2)
                    c = mix(hexa('c4583a'), BLACK if q < 0 else hexa('ffb37d'), abs(q) * 1.5)
                    s.rr(u0 + (1.5 if u0 == u else 0), v + 1.5, u1 - u0 - (1.5 if u0 == u else 0) - (1.5 if u1 == u + 40 else 0), 17, 2.5)
                    s.lin(0, v, 0, v + 20, (0, mix(c, hexa('ffe0c2'), .42)), (.2, c), (.75, mix(c, BLACK, .12)), (1, mix(c, BLACK, .45)))
                    s.x.fill()
            s.x.rectangle(0, 0, S, 2)       # the lit upper edge
            s.fill((1, .9, .8, .35))
            if cracked:
                s.x.rectangle(0, 0, S, S)
                s.fill((0, 0, 0, .3))
                for _ in range(4):
                    a, b, g = random.uniform(15, 65), random.uniform(15, 65), random.uniform(0, 6.28)
                    pts = [(a, b)]
                    for _ in range(4):
                        g += random.uniform(-.8, .8)
                        a, b = a + math.cos(g) * 11, b + math.sin(g) * 11
                        pts.append((a, b))
                    for off, col, wd in ((1.3, (1, .75, .6, .3), 2.2), (0, (.1, .04, .03, .95), 2.8)):
                        s.x.move_to(pts[0][0] + off, pts[0][1] + off)
                        for p in pts[1:]:
                            s.x.line_to(p[0] + off, p[1] + off)
                        s.x.set_source_rgba(*col)
                        s.x.set_line_width(wd)
                        s.x.stroke()
                for _ in range(3):          # pieces broken out
                    a, b = random.uniform(8, 72), random.uniform(8, 72)
                    s.x.move_to(a, b)
                    for g in range(5):
                        s.x.line_to(a + math.cos(g * 1.26) * random.uniform(4, 9), b + math.sin(g * 1.26) * random.uniform(4, 9))
                    s.fill((.13, .07, .05, .9))
            save(f'brick{1 - cracked}{i}.png', textured(s.pixels(), noise(S, S, ((20, .4), (5, .3), (1, .3)), 30 + i), .4))


def bushes():
    n = S + 24
    for i in range(4):
        random.seed(70 + i)
        s = Sheet(n)
        ox, oy = random.uniform(-9, 9), random.uniform(-9, 9)       # every bush grows a little differently
        for level in range(6):
            reach = 47 - level * 6
            for _ in range(58 - level * 5):
                g, q = random.uniform(0, math.tau), reach * math.sqrt(random.random())
                a, b = n / 2 + math.cos(g) * q + (ox - 7) * level / 5, n / 2 + math.sin(g) * q + (oy - 8) * level / 5
                size = random.uniform(7, 11) - level * .5
                turn = g + random.uniform(-.8, .8)
                c = mix(hexa('1a4423'), hexa('8fc24c'), min(1, max(0, level / 6.2 + random.uniform(-.16, .2) - (b - n / 2) / 300)))
                s.x.save()
                s.x.translate(a, b)
                s.x.rotate(turn)
                s.x.move_to(-size, 0)
                s.x.curve_to(-size * .3, -size * .75, size * .5, -size * .6, size * 1.1, 0)
                s.x.curve_to(size * .5, size * .6, -size * .3, size * .75, -size, 0)
                s.fill(c)
                s.x.move_to(-size * .8, 0)
                s.x.line_to(size * .8, 0)
                s.x.set_source_rgba(*mix(c, WHITE, .3)[:3], .5)
                s.x.set_line_width(1)
                s.x.stroke()
                s.x.restore()
        save(f'bush{i}.png', s.pixels())


def water():
    """A strip of frames that repeat in time and in both directions, each covering two tiles by two."""
    frames, n = 16, 2 * S
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) * (math.tau / n)
    rs = np.random.default_rng(3)
    waves = [(int(a), int(b), rs.uniform(0, math.tau), int(c)) for a, b, c in
             ((1, 2, 1), (2, -1, 1), (-2, 2, 1), (3, 1, -1), (1, -3, 1), (-3, -2, 1), (4, 1, 1), (-1, 4, -1))]
    strip = []
    for f in range(frames):
        t = math.tau * f / frames
        dx = sum(np.sin(a * xx + b * yy + p + c * t) for a, b, p, c in waves[:4]) * .35
        dy = sum(np.cos(a * xx + b * yy + p + c * t) for a, b, p, c in waves[4:]) * .35
        v = sum(np.sin(a * (xx + dx) + b * (yy + dy) + p + c * t) for a, b, p, c in waves) / len(waves)
        line = cv2.GaussianBlur(np.clip(1 - np.abs(v) * 4.2, 0, 1) ** 3, (0, 0), 1.6, borderType=cv2.BORDER_REPLICATE)      # caustics: bright where the waves cancel out
        img = np.float32([136, 98, 26]) * (1 + v[..., None] * .5) + line[..., None] * np.float32([66, 74, 50])
        strip.append(img.clip(0, 255).astype(np.uint8))
    save('water.jpg', np.hstack(strip))


def tanks():
    for i, name in enumerate(TANKS):
        col = hexa(name)
        dark, deep, light = mix(col, BLACK, .42), mix(col, BLACK, .68), mix(col, WHITE, .42)
        for phase in range(4):
            s = Sheet(80)
            for side in (-1, 1):
                y = 40 + side * 27
                s.rr(2, y - 10.5, 76, 21, 8)
                s.lin(0, y - 10.5, 0, y + 10.5, (0, hexa('6d7780')), (.3, hexa('3a4148')), (1, hexa('15181b')))
                s.x.fill()
                for k in range(-1, 11):     # links of the track
                    a = k * 8 - phase * 2 + 3
                    if 3 < a < 73:
                        s.x.rectangle(a, y - 9.5, 2.4, 19)
                        s.fill((0, 0, 0, .55))
                        s.x.rectangle(a + 2.4, y - 9.5, 1.3, 19)
                        s.fill((1, 1, 1, .16))
            s.rr(6, 18, 68, 44, 9)          # hull
            s.lin(0, 18, 0, 62, (0, light), (.18, col), (.62, mix(col, BLACK, .16)), (1, deep))
            s.x.fill_preserve()
            s.x.set_source_rgba(*mix(col, BLACK, .8)[:3], .75)
            s.x.set_line_width(1.6)
            s.x.stroke()
            s.x.move_to(56, 20)             # sloped front armour
            s.x.line_to(72, 27)
            s.x.line_to(72, 53)
            s.x.line_to(56, 60)
            s.x.close_path()
            s.lin(56, 0, 73, 0, (0, (1, 1, 1, .08)), (1, (1, 1, 1, .42)))
            s.x.fill()
            s.rr(10, 25, 17, 30, 4)         # engine deck
            s.fill(deep)
            for k in range(4):
                s.rr(12.5, 28 + k * 6.6, 12, 3.4, 1.5)
                s.fill(hexa('12161a'))
            for y in (20.5, 57):            # lit strips along the sides
                s.rr(30, y, 24, 2.6, 1.3)
                s.fill(mix(col, WHITE, .72))
            for y in (27, 53):
                s.dot(70, y, 3.6, (1, .95, .7, .4))
                s.dot(70, y, 2.2, hexa('fffbe6'))
            save(f'tank{i}{phase}.png', s.pixels())
        s = Sheet(120)
        s.rr(64, 55, 42, 10, 3)             # barrel
        s.lin(0, 55, 0, 65, (0, mix(col, WHITE, .5)), (.35, mix(col, BLACK, .15)), (1, mix(col, BLACK, .72)))
        s.x.fill()
        s.rr(82, 54, 7, 12, 2)
        s.fill(dark)
        s.rr(100, 52, 12, 16, 3.5)          # muzzle brake
        s.lin(0, 52, 0, 68, (0, hexa('b9c2ca')), (.4, hexa('59636c')), (1, hexa('1e2328')))
        s.x.fill()
        for a in (103.5, 107.5):
            s.x.rectangle(a, 54, 1.6, 12)
            s.fill((0, 0, 0, .6))
        s.x.move_to(36, 50)                 # turret: an angular modern shape
        for p in ((44, 41), (66, 41), (79, 51), (79, 69), (66, 79), (44, 79), (36, 70)):
            s.x.line_to(*p)
        s.x.close_path()
        s.x.set_line_join(cairo.LINE_JOIN_ROUND)
        s.lin(48, 38, 66, 82, (0, light), (.3, col), (.7, mix(col, BLACK, .24)), (1, deep))
        s.x.fill_preserve()
        s.x.set_source_rgba(*mix(col, BLACK, .82)[:3], .8)
        s.x.set_line_width(1.8)
        s.x.stroke()
        s.x.move_to(45, 44)                 # its upper plate
        for p in ((64, 44), (73, 53), (73, 58), (45, 58), (41, 53)):
            s.x.line_to(*p)
        s.x.close_path()
        s.lin(0, 44, 0, 58, (0, (1, 1, 1, .42)), (1, (1, 1, 1, 0)))
        s.x.fill()
        s.dot(53.7, 64, 8.4, mix(col, BLACK, .6))
        s.dot(53, 63, 7.4)
        s.rad(53, 63, 8, (0, mix(col, WHITE, .55)), (1, mix(col, BLACK, .35)), fx=-2.6, fy=-2.6)
        s.x.fill()
        s.rr(67, 56.5, 8, 7, 2)             # sight
        s.fill(hexa('10202a'))
        s.rr(68.5, 58, 5, 4, 1.5)
        s.fill(hexa('8df0ff'))
        save(f'turret{i}.png', s.pixels())


def crates():
    def box(edge, fill0, fill1):
        s = Sheet(60)
        s.rr(1, 1, 58, 58, 9)
        s.lin(0, 0, 60, 60, (0, mix(edge, WHITE, .5)), (.5, edge), (1, mix(edge, BLACK, .5)))
        s.x.fill()
        s.rr(6, 6, 48, 48, 6)
        s.lin(0, 6, 0, 54, (0, fill0), (1, fill1))
        s.x.fill()
        return s
    s = box(hexa('8a9aa8'), hexa('c98d47'), hexa('80501f'))
    for k in (1, 2):
        s.x.rectangle(6, 6 + k * 16 - 1, 48, 2)
        s.fill((0, 0, 0, .38))
        s.x.rectangle(6, 6 + k * 16 + 1, 48, 1)
        s.fill((1, .9, .7, .25))
    for q in (-12, 0, 12):
        a = 30 + q
        s.rr(a - 5.5, 13.5, 11, 35, 5.5)
        s.fill((0, 0, 0, .35))
        s.rr(a - 4.5, 13, 9, 34, 4.5)
        s.lin(a - 4.5, 0, a + 4.5, 0, (0, hexa('ffd05c')), (.35, hexa('fff3c4')), (1, hexa('b06e12')))
        s.x.fill()
        s.x.rectangle(a - 4.5, 25, 9, 2)
        s.fill((.4, .2, 0, .5))
    save('crate.png', s.pixels())
    for name, c in (('rocket', 'ff5a3c'), ('mortar', 'ffaa32'), ('tesla', '6ed2ff')):
        c = hexa(c)
        save(f'box_{name}.png', box(c, hexa('323c4c'), hexa('151b26')).pixels())


def effects():
    """Fire and smoke as soft puffs; the game tints, sizes and adds them."""
    n = 128
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    d = np.hypot(xx - n / 2 + .5, yy - n / 2 + .5) / (n / 2)
    save('glow.png', cv2.cvtColor((np.clip(1 - d, 0, 1) ** 2 * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR))
    for i in range(3):
        k = noise(n, n, ((34, .9), (15, .5), (6, .22)), 90 + i)
        body = np.clip((1 - d * 1.12 + k * .75) * 1.7, 0, 1)
        hot = np.clip(body * 1.5 - d * .9 + k * .5, 0, 1)
        img = np.stack([hot ** 3 * 170, body * 40 + hot ** 1.6 * 200, np.clip(body * 190 + hot * 90, 0, 255)], -1) * np.clip((1 - d) * 4, 0, 1)[..., None]
        save(f'fire{i}.png', img.clip(0, 255).astype(np.uint8))
        a = np.clip((1 - d * 1.1 + k * .8) * 1.5, 0, 1) * np.clip((1 - d) * 3.5, 0, 1)
        shade = 118 - bump(k, 5, 150) - (yy - n / 2) * .4
        save(f'smoke{i}.png', np.dstack([shade * 1.02, shade, shade * .97, a * 215]).clip(0, 255).astype(np.uint8))
    for name, n in (('small', 40), ('big', 136)):
        yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
        d = np.hypot(xx - n / 2 + .5, yy - n / 2 + .5) / (n / 2)
        k = noise(n, n, ((max(6, n // 7), .7), (5, .4), (2, .3)), 100)
        a = np.clip((1 - d + k * .55) * 1.6, 0, 1) * np.clip((1 - d) * 4, 0, 1)
        save(f'scorch_{name}.png', np.dstack([np.full((n, n), v) for v in (16, 19, 24)] + [a * (205 if name == 'big' else 120)]).clip(0, 255).astype(np.uint8))


if __name__ == '__main__':
    ART.mkdir(exist_ok=True)
    for job in (ground, steel, thin_steel, bricks, bushes, water, tanks, crates, effects):
        job()
