#!/usr/bin/env python3
"""Model the trees, the race rider and the race scenery of V4 into art/. See make_art.py for the requirements.

Every shape gets its height from the distance to its edge, and light from the upper left; DEPTH near 0 keeps it flat, 1 would give
modelled, glossy shapes. The monsters themselves are drawn by make_figures.py.
"""
import math
import random

import cairocffi as cairo
import cv2
import numpy as np

from make_art import ART, Sheet, hexa, mix, noise, save

DEPTH = .05
LIGHT = np.float32([-0.5, -0.62, 0.6])
LIGHT /= np.linalg.norm(LIGHT)
HALF = LIGHT + np.float32([0, 0, 1])
HALF /= np.linalg.norm(HALF)


PAD = 1.5       # empty units around each figure, for what sticks out; the game knows about them


class Clay:
    def __init__(self, w, h=None, u=10):
        self.u, self.w, self.h = u, round((w + 2 * PAD) * u), round(((h or w) + 2 * PAD) * u)
        self.rgb = np.zeros((self.h, self.w, 3), np.float32)        # premultiplied
        self.a = np.zeros((self.h, self.w), np.float32)
        self.grain = noise(self.w, self.h, ((max(3, u), .5), (max(2, u // 3), .4), (1, .25)), 7)
        self.last = None

    # ---- shapes

    def mask(self, paint):
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, self.w, self.h)
        x = cairo.Context(s)
        x.scale(self.u, self.u)
        x.translate(PAD, PAD)
        x.set_line_cap(cairo.LINE_CAP_ROUND)
        x.set_line_join(cairo.LINE_JOIN_ROUND)
        x.set_source_rgba(1, 1, 1, 1)
        paint(x)
        s.flush()
        return np.frombuffer(s.get_data(), np.uint8).reshape(self.h, self.w, 4)[..., 3].astype(np.float32) / 255

    def put(self, m, col, puff=4.0, gloss=.18, tex=.10, drop=.42, clip=None, light=1.0, lift=.8):
        """Add a shape. puff: how far its roundness reaches in, in units; drop: how dark a shadow it throws on the shapes below."""
        col = np.float32(col)
        opacity = col[3] / 255 if len(col) > 3 else 1.0
        if clip is not None:
            m = m * clip
        r = max(1.5, puff * self.u)
        d = cv2.distanceTransform((np.pad(m, 1) > .5).astype(np.uint8), cv2.DIST_L2, 5)[1:-1, 1:-1]
        k = np.clip(d / r, 0, 1)
        z = np.sqrt(np.clip(1 - (1 - k) ** 2, 0, 1)) * r * lift
        z = cv2.GaussianBlur(z, (0, 0), max(.8, r * .12))
        gx, gy = cv2.Sobel(z, cv2.CV_32F, 1, 0) / 8, cv2.Sobel(z, cv2.CV_32F, 0, 1) / 8
        n = np.dstack([-gx, -gy, np.ones_like(z)])
        n /= np.linalg.norm(n, axis=2, keepdims=True)
        diff = np.clip(n @ LIGHT, 0, 1)
        spec = np.clip(n @ HALF, 0, 1) ** 28
        tone = np.clip((diff - .34) / .07, 0, 1)
        tone = tone * tone * (3 - 2 * tone)                         # lit or in the shade
        shade = ((.36 + .92 * diff) * DEPTH + (.80 + .21 * tone) * (1 - DEPTH)) * light * (1 + self.grain * tex * 3 * DEPTH)
        rgb = col[:3] / 255 * shade[..., None]
        rgb = rgb * np.float32([1, .985, .96]) + (1 - tone[..., None]) * np.float32([.0, .006, .018])      # warm light, cool shade
        rgb += spec[..., None] * gloss * DEPTH
        if drop and self.a.any():
            q = max(.5, min(1.6, puff * .5)) * self.u
            sh = cv2.GaussianBlur(cv2.warpAffine(m, np.float32([[1, 0, q * .55], [0, 1, q * .75]]), (self.w, self.h)), (0, 0), q * .6)
            self.rgb *= (1 - sh * drop * opacity * (.22 + .78 * DEPTH))[..., None]
        m = m * opacity
        self.rgb = self.rgb * (1 - m[..., None]) + rgb.clip(0, 1) * m[..., None]
        self.a = self.a + m * (1 - self.a)
        self.last = m
        return m

    def circle(self, x, y, r, col, **kw):
        return self.put(self.mask(lambda c: (c.arc(x, y, r, 0, math.tau), c.fill())), col, **{'puff': min(r, 7), **kw})

    def ellipse(self, x, y, w, h, col, turn=0.0, **kw):
        def paint(c):
            c.translate(x + w / 2, y + h / 2)
            c.rotate(turn)
            c.scale(w / 2, h / 2)
            c.arc(0, 0, 1, 0, math.tau)
            c.fill()
        return self.put(self.mask(paint), col, **{'puff': min(w, h, 14) / 2, **kw})

    def box(self, x, y, w, h, col, r=0.0, **kw):
        def paint(c):
            q = min(r, w / 2, h / 2)
            c.arc(x + w - q, y + q, q, -math.pi / 2, 0)
            c.arc(x + w - q, y + h - q, q, 0, math.pi / 2)
            c.arc(x + q, y + h - q, q, math.pi / 2, math.pi)
            c.arc(x + q, y + q, q, math.pi, 1.5 * math.pi)
            c.fill()
        return self.put(self.mask(paint), col, **{'puff': min(w, h, 8) / 2, **kw})

    def poly(self, pts, col, soft=.5, **kw):
        """A polygon with corners rounded by `soft`."""
        def paint(c):
            for p in pts:
                c.line_to(*p)
            c.close_path()
            c.fill_preserve()
            c.set_line_width(soft)
            c.stroke()
        return self.put(self.mask(paint), col, **{'puff': 3.0, **kw})

    def curve(self, pts, col, width, **kw):
        """A tube through the points."""
        def paint(c):
            c.set_line_width(width)
            c.move_to(*pts[0])
            if len(pts) == 2:
                c.line_to(*pts[1])
            else:
                for i in range(1, len(pts) - 1):
                    q = pts[i + 1] if i == len(pts) - 2 else ((pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2)
                    x0, y0 = c.get_current_point()
                    a, b = pts[i]
                    c.curve_to(x0 + (a - x0) * 2 / 3, y0 + (b - y0) * 2 / 3, q[0] + (a - q[0]) * 2 / 3, q[1] + (b - q[1]) * 2 / 3, *q)
            c.stroke()
        return self.put(self.mask(paint), col, **{'puff': width / 2, **kw})

    def flat(self, paint, col, clip=None, blur=0.0):
        """Paint without volume."""
        m = self.mask(paint)
        if blur:
            m = cv2.GaussianBlur(m, (0, 0), blur * self.u)
        m = m * (col[3] / 255 if len(col) > 3 else 1) * (self.a if clip is None else clip)
        self.rgb = self.rgb * (1 - m[..., None]) + np.float32(col[:3]) / 255 * m[..., None]

    def eye(self, x, y, r, col, glow=1.0):
        """A glowing eye: light around it, a hot middle."""
        yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32) / self.u - PAD
        d = np.hypot(xx - x, yy - y) / r
        c = np.float32(col) / 255
        self.rgb += (np.exp(-(d / 2.1) ** 2) * .34 * glow * self.a)[..., None] * c
        core = np.clip((1.05 - d) * 6, 0, 1)[..., None]
        self.rgb = self.rgb * (1 - core) + (c * .75 + .25 + np.clip(1 - d * 1.7, 0, 1)[..., None] * .5) * core
        self.rgb = np.minimum(self.rgb, 1)

    def look(self, x, y, r, dx=0.0, dy=0.0, white=(245, 245, 225), pupil=.45):
        """An eyeball with a pupil and a glint."""
        self.circle(x, y, r, white, gloss=.35, tex=0, drop=.5)
        self.flat(lambda c: (c.arc(x + dx * r, y + dy * r, r * pupil, 0, math.tau), c.fill()), (18, 10, 14))
        self.flat(lambda c: (c.arc(x + dx * r - r * .28, y + dy * r - r * .3, r * .17, 0, math.tau), c.fill()), (255, 255, 255, 230))

    # ---- result

    def pixels(self, ground=.30, edge=.75):
        """BGRA. Darker towards the feet, with a thin dark edge that lifts the figure off the ground."""
        a, rgb = self.a.copy(), self.rgb.copy()
        rows = np.where(a.max(axis=1) > .1)[0]
        ramp = np.clip((np.arange(self.h) - rows[0]) / max(1, rows[-1] - rows[0]), 0, 1).astype(np.float32)
        rgb *= (1.02 - ground * (.1 + .9 * DEPTH) * ramp ** 1.6)[:, None, None]
        if edge:
            k = max(3, round(self.u * .55) * 2 + 1)
            out = cv2.GaussianBlur(cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))), (0, 0), self.u * .16) * edge
            rgb += np.float32([.035, .04, .05]) * (out * (1 - a))[..., None]
            a = a + out * (1 - a)
        rgb = np.where(a[..., None] > 0, rgb / np.maximum(a[..., None], 1e-3), 0)
        return (np.dstack([rgb[..., ::-1], a]) * 255).clip(0, 255).astype(np.uint8)


# ---------------------------------------------------------------- the undead

# the monsters, elves, bosses, presents and gibs are in make_figures.py


def rider():
    c = Clay(38, 24)
    tyre, chrome, leather = (40, 40, 44), (206, 210, 222), (52, 44, 42)
    c.box(1, 9, 11, 6, tyre, 2.6)
    c.box(27, 9.2, 10, 5.6, tyre, 2.5)
    c.box(8, 8, 22, 8, (150, 30, 22), 3.5, gloss=.5)
    c.curve([(28, 3), (29, 12), (28, 21)], chrome, 1.5, gloss=.8)
    c.box(20, 9.2, 7, 5.6, chrome, 2.4, gloss=.9)
    c.ellipse(9.6, 4, 12.6, 16, leather, gloss=.35)
    for s in (-1, 1):
        c.curve([(17, 12 + s * 6), (23, 12 + s * 8.6), (28, 12 + s * 8)], leather, 3)
    for k, col in enumerate(((255, 104, 20), (255, 176, 40), (255, 236, 130))):
        r = 4.8 - k * 1.4
        c.poly([(16, 12 - r), (4 + k * 3.4, 11), (10, 12), (5 + k * 3.4, 14), (16, 12 + r)], col, .6, puff=1.4, light=1.35, tex=0, drop=.2)
    c.circle(18, 12, 4.3, (242, 236, 216))
    for s in (-1, 1):
        c.eye(20.2, 12 + s * 1.7, 1.1, (255, 110, 30), 1)
    return c


def tree(seed):
    c = Clay(36, 46)
    random.seed(seed + 11)
    c.curve([(18, 44), (17.6, 36), (18 + random.uniform(-1, 1), 26)], (112, 80, 50), 5.4, tex=.5)
    for s in (-1, 1):
        c.curve([(18, 34), (18 + s * 3, 30), (18 + s * 6, 25)], (104, 74, 46), 2.6, tex=.5)
        c.curve([(18, 43), (18 + s * 2.4, 44.4), (18 + s * 4, 44.8)], (96, 68, 42), 2)
    blobs = [(random.uniform(9.6, 26.4), random.uniform(10.5, 25), random.uniform(6.4, 9)) for _ in range(9)] + [(18, 16, 11)]
    blobs.sort(key=lambda b: -b[1])
    for x, y, r in blobs:
        c.circle(x, y, r, (52, 116, 50), tex=.5, puff=r, drop=.35)
    canopy = c.a.copy()
    for _ in range(620):        # leaves
        x, y, r = random.choice(blobs)
        g, q = random.uniform(0, math.tau), r * math.sqrt(random.random())
        a, b = x + math.cos(g) * q, y + math.sin(g) * q
        up = ((x - a) + (y - b)) / r * .5 + random.uniform(-.25, .25) + (20 - b) / 34
        col = mix(hexa('215226'), hexa('a8d85c'), min(1, max(0, .42 + up * .5)))
        c.flat(lambda k: (k.translate(a, b), k.rotate(g), k.scale(1.25, .62), k.arc(0, 0, 1, 0, math.tau), k.fill()), tuple(v * 255 for v in col[:3]) + (225,), clip=canopy)
    return c


def small(c, units):
    """Two pixels per unit, for what is never shown larger."""
    img = c.pixels(ground=.2).astype(np.float32)
    img[..., :3] *= img[..., 3:] / 255
    img = cv2.resize(img, (round(c.w / c.u * 2), round(c.h / c.u * 2)), interpolation=cv2.INTER_AREA)
    img[..., :3] = np.where(img[..., 3:] > 0, img[..., :3] * 255 / np.maximum(img[..., 3:], 1), 0)
    return img.clip(0, 255).astype(np.uint8)


def web():
    n = 160
    s = Sheet(n)
    x, random_ = s.x, random.Random(4)
    spokes = [i * math.tau / 10 + random_.uniform(-.12, .12) for i in range(10)]
    reach = [random_.uniform(70, 79) for _ in spokes]
    x.set_line_cap(cairo.LINE_CAP_ROUND)
    for off, col, w in ((2, (0, 0, 0, .35), 2.2), (0, (.93, .95, 1, .95), 1.7)):
        x.set_source_rgba(*col)
        x.set_line_width(w)
        for a, r in zip(spokes, reach):
            x.move_to(80 + off, 80 + off)
            x.line_to(80 + math.cos(a) * r + off, 80 + math.sin(a) * r + off)
        for k in (.2, .38, .56, .74, .92):
            for i in range(10):
                a, b = spokes[i], spokes[(i + 1) % 10] + (math.tau if i == 9 else 0)
                r0, r1, m = reach[i] * k, reach[(i + 1) % 10] * k, (a + b) / 2
                q = min(r0, r1) * .74
                x.move_to(80 + math.cos(a) * r0 + off, 80 + math.sin(a) * r0 + off)
                x.curve_to(80 + math.cos(m) * q + off, 80 + math.sin(m) * q + off, 80 + math.cos(m) * q + off, 80 + math.sin(m) * q + off,
                           80 + math.cos(b) * r1 + off, 80 + math.sin(b) * r1 + off)
        x.stroke()
    save('web.png', s.pixels())


def stains():
    """What is left of a monster: a grey splash that the game tints."""
    n = 112
    for i in range(3):
        rs = random.Random(20 + i)
        m = np.zeros((n, n), np.float32)
        cv2.ellipse(m, (56, 56), (22, 17), rs.uniform(0, 180), 0, 360, 1, -1)
        for _ in range(16):
            g, q = rs.uniform(0, math.tau), rs.uniform(14, 46)
            cv2.circle(m, (int(56 + math.cos(g) * q), int(56 + math.sin(g) * q)), int(rs.uniform(1.5, 8 - q / 9)), 1, -1)
        k = noise(n, n, ((18, .6), (7, .5), (2, .2)), 60 + i)
        m = np.clip((cv2.GaussianBlur(m, (0, 0), 3) + k * .55 - .3) * 4, 0, 1)
        relief = cv2.Sobel(cv2.GaussianBlur(m, (0, 0), 2), cv2.CV_32F, 1, 1) * 900 + 205 + k * 90
        save(f'stain{i}.png', np.dstack([relief, relief, relief, m * 185]).clip(0, 255).astype(np.uint8))


def race_ground():
    w, h = 2560, 1680
    n = noise(w, h, ((260, .5), (80, .3), (18, .18)), 31)
    fine = noise(w, h, ((9, .4), (3, .8), (1, .5)), 32)
    yy, xx = np.mgrid[0:h, 0:w]
    stripes = np.tanh(np.sin((xx + yy) * math.pi / 150) * 5) * .055
    img = np.float32([44, 112, 82]) * (1 + n * .42 + fine * .46 + stripes)[..., None]
    save('grass.jpg', img.clip(0, 255).astype(np.uint8))
    n = noise(512, 512, ((5, .3), (2, .8), (1, .9)), 33)
    save('asphalt.jpg', (np.float32([74, 69, 67]) * (1 + n * .55)[..., None]).clip(0, 255).astype(np.uint8))


if __name__ == '__main__':
    ART.mkdir(exist_ok=True)
    save('rider.png', rider().pixels(ground=.1))
    for i in range(4):
        save(f'tree{i}.png', small(tree(i), 36))
    for job in (web, stains, race_ground):
        job()
