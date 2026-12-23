#!/usr/bin/env python3
"""Model the monsters, elves, bosses, trees and the race scenery of V4 into art/. See make_art.py for the requirements.

Every shape gets its height from the distance to its edge, and light from the upper left. The user wanted the figures rather flat, so
the light only makes two calm tones with a soft border between them, without shine; DEPTH = 1 would give modelled, glossy ones.
Coordinates are the ones of the flat sprites of V3, in game units; U is the number of pixels per unit in the files.
"""
import math
import random
import sys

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

def mummy():
    c = Clay(34)
    band, dark = (226, 208, 160), (150, 128, 88)
    c.box(2, 14.6, 10, 5, band, 2.5)
    c.box(22, 14.6, 10, 5, band, 2.5)
    body = c.ellipse(8, 12.5, 18, 20, band)
    for y, t in ((18.5, 1.4), (22.5, -1.2), (26.5, 1.3), (30, -.8)):
        c.curve([(7, y), (17, y + t), (27, y - t)], band, 3.1, clip=body, drop=.6, tex=.2)
    for x in (4, 7.5, 26.5, 30):
        c.flat(lambda k: (k.set_line_width(.5), k.move_to(x - .4, 14.6), k.line_to(x + .5, 19.6), k.stroke()), (110, 88, 55, 170))
    head = c.circle(17, 11, 8.3, band)
    for y, t in ((4.6, .9), (7.4, -.8), (16.6, .9)):
        c.curve([(8, y), (17, y + t), (26, y - t)], band, 3, clip=head, drop=.6, tex=.2)
    c.box(9.6, 8.9, 14.8, 4.6, (32, 22, 14), 2.2, puff=1, gloss=0, light=.6)
    c.curve([(24, 6), (28.5, 4.4), (30.5, 7.5)], dark, 1.6)      # a loose end
    c.eye(13.8, 11.2, 1.5, (255, 200, 50))
    c.eye(20.2, 11.2, 1.5, (255, 200, 50))
    return c


def zombie():
    c = Clay(34)
    skin, shirt, dark, hair = (128, 172, 92), (66, 86, 140), (36, 46, 78), (52, 70, 38)
    c.box(1, 16.6, 11, 5, skin, 2.5)
    c.box(22, 13.6, 11, 5, skin, 2.5)
    c.box(9, 26, 6.6, 7, (58, 50, 46), 2)
    c.box(18.4, 26, 6.6, 7, (58, 50, 46), 2)
    body = c.poly([(9, 16), (25, 16), (26, 28.5), (23, 27), (20.5, 30), (17.5, 27.4), (14, 30.2), (11.5, 27.5), (8, 29)], shirt, 2.2, puff=5)
    c.box(7, 15.6, 6.5, 6, shirt, 2.6, clip=None)
    c.box(20.5, 14.4, 6.5, 6, shirt, 2.6)
    c.poly([(15, 17), (19.5, 17), (17.4, 25)], dark, .6, puff=1.2, clip=body)
    c.poly([(20, 22), (23, 21.4), (22.6, 25)], skin, .6, puff=1, clip=body)      # a tear in the shirt
    c.circle(17, 11, 8.3, skin)
    for x, y, r in ((11.6, 5.6, 3), (15.2, 3.7, 3), (19, 3.7, 2.8), (22.2, 5.4, 2.6)):
        c.circle(x, y, r, hair, tex=.3)
    c.look(13.6, 10.4, 2.7, .2, .1)
    c.look(20.3, 11.3, 2.0, -.2, .2)
    c.curve([(12.6, 15.7), (17, 16.7), (21.4, 14.9)], (62, 22, 24), 1.5, gloss=0, drop=0)
    for x, y in ((14.6, 15.7), (18.6, 15.8)):
        c.box(x, y, 1.1, 1.3, (238, 232, 200), .2, drop=0)
    for i in range(3):          # stitches
        c.flat(lambda k: (k.set_line_width(.42), k.move_to(22.4 + i * .8, 7.2 + i * 1.1), k.line_to(23.9 + i * .5, 6.6 + i * 1.1), k.stroke()), (50, 26, 24, 230))
    return c


def vampire():
    c = Clay(34)
    cape, lining, skin = (46, 34, 62), (172, 24, 40), (232, 224, 236)
    c.poly([(17, 8), (25, 13), (32, 32), (27.5, 30.6), (24, 32.4), (17, 31), (10, 32.4), (6.5, 30.6), (2, 32), (9, 13)], cape, 1, puff=4)
    c.poly([(17, 15), (23.5, 31.4), (17, 30.4), (10.5, 31.4)], lining, .6, puff=3)
    for x in (13.4, 20.6):
        c.flat(lambda k: (k.set_line_width(.7), k.move_to(17 + (x - 17) * .4, 18), k.line_to(x, 30.6), k.stroke()), (90, 8, 22, 150), blur=.12)
    c.poly([(15, 16.5), (19, 16.5), (19.6, 24), (17, 26.4), (14.4, 24)], (244, 244, 248), .5, puff=1.6)
    c.poly([(17, 18), (13.4, 16.2), (13.4, 20)], (30, 24, 40), .4, puff=1)
    c.poly([(17, 18), (20.6, 16.2), (20.6, 20)], (30, 24, 40), .4, puff=1)
    for s in (-1, 1):           # the collar
        c.poly([(17 + s * 11, 2.6), (17 + s * 12.4, 16), (17 + s * 5, 14.6)], cape, .8, puff=1.6)
        c.poly([(17 + s * 10, 4.8), (17 + s * 10.9, 14.6), (17 + s * 5, 13.6)], lining, .6, puff=1.5)
        c.poly([(17 + s * 6.4, 9.4), (17 + s * 9.6, 7), (17 + s * 6.6, 12.6)], skin, .5, puff=1)
    c.circle(17, 11, 7.2, skin)
    c.poly([(9.7, 11), (10.4, 5), (17, 2.4), (23.6, 5), (24.3, 11), (21.4, 7), (17, 8.8), (12.6, 7)], (28, 22, 34), .8, puff=2, gloss=.5)
    c.eye(14, 11.4, 1.45, (255, 40, 40))
    c.eye(20, 11.4, 1.45, (255, 40, 40))
    c.curve([(13.8, 15), (17, 15.9), (20.2, 15)], (90, 14, 26), .7, gloss=0, drop=0)
    for x in (15, 19):
        c.poly([(x - .7, 15.3), (x + .7, 15.3), (x, 17.5)], (255, 255, 255), .15, puff=.5, drop=.3)
    return c


def ghost():
    c = Clay(34)
    pale = (214, 228, 255, 214)

    def paint(k):
        k.move_to(6.5, 27)
        k.curve_to(5, 5, 11, 2.6, 17, 2.6)
        k.curve_to(23, 2.6, 29, 5, 27.5, 27)
        for i in range(4):
            x = 27.5 - i * 5.25
            k.curve_to(x - .6, 31.4 if i % 2 else 32, x - 3.2, 31.2, x - 2.6 - .02, 27.4)
            k.curve_to(x - 3.4, 25.8, x - 4.6, 25.8, x - 5.25, 27)
        k.close_path()
        k.fill()
    c.put(c.mask(paint), pale, puff=9, gloss=.35, tex=.03, light=1.12)
    for s in (-1, 1):
        c.ellipse(17 + s * 11.4 - 3, 14.4, 6, 5.4, pale, puff=2.7, gloss=.3, tex=.03, light=1.1, drop=.15)
    yy, xx = np.mgrid[0:c.h, 0:c.w].astype(np.float32) / c.u - PAD       # light from inside, fading out at the hem
    c.rgb = np.minimum(1, c.rgb + (np.exp(-(((xx - 17) / 8) ** 2 + ((yy - 15) / 9) ** 2)) * .22 * c.a)[..., None] * np.float32([.6, .85, 1]))
    fade = np.clip((36 - yy) / 11, .3, 1)
    c.a *= fade
    c.rgb *= fade[..., None]
    for x, y, w, h in ((11.2, 9, 4.4, 6.6), (18.4, 9, 4.4, 6.6), (14.6, 17.4, 4.8, 5.8)):
        c.flat(lambda k: (k.translate(x + w / 2, y + h / 2), k.scale(w / 2, h / 2), k.arc(0, 0, 1, 0, math.tau), k.fill()), (16, 18, 48, 240), blur=.12)
    for x in (13.4, 20.6):
        c.eye(x, 12.6, .75, (120, 220, 255), .8)
    return c


# ---------------------------------------------------------------- Santa's elves

def elf(kind):
    c = Clay(28)
    skin, cheek = (250, 206, 172), (240, 132, 122)
    fur, red, green = (246, 246, 248), (216, 42, 52), (48, 158, 72)

    def legs(stocking, shoe):
        for x in (9, 15):
            c.box(x, 20, 4, 6, stocking, 1.5)
        for x in (7, 14.4):
            c.ellipse(x, 24, 6.8, 3.6, shoe, gloss=.4)

    def body(coat, arms=True):
        if arms:
            for s in (-1, 1):
                c.box(14 + s * 7 - 3, 15, 6, 3.8, coat, 1.9)
                c.circle(14 + s * 9.4, 17, 1.9, skin)
        return c.box(8, 14.2, 12, 10, coat, 4.2, puff=4.5)

    def face(ears=True, y=11):
        if ears:
            for s in (-1, 1):
                c.poly([(14 + s * 4.6, y - 1.4), (14 + s * 10.6, y - 4), (14 + s * 4.8, y + 2)], skin, .8, puff=1.2)
        c.circle(14, y, 5.5, skin)
        for s in (-1, 1):
            c.flat(lambda k: (k.arc(14 + s * 3.3, y + 1.9, 1.4, 0, math.tau), k.fill()), cheek + (150,), blur=.35)
            c.look(14 + s * 2, y - .2, 1.25, 0, .1, (255, 255, 255), .62)
        c.circle(14, y + 1.2, .9, (246, 178, 148), drop=.3)
        c.curve([(12.2, y + 3), (14, y + 3.8), (15.8, y + 3)], (150, 44, 48), .55, gloss=0, drop=0)

    def hat(tip, col, bob=None):
        c.poly([(8.4, 8), (19.6, 8), tip], col, 1.6, puff=3.2)
        c.box(7.6, 6.5, 12.8, 3, fur, 1.5, tex=.07)
        if bob:
            c.circle(tip[0], tip[1] + .4, 1.8, bob, gloss=.4)

    if kind == 'elf':
        legs(red, (44, 112, 54))
        body(green)
        c.box(8, 18.9, 12, 2.2, (58, 38, 26), .6)
        c.box(12.3, 18.4, 3.4, 3.2, (240, 196, 66), .6, gloss=.6)
        face()
        hat((23.2, 2.2), green, (250, 206, 70))
    elif kind == 'candy':
        legs((60, 146, 72), (52, 50, 58))
        cane = [(24, 25), (24, 12.6), (24.4, 10.4), (26, 10), (27, 11), (26.9, 13)]
        m = c.curve(cane, (250, 250, 250), 1.9, gloss=.5)
        for y in (10.4, 13.6, 16.8, 20, 23.2):
            c.curve([(22, y + 1), (28, y - 1.8)], red, 1.2, clip=m, drop=0, gloss=.5)
        b = body(red)
        for x in (9.8, 13.4, 17):
            c.curve([(x, 13.6), (x + 1.4, 25)], (250, 250, 250), 1.5, clip=b, drop=0)
        face()
        hat((14, 1.4), red)
    elif kind == 'frost':
        legs((62, 84, 148), (232, 238, 250))
        body((120, 184, 238))
        c.box(12.9, 15, 2.2, 9, (236, 242, 252), .8, puff=.8)
        c.circle(14, 10.4, 8.1, (120, 184, 238))
        for i in range(16):
            g = i * math.tau / 16
            c.circle(14 + math.cos(g) * 6, 11 + math.sin(g) * 6, 1.7, fur, tex=.07, drop=.15)
        face(ears=False)
        c.box(8.3, 15, 11.4, 3, red, 1.4)
        c.box(15.8, 16, 3, 6, red, 1)
    elif kind == 'giftelf':
        legs(red, (150, 96, 40))
        body((242, 192, 60), arms=False)
        face()
        hat((5.4, 2.4), (234, 116, 46), fur)
        gift_shapes(c, 8.2, 14.4, 11.6, (58, 146, 230), (236, 56, 66))
        for x in (8, 20):
            c.circle(x, 20.6, 1.9, skin)
    else:
        legs((62, 92, 172), (116, 78, 44))
        body((58, 96, 180))
        c.box(8, 20, 12, 2.2, (52, 34, 24), .6)
        c.circle(14, 12, 5, skin)
        c.poly([(9.2, 13), (18.8, 13), (17.4, 19), (14, 23), (10.6, 19)], (244, 244, 246), 1.4, puff=3, tex=.07)
        for x in (11.8, 14, 16.2):
            c.flat(lambda k: (k.set_line_width(.35), k.move_to(x, 15.4), k.line_to(14 + (x - 14) * .5, 20.8), k.stroke()), (170, 170, 184, 150))
        for x in (12.1, 15.9):
            c.look(x, 11.6, 1, 0, .1, (255, 255, 255), .65)
        c.circle(14, 13.2, 2, (242, 152, 134), gloss=.3)
        c.poly([(7.6, 10), (20.4, 10), (14, .8)], red, 1.2, puff=3.4)
        c.box(7, 8.7, 14, 2.6, (176, 30, 42), 1.2)
    return c


def gift_shapes(c, x, y, size, col, ribbon):
    u = size / 18
    c.box(x + 1 * u, y + 6 * u, 16 * u, 12 * u, col, 1 * u, puff=2 * u)
    c.box(x + 7.6 * u, y + 6 * u, 2.8 * u, 12 * u, ribbon, .3 * u, puff=.8 * u, gloss=.4)
    c.box(x, y + 3.6 * u, 18 * u, 4.4 * u, tuple(min(255, v * 1.12 + 12) for v in col), 1 * u, puff=1.6 * u)
    c.box(x + 7.4 * u, y + 3.6 * u, 3.2 * u, 4.4 * u, ribbon, .3 * u, puff=.8 * u, gloss=.4)
    for s in (-1, 1):
        c.ellipse(x + 9 * u + s * 3.2 * u - 3 * u, y + .2 * u, 6 * u, 4.4 * u, ribbon, turn=s * .35, gloss=.45)
    c.circle(x + 9 * u, y + 3 * u, 1.6 * u, ribbon, gloss=.45)


# ---------------------------------------------------------------- bosses

def knight(sword=False):
    if sword:
        c = Clay(36, u=8)
        c.poly([(15.7, 5), (18, 0), (20.3, 5), (20.3, 25.5), (15.7, 25.5)], (206, 214, 236), .3, puff=2.3, gloss=.8, tex=.03, lift=1.1)
        c.flat(lambda k: (k.set_line_width(1.1), k.move_to(18, 5), k.line_to(18, 23), k.stroke()), (176, 106, 255), blur=.12)
        c.flat(lambda k: (k.set_line_width(.4), k.move_to(18, 5), k.line_to(18, 23), k.stroke()), (240, 222, 255))
        c.box(16.8, 27, 2.4, 7, (92, 58, 36), .8)
        c.box(9.6, 24.6, 16.8, 3.4, (222, 176, 64), 1.6, gloss=.7)
        c.circle(18, 34, 1.9, (222, 176, 64), gloss=.7)
        return c
    c = Clay(52)
    steel, dark, light, gold = (126, 128, 154), (74, 76, 98), (176, 180, 204), (208, 164, 66)
    c.poly([(14, 19), (38, 19), (44, 49.5), (37, 47.6), (31, 50), (26, 48), (21, 50), (15, 47.6), (8, 49.5)], (122, 22, 50), 1.4, puff=5)
    for x in (18, 23, 29, 34):
        c.flat(lambda k: (k.set_line_width(1.2), k.move_to(26 + (x - 26) * .7, 30), k.line_to(26 + (x - 26) * 1.35, 48.5), k.stroke()), (52, 6, 22, 130), blur=.35)
    for x in (16.6, 27.8):
        c.box(x, 36, 7.6, 14, dark, 2.4, gloss=.45)
        c.ellipse(x - .4, 38, 8.4, 5, steel, gloss=.6)
    c.box(13, 21, 26, 20, steel, 7, puff=9, gloss=.5)
    c.poly([(16, 23), (36, 23), (33, 36), (26, 39.6), (19, 36)], light, 1.6, puff=5, gloss=.6)
    c.box(14.4, 38, 23.2, 3.4, (66, 44, 34), 1.2)
    c.box(23, 37.4, 6, 4.6, gold, 1.2, gloss=.7)
    for x in (5.6, 38.4):
        c.box(x, 24, 8, 14, dark, 3.6, gloss=.45)
        c.box(x + .4, 33, 7.2, 6.4, steel, 3, gloss=.6)
    for s in (-1, 1):
        c.ellipse(26 + s * 15 - 6.2, 18.6, 12.4, 10, light, turn=s * .25, gloss=.7)
        c.poly([(26 + s * 17, 19.6), (26 + s * 21.6, 13.4), (26 + s * 20.4, 21)], light, .6, puff=1.4, gloss=.6)
    c.eye(26, 30.4, 1.9, (176, 96, 255), 1.6)
    c.flat(lambda k: (k.set_line_width(.8), k.move_to(26, 26.4), k.line_to(26, 34.6), k.move_to(22.6, 30.4), k.line_to(29.4, 30.4), k.stroke()), (222, 180, 255), blur=.1)
    for s in (-1, 1):
        c.curve([(26 + s * 8.6, 9.6), (26 + s * 15, 8.4), (26 + s * 17.4, .8)], (228, 214, 182), 3.6, tex=.25)
        c.curve([(26 + s * 15.2, 5.4), (26 + s * 16.9, 3), (26 + s * 17.5, .6)], (244, 236, 214), 1.8, drop=0)
    c.ellipse(15.2, 3, 21.6, 22, steel, gloss=.65, puff=9)
    c.box(24.6, 1.8, 2.8, 12, light, 1.4, gloss=.7)
    c.box(16.4, 11.4, 19.2, 5, (16, 12, 24), 1.6, puff=1, gloss=0, light=.5)
    for x in (21, 24, 28, 31):
        c.box(x - .5, 18.6, 1, 4.4, (26, 24, 38), .5, puff=.4, gloss=0, drop=0, light=.6)
    c.eye(21.6, 13.9, 1.6, (255, 64, 48), 1.4)
    c.eye(30.4, 13.9, 1.6, (255, 64, 48), 1.4)
    return c


def spider():
    c = Clay(52)
    leg, hull = (62, 38, 76), (84, 40, 108)
    for s in (-1, 1):
        for i in range(4):
            kx, ky, fx, fy = 26 + s * (13 + i), 13 + i * 6, 26 + s * (24 - abs(i - 1.5)), 27 + i * 7.6
            c.curve([(26, 26), ((26 + kx) / 2, (26 + ky) / 2), (kx, ky)], leg, 3.8, gloss=.4)
            c.curve([(kx, ky), ((kx + fx) / 2 + s, (ky + fy) / 2 - 1), (fx, fy)], leg, 2.6, gloss=.4)
            c.circle(kx, ky, 2.3, (104, 66, 122), gloss=.5)
            c.poly([(fx - .9, fy - 1), (fx + .9, fy - 1), (fx + s * .4, fy + 2.4)], (30, 18, 36), .3, puff=.8)
    ab = c.circle(26, 35, 12.6, hull, tex=.3, gloss=.45, puff=11)
    random.seed(5)
    for _ in range(120):        # hair
        g, q = random.uniform(0, math.tau), random.uniform(5, 12)
        a, b = 26 + math.cos(g) * q, 35 + math.sin(g) * q
        c.flat(lambda k: (k.set_line_width(.24), k.move_to(a, b), k.line_to(a + math.cos(g) * 1.6, b + math.sin(g) * 1.6), k.stroke()), (150, 100, 172, 130))
    for tri in ([(22.6, 28.6), (29.4, 28.6), (26, 34.4)], [(26, 33.8), (30, 40.6), (22, 40.6)]):
        c.poly(tri, (236, 34, 44), 1, puff=1.6, gloss=.6, clip=ab)
    c.circle(26, 19.4, 9, (102, 52, 126), tex=.2, gloss=.45)
    for s in (-1, 1):
        c.curve([(26 + s * 3, 24), (26 + s * 4, 27), (26 + s * 2, 30.4)], (238, 232, 218), 2.2, gloss=.6)
        c.ellipse(26 + s * 2.8 - 2, 22, 4, 4.6, (74, 34, 92), gloss=.3)
    for x, y, r in ((22, 16.4, 2), (30, 16.4, 2), (24.4, 20, 1.3), (27.6, 20, 1.3), (19.4, 19.6, 1.05), (32.6, 19.6, 1.05)):
        c.eye(x, y, r, (255, 48, 60), .38)
    return c


def scales(c, clip, x0, y0, x1, y1, step=2.6, col=(26, 66, 22, 120)):
    for j, y in enumerate(np.arange(y0, y1, step * .62)):
        for x in np.arange(x0 + (step / 2 if j % 2 else 0), x1, step):
            c.flat(lambda k: (k.set_line_width(.3), k.arc(x, y, step * .5, .15, math.pi - .15), k.stroke()), col, clip=clip)


SNAKE, SNAKE_DARK, SNAKE_LIGHT = (98, 182, 64), (46, 108, 38), (188, 226, 112)


def snake():
    c = Clay(52)
    c.curve([(26, 37), (26.4, 43), (24, 48.6)], (232, 44, 56), 1.7, gloss=.5)
    c.curve([(26.3, 42), (27.4, 45), (30, 48.4)], (232, 44, 56), 1.5, gloss=.5)

    def paint(k):
        k.move_to(26, 9)
        k.curve_to(38, 9, 45, 16, 44, 25)
        k.curve_to(43, 34, 34, 40.6, 26, 40.6)
        k.curve_to(18, 40.6, 9, 34, 8, 25)
        k.curve_to(7, 16, 14, 9, 26, 9)
        k.fill()
    m = c.put(c.mask(paint), SNAKE, puff=13, gloss=.4)
    scales(c, m, 6, 8, 46, 40)
    for x, y, r in ((26, 14.6, 4.2), (17.4, 16.8, 3), (34.6, 16.8, 3)):
        c.poly([(x - r, y), (x, y - r * .9), (x + r, y), (x, y + r * .9)], SNAKE_DARK, .8, puff=1.8, clip=m, drop=.2)
    for s in (-1, 1):
        c.ellipse(26 + s * 8.4 - 5.6, 17.6, 11.2, 10.4, SNAKE_DARK, turn=s * .3)
        c.circle(26 + s * 8.2, 23.6, 4.3, (255, 214, 50), gloss=.5, tex=.02, light=1.15)
        c.flat(lambda k: (k.translate(26 + s * 8.2, 23.6), k.scale(.95, 3.7), k.arc(0, 0, 1, 0, math.tau), k.fill()), (18, 14, 8))
        c.flat(lambda k: (k.arc(26 + s * 8.2 - 1.5, 21.8, .8, 0, math.tau), k.fill()), (255, 255, 255, 235))
        c.flat(lambda k: (k.arc(26 + s * 2.8, 33.2, .85, 0, math.tau), k.fill()), (24, 48, 16), blur=.1)
    c.curve([(15, 35), (26, 38.4), (37, 35)], (52, 104, 38), .9, gloss=0, drop=0)
    for s in (-1, 1):
        c.poly([(26 + s * 5.6 - 1, 36.6), (26 + s * 5.6 + 1, 36.6), (26 + s * 5.4, 40.8)], (250, 248, 236), .3, puff=.8)
    return c


def snake_part():
    """One ring of the body, 30 units across; the game scales it down along the tail."""
    c = Clay(30, u=8)
    m = c.circle(15, 15, 13.6, SNAKE, puff=12, gloss=.35)
    scales(c, m, 0, 0, 30, 30, 3.2)
    c.poly([(15 - 7.4, 15), (15, 15 - 7.4), (15 + 7.4, 15), (15, 15 + 7.4)], SNAKE_DARK, 1.4, puff=3, drop=.2)
    c.poly([(15 - 3.4, 15), (15, 15 - 3.4), (15 + 3.4, 15), (15, 15 + 3.4)], SNAKE_LIGHT, 1, puff=1.6, drop=.2)
    return c


def witch():
    c = Clay(58)
    robe, skin, black, orange, wood = (124, 50, 172), (152, 214, 108), (44, 36, 54), (236, 118, 42), (132, 90, 48)
    c.curve([(9, 44), (55, 40)], wood, 3, tex=.3)
    random.seed(3)
    for k in range(22):
        y = 36.6 + k * .72
        c.curve([(11, 43.4 + (k - 11) * .12), (6, (y + 43.6) / 2 + random.uniform(-.6, .6)), (random.uniform(-.4, 1.8), y)], (214, 176, 88) if k % 3 else (182, 140, 62), 1.3, tex=.2)
    c.box(9.8, 40.8, 2.2, 5.2, (150, 34, 40), .8)
    c.poly([(23, 23), (37, 23), (43.5, 43), (39, 46), (33, 44), (28, 47), (23, 44.4), (17.6, 45.6)], robe, 1.6, puff=5)
    for x in (25, 30.4, 36):
        c.flat(lambda k: (k.set_line_width(1), k.move_to(30 + (x - 30) * .5, 28), k.line_to(x, 44), k.stroke()), (58, 16, 90, 150), blur=.3)
    c.box(23.6, 32.6, 13, 2.6, black, 1)
    c.box(28.6, 32, 3.4, 3.8, (232, 186, 70), .8, gloss=.7)
    for i in range(5):
        c.curve([(24 - i * .4, 12 + i), (18.6 - i * .5, 19 + i), (19.6 - i * .9, 27.4 + i * .5)], orange, 2, gloss=.35)
    c.curve([(34, 26), (40, 28.6), (44.6, 30)], robe, 5)
    c.circle(46, 30.4, 2.8, skin)
    c.circle(30, 17.4, 7.8, skin)
    c.poly([(35.6, 16.6), (40.4, 20.2), (35.6, 20.8)], skin, 1, puff=1.6)
    c.circle(38.2, 18.7, .7, (110, 160, 74), drop=.3)
    c.look(27.8, 16, 1.9, .3, .1, (250, 250, 200), .5)
    c.look(33, 16, 1.9, .3, .1, (250, 250, 200), .5)
    c.curve([(27.4, 22), (31, 23.4), (34.6, 21.6)], (70, 24, 44), .9, gloss=0, drop=0)
    c.poly([(30.4, 22.5), (31.8, 22.4), (31.1, 24)], (250, 250, 236), .2, puff=.5, drop=0)
    c.ellipse(14.6, 8.2, 32, 6.8, black, gloss=.3)
    c.poly([(22.4, 11), (38.6, 11), (35.6, 4), (29.6, -.4), (24, .6), (27.6, 3)], black, 1.4, puff=4, gloss=.3)
    c.box(22.6, 7.6, 16, 3, (146, 66, 196), 1.2)
    c.box(29, 7.2, 3.6, 3.8, (238, 194, 74), .7, gloss=.7)
    return c


def cat():
    c = Clay(26)
    fur = (58, 54, 72)
    c.curve([(19, 21), (24.4, 18), (24, 10.6)], fur, 2.6)
    c.circle(13, 17, 8, fur, tex=.3)
    for s in (-1, 1):
        c.poly([(13 + s * 5.4, 7.6), (13 + s * 5.6, .8), (13 + s * 1, 4.8)], fur, .8, puff=1.6)
        c.poly([(13 + s * 4.7, 6), (13 + s * 4.9, 2.6), (13 + s * 2.4, 4.8)], (220, 130, 150), .3, puff=.8, drop=0)
        c.ellipse(13 + s * 3.4 - 2, 21.6, 4, 3.4, fur)
    c.circle(13, 9.6, 6.2, fur, tex=.3)
    for s in (-1, 1):
        c.eye(13 + s * 2.6, 9.4, 1.5, (190, 250, 70), .8)
        c.flat(lambda k: (k.translate(13 + s * 2.6, 9.4), k.scale(.35, 1.2), k.arc(0, 0, 1, 0, math.tau), k.fill()), (10, 14, 8))
    c.poly([(12.2, 11.8), (13.8, 11.8), (13, 12.8)], (240, 140, 150), .3, puff=.5, drop=0)
    c.eye(24, 9.4, 1.6, (255, 176, 50), 1.5)
    return c


def santa():
    c = Clay(58)
    red, fur, skin, gold = (218, 38, 46), (248, 248, 250), (250, 206, 174), (246, 196, 72)
    c.circle(13, 25, 9.8, (166, 116, 66), tex=.35)
    gift_shapes(c, 5.4, 10.4, 9.4, (58, 146, 230), (236, 56, 66))
    gift_shapes(c, 13.6, 11.4, 8, (64, 186, 88), (250, 206, 70))
    c.curve([(7, 18.6), (13, 20), (19, 18.6)], (120, 80, 44), 2)
    c.circle(30, 28, 11, red)
    c.box(28, 17, 4.4, 18, fur, 1.6, tex=.07)
    c.curve([(37, 24), (42, 24.6), (45, 22.6)], red, 5.4)
    c.circle(44.6, 22.8, 2.9, fur, tex=.07)
    c.circle(47, 21.4, 2.8, (58, 56, 68))
    c.circle(31, 14.5, 7.3, skin)
    for x, y, r in ((26, 20, 4.2), (36, 20, 4.2), (31, 22.4, 6.4), (28, 25, 3.6), (34, 25, 3.6), (31, 27, 3.8)):
        c.circle(x, y, r, fur, tex=.07, drop=.25)
    for x in (26.3, 35.7):
        c.flat(lambda k: (k.arc(x, 15.8, 1.7, 0, math.tau), k.fill()), (240, 118, 110, 170), blur=.35)
    for x in (28.5, 33.5):
        c.look(x, 13.2, 1.4, 0, .1, (255, 255, 255), .62)
    c.curve([(29, 20.4), (31, 21.4), (33, 20.4)], (150, 34, 40), 1.5, gloss=.2, drop=0)
    for s in (-1, 1):
        c.ellipse(31 + s * 2.9 - 3.4, 16.5, 6.8, 3.6, fur, turn=s * .3, tex=.07)
    c.circle(31, 16.2, 1.9, (244, 142, 124), gloss=.35)
    c.poly([(23.6, 10), (38.4, 10), (35, 3.6), (28, 1), (19, 5), (24.6, 6.4)], red, 1.6, puff=4)
    c.box(22.6, 7.6, 17, 4, fur, 2, tex=.07)
    c.circle(19, 6.2, 2.9, fur, tex=.07)

    def sleigh(k):
        k.move_to(2.4, 33)
        k.line_to(45, 33)
        k.curve_to(49, 32, 49, 25.4, 53.6, 25.4)
        k.curve_to(58, 26, 56.6, 31, 53, 33)
        k.curve_to(54, 40, 50, 44, 44, 44.4)
        k.line_to(10, 45)
        k.curve_to(4, 44, 2.4, 39, 2.4, 33)
        k.fill()
    m = c.put(c.mask(sleigh), (186, 26, 40), puff=6, gloss=.55, tex=.05)
    c.curve([(3, 34), (45, 34), (49.6, 31), (51, 26.8), (54, 26.6)], gold, 1.7, gloss=.8)
    c.curve([(6, 42.4), (26, 40.4), (50, 42)], gold, 1, gloss=.7, clip=m)
    for x in (14, 27, 40):
        c.poly([(x, 36), (x + 1.7, 38), (x, 40), (x - 1.7, 38)], gold, .4, puff=.9, gloss=.8)
    for x in (14, 40):
        c.curve([(x, 44), (x, 50)], gold, 1.7, gloss=.7)
    c.curve([(2, 47), (6, 50.6), (26, 50.6), (47, 50.6), (54.6, 44.6)], gold, 2.1, gloss=.8)
    return c


# ---------------------------------------------------------------- the race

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


def gibs():
    """Head, arm, leg per monster and one bone."""
    for kind, skin, cloth in (('mummy', (226, 208, 160), (206, 188, 140)), ('zombie', (128, 172, 92), (66, 86, 140)),
                              ('vampire', (232, 224, 236), (46, 34, 62)), ('ghost', (224, 234, 255), (206, 218, 248))):
        c = Clay(10, 11)
        c.circle(5, 5, 4.6, skin)
        for x in (3.3, 6.7):
            c.flat(lambda k: (k.arc(x, 4.7, .95, 0, math.tau), k.fill()), (24, 12, 14))
        save(f'gib_{kind}_head.png', small(c, 10))
        for part, w, h, col in (('arm', 9, 3, skin), ('leg', 10, 4, cloth)):
            c = Clay(w, h)
            c.box(0, 0, w, h, col, h / 2)
            save(f'gib_{kind}_{part}.png', small(c, w))
    c = Clay(10, 4)
    c.box(1.5, 1.1, 7, 1.8, (238, 232, 216), .8)
    for x in (1.6, 8.4):
        for y in (1.2, 2.8):
            c.circle(x, y, 1.15, (238, 232, 216), drop=0)
    save('gib_bone.png', small(c, 10))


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


FIGURES = {'mummy': mummy, 'zombie': zombie, 'vampire': vampire, 'ghost': ghost, 'knight': knight, 'sword': lambda: knight(True), 'spider': spider,
           'snake': snake, 'snake_part': snake_part, 'witch': witch, 'cat': cat, 'santa': santa, 'rider': rider,
           **{k: (lambda k=k: elf(k)) for k in ('elf', 'candy', 'frost', 'giftelf', 'gnome')}}

if __name__ == '__main__':
    ART.mkdir(exist_ok=True)
    only = sys.argv[1:]
    for name, make in FIGURES.items():
        if not only or name in only:
            save(f'{name}.png', make().pixels(**({'ground': .12, 'edge': .35} if name == 'ghost' else {'ground': .1} if name in ('sword', 'rider', 'snake_part') else {})))
    if not only:
        for i in range(4):
            save(f'tree{i}.png', small(tree(i), 36))
        for i, (col, ribbon) in enumerate((((214, 46, 56), (250, 206, 70)), ((52, 140, 228), (236, 50, 60)), ((58, 176, 84), (250, 206, 70)))):
            c = Clay(20)
            gift_shapes(c, 1, .6, 18, col, ribbon)
            save(f'gift{i}.png', c.pixels(ground=.15))
        for job in (gibs, web, stains, race_ground):
            job()
