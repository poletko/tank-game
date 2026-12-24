#!/usr/bin/env python3
"""Draw the monsters, elves, bosses, presents and gibs of V4.1 into art/. Needs cairocffi, numpy, opencv-python-headless.

The user chose this look: the exact flat shapes of the V3 sprites (same coordinates, game units), fresher colours, one even dark
outline around the whole figure and at most one darker tone along the right side (`sh`). No gloss, no small details, and no new
features: where the first try differed from V3 (a tooth, smiles, another hat) he asked for the original back.
"""
import math
import sys

import cairocffi as C
import cv2
import numpy as np

from make_art import ART, save

INK = (30, 28, 44)
PAD = 1.5       # empty units around each figure, for the outline and what sticks out; figure() in tanks.py knows about it


class Fig:
    def __init__(s,n,h=None,u=10,pad=PAD):
        s.n,s.u=n,u; s.W,s.H=(round((v+2*pad)*u) for v in (n,h or n)); s.sf=C.ImageSurface(C.FORMAT_ARGB32,s.W,s.H); x=s.x=C.Context(s.sf)
        x.scale(u,u); x.translate(pad,pad); x.set_line_join(C.LINE_JOIN_ROUND); x.set_line_cap(C.LINE_CAP_ROUND)
    def col(s,c,a=1): s.x.set_source_rgba(*(v/255 for v in c[:3]),c[3]/255 if len(c)>3 else a)
    def shape(s,path,col,sh=0,soft=0):
        """Fill; sh: width of the one darker tone along the right and lower side."""
        x=s.x; dark=tuple(v*k for v,k in zip(col,(.80,.79,.86)))+tuple(col[3:])
        def body(c):
            s.col(c); path(x)
            if soft: x.fill_preserve(); x.set_line_width(soft); x.stroke()
            else: x.fill()
        if not sh: return body(col)
        x.push_group(); body(dark)
        x.set_operator(C.OPERATOR_ATOP); x.save(); x.translate(-sh,-sh*.45); body(col); x.restore(); x.set_operator(C.OPERATOR_OVER)
        x.pop_group_to_source(); x.paint()
    def c(s,a,b,r,col,sh=0): s.shape(lambda x:(x.new_sub_path(),x.arc(a,b,r,0,7)),col,sh)
    def e(s,a,b,w,h,col,sh=0):
        def p(x): x.save(); x.translate(a+w/2,b+h/2); x.scale(w/2,h/2); x.new_sub_path(); x.arc(0,0,1,0,7); x.restore()
        s.shape(p,col,sh)
    def r(s,a,b,w,h,col,q=0,sh=0):
        q=min(q,w/2,h/2)
        def p(x): x.new_sub_path(); x.arc(a+w-q,b+q,q,-math.pi/2,0); x.arc(a+w-q,b+h-q,q,0,math.pi/2); x.arc(a+q,b+h-q,q,math.pi/2,math.pi); x.arc(a+q,b+q,q,math.pi,1.5*math.pi); x.close_path()
        s.shape(p,col,sh)
    def p(s,pts,col,soft=1,sh=0): s.shape(lambda x:([x.line_to(*q) for q in pts],x.close_path()),col,sh,soft)
    def l(s,pts,col,w):
        s.col(col); s.x.set_line_width(w)
        for q in pts: s.x.line_to(*q)
        s.x.stroke()
    def arc(s,a,b,r,g0,g1,col,w): s.col(col); s.x.set_line_width(w); s.x.new_sub_path(); s.x.arc(a,b,r,g0,g1); s.x.stroke()
    def img(s,line=.75):
        s.sf.flush(); a=np.frombuffer(s.sf.get_data(),np.uint8).reshape(s.H,s.W,4).copy()
        if line:    # one even outline around the whole figure
            k=int(line*s.u)*2+1; o=cv2.GaussianBlur(cv2.dilate(a[...,3],cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(k,k))),(0,0),1.0).astype(np.float32)[...,None]/255
            f=a.astype(np.float32); al=f[...,3:]/255; ink=np.float32([*INK[::-1],255])
            a=(f+ink*o*(1-al)).clip(0,255).astype(np.uint8)
        return a    # premultiplied BGRA


def mummy():
    f=Fig(34); b,d=(236,221,178),(182,162,116)
    f.r(2,15,12,4,b,2); f.r(20,15,12,4,b,2); f.e(8,12,18,20,b,1.6); f.c(17,11,8,b,1.2)
    x=f.x; x.save(); x.new_path(); x.arc(17,11,8,0,7); x.close_path(); x.save(); x.translate(17,22); x.scale(9,10); x.new_sub_path(); x.arc(0,0,1,0,7); x.restore(); x.clip()
    for y in (5,9,15,20,25,29): f.l([(7,y-.25),(27,y+2.25)],d,1.05)
    x.restore(); f.r(10,9,14,4,(52,38,32),2); f.c(14,11,1.6,(255,226,80)); f.c(20,11,1.6,(255,226,80)); return f


def zombie():
    f=Fig(34); s,t,h,d=(136,186,102),(78,96,154),(66,106,52),(46,58,98)
    f.r(1,17,12,4,s,2); f.r(21,14,12,4,s,2)
    f.r(8,15,18,16,t,5,1.5); f.p([(9.4,30.8),(12,26.2),(14.6,30.8)],d,.5); f.p([(19.4,30.8),(23,25.2),(24.8,30.8)],d,.5); f.r(15,17,2,9,d,.5)
    f.c(17,11,8,s,1.2); f.c(12,6,3,h); f.c(21,5,2.5,h)
    f.c(14,10,2.4,(250,248,228)); f.c(20,11,1.8,(250,248,228)); f.c(14,10,1.05,INK); f.c(20,11,.85,INK)
    f.l([(13.2,15.1),(20.8,14.1)],(84,40,44),1.1); return f


def vampire():
    f=Fig(34); c,l,s,h=(46,34,64),(184,34,52),(234,229,243),(28,22,40)
    f.p([(17,7),(31.6,31.6),(2.4,31.6)],c,.8,1.6); f.p([(17,15),(24.8,31.8),(9.2,31.8)],l,.4)
    f.p([(7,3),(12,13),(5,16)],l,.7); f.p([(27,3),(22,13),(29,16)],l,.7)
    f.c(17,11,7,s,1.1); f.p([(10.2,9.8),(11.2,4.2),(17,2.3),(22.8,4.2),(23.8,9.8),(17,7)],h,.6)
    f.c(14,11,1.6,(236,34,50)); f.c(20,11,1.6,(236,34,50))
    for a in(15.5,18.5): f.p([(a-.5,15),(a+.5,15),(a,17)],(255,255,255),.25)
    return f


def ghost():
    f=Fig(34); b=(236,240,255)
    f.c(6.4,17,2.9,b); f.c(27.6,15.4,2.9,b,.7)
    def p(x):
        x.move_to(7,27.4); x.line_to(7,13); x.arc(17,13,10,math.pi,0); x.line_to(27,27.4)
        for i in range(4): x.arc(24.5-i*5,27.4,2.5,0,math.pi)
        x.close_path()
    f.shape(p,b,2.4)
    for a,c,w,h in((11.6,9.2,3.9,5.6),(18.5,9.2,3.9,5.6),(15,17,4,4.6)): f.e(a,c,w,h,(52,54,92))
    return f


def elf(k):
    f=Fig(28); s,ch,W=(255,216,184),(250,154,140),(255,255,255); R,G,Y=(230,62,70),(62,178,92),(255,206,74)
    def legs(a,b):
        for q in(9.2,15): f.r(q,21,3.8,5,a,.6)
        f.e(7,24,6.6,3.6,b); f.e(14.4,24,6.6,3.6,b,.6)
    def body(c,arms=1):
        if arms:
            f.r(4,15.2,7,3.8,c,1.9); f.r(17,15.2,7,3.8,c,1.9,.6); f.c(4.6,17.1,1.9,s); f.c(23.4,17.1,1.9,s)
        f.r(8,14.2,12,10,c,4,1.6)
    def face(ears=1,y=11):
        if ears: f.p([(9.4,y-1),(3.8,y-3.8),(9.4,y+1.9)],s,.6); f.p([(18.6,y-1),(24.2,y-3.8),(18.6,y+1.9)],s,.6)
        f.c(14,y,5.5,s,1.2); f.c(10.9,y+1.9,1.15,ch); f.c(17.1,y+1.9,1.15,ch); f.c(12,y-.1,.95,INK); f.c(16,y-.1,.95,INK); f.r(12.5,y+2.8,3,.95,(168,58,60),.45)
    def hat(tip,c,bob=None):
        f.p([(8.8,7.6),(19.2,7.6),tip],c,1.2,1.4); f.r(7.8,6.4,12.4,3,W,1.5)
        if bob: f.c(tip[0],tip[1]+.3,1.7,bob)
    if k=='elf': legs(R,(40,124,66)); body(G); f.r(8,18.8,12,2.1,(70,52,48)); f.r(12.4,18.3,3.2,3.1,Y,.6); face(); hat((23,2.2),G,Y)
    elif k=='candy':
        legs(G,(62,58,76)); f.l([(24.4,25),(24.4,12.4)],W,1.7); f.arc(26,12.4,1.6,math.pi,2*math.pi,W,1.7)
        for y in(14.6,18.4,22.2): f.l([(23.9,y+.4),(24.9,y-.4)],R,1.1)
        body(R)
        [f.l([(a,15.2),(a+1.5,23)],W,1.2) for a in(10,13.5,17)]
        face(); hat((14,1),R); f.l([(10.9,5.2),(17.1,5.2)],W,1.2); f.l([(12.6,2.9),(15.4,2.9)],W,1); f.r(7.8,6.4,12.4,3,W,1.5)
    elif k=='frost':
        B=(120,190,244); legs((74,102,170),W); body(B); f.r(13.1,16,1.8,8,W); f.c(14,10.4,8.1,B,1.6); f.c(14,11,6.7,W); face(0); f.r(8.6,15,10.8,2.9,R,1.4); f.r(15.8,15.8,2.9,5.6,R,1)
    elif k=='giftelf':
        legs(R,(166,108,58)); body(Y,0); face(); hat((5.6,2.6),(246,138,58),W); f.r(8.4,16,11.2,8.6,(74,162,240),1,1.4); f.r(13.1,16,1.8,8.6,R); f.r(8.4,19.4,11.2,1.8,R)
        f.c(12.4,15.6,1.6,R); f.c(15.6,15.6,1.6,R); f.c(8.2,20.6,1.8,s); f.c(19.8,20.6,1.8,s)
    else:
        B=(74,116,204); legs(B,(142,94,56)); body(B); f.r(8,20,12,2.1,(70,52,48)); f.c(14,12,5,s,1); f.p([(9.8,13.6),(18.2,13.6),(14,22)],W,1.8,1.2); f.c(12,11.6,.9,INK); f.c(16,11.6,.9,INK); f.c(14,13.4,1.9,ch); f.p([(8.2,9.4),(19.8,9.4),(14,1.2)],R,1.2,1.5); f.r(7.4,8.6,13.2,2.2,(186,40,54),1.1)
    return f


def knight():
    f=Fig(52); st,dk,lt=(136,136,164),(80,79,106),(188,190,214)
    f.p([(14.4,19.4),(37.6,19.4),(42.6,48.6),(9.4,48.6)],(124,28,60),1)
    f.r(17,37,7,12,dk,2); f.r(28,37,7,12,dk,2)
    f.r(13,21,26,20,st,6,2); f.r(15,23,22,4,lt,2)
    f.l([(26,28.6),(26,37.6)],(180,120,250),1.3); f.l([(22.4,32),(29.6,32)],(180,120,250),1.3)
    f.r(7,23,7,14,dk,3); f.r(38,23,7,14,dk,3)
    f.p([(17,9),(9.4,.6),(20,6)],(236,226,202),.8); f.p([(35,9),(42.6,.6),(32,6)],(236,226,202),.8)
    f.c(26,14,10.5,st,1.8); f.c(23,10,4,lt); f.r(17,12,18,4,(26,22,38),1.2); f.c(22,14,1.6,(255,80,72)); f.c(30,14,1.6,(255,80,72)); return f


def spider():
    f=Fig(52); leg=(56,34,72)
    for s in(-1,1):
        for i in range(4): f.l([(26,28),(26+s*(12+i),14+i*6),(26+s*(23-abs(i-1.5)),26+i*7.8)],leg,2.4)
    f.c(26,33,12,(80,40,106),2); f.p([(23.2,28.2),(28.8,28.2),(26,33)],(232,46,60),.4); f.p([(26,33),(28.8,37.8),(23.2,37.8)],(232,46,60),.4)
    f.c(26,19,8.5,(106,56,132),1.4)
    for a,b,r in((22,16,1.8),(30,16,1.8),(24,19.5,1.3),(28,19.5,1.3),(20,19,1),(32,19,1)): f.c(a,b,r,(255,76,86))
    for a in(24,28): f.p([(a-1,24),(a+1,24),(a,29)],(252,250,240),.3)
    return f


def snake():
    f=Fig(52); g,d=(112,200,82),(72,156,62)
    f.l([(26,37),(26,44)],(238,66,82),1.7); f.l([(23,48),(26,44),(29,48)],(238,66,82),1.7)
    f.e(9,13,34,26,g,2); f.e(14,15,24,9,(88,172,70))
    for a,b in((17.6,19),(26,19),(34.4,19)): f.p([(a-2.8,b),(a,b-2.8),(a+2.8,b),(a,b+2.8)],(62,136,54),.4)
    for a in(18,34): f.c(a,24,4,(255,222,76)); f.r(a-.75,21,1.5,6,INK,.5)
    f.c(23,33,1,(38,72,36)); f.c(29,33,1,(38,72,36)); return f


def witch():
    f=Fig(58); D,s,K=(126,58,174),(158,220,118),(44,36,58)
    f.l([(6,44),(53.4,40)],(142,96,54),2.8); f.p([(.6,38.6),(10,41.2),(10.8,46),(1.4,50.4)],(228,198,108),.8)
    for k in range(4): f.l([(2.2,40.4+k*2.8),(9.6,42.2+k)],(186,152,72),.8)
    f.p([(23,23),(37,23),(41.6,42.6),(19.2,43.8)],D,.8,2); f.r(33,27,12,4,D,2); f.c(45,30,2.5,s)
    f.l([(23,14),(19.4,23.4)],(242,126,54),2); f.l([(25,12),(21.6,22)],(242,126,54),2); f.c(30,17,7.5,s,1.2)
    f.p([(36,16),(41,19),(36,20)],(128,196,96),.5); f.c(28,15.9,1.5,INK); f.c(33,15.9,1.5,INK)
    f.e(16,9,29,6,K); f.p([(23,11),(38,11),(35,3),(28,-.1),(22.4,1.8),(26.6,2.6)],K,.6); f.r(23,8,15,2.5,(146,74,190),.4); return f


def santa():
    f=Fig(58); R,W,s,Y=(230,58,68),(255,255,255),(255,216,186),(255,206,78)
    f.c(13,25,9.5,(168,120,72),1.6); f.r(7,13,8,7,(74,162,240),1); f.r(14,14,7,6,(82,190,100),1); f.r(10.2,13,1.6,7,R); f.p([(9.4,17.8),(16.6,17.8),(13,15.2)],(136,94,56),.4)
    f.c(30,28.4,10.6,R,2.4); f.r(28.2,18,3.8,16,W); f.r(35,21,11,5,R,2.5); f.c(46.6,23.4,2.8,(62,58,76))
    f.c(31,14.6,7.2,s,1.2)
    for a,c,r in((31,22,6),(26.5,20,3.8),(35.5,20,3.8),(31,25.5,4)): f.c(a,c,r,W)
    f.c(26.6,16,1.4,(250,154,140)); f.c(35.4,16,1.4,(250,154,140))
    for a in(28.4,33.6): f.arc(a,14,1.3,math.pi+.2,2*math.pi-.2,INK,.9)
    f.e(26.5,16.6,9,3.4,W); f.c(31,16.3,1.7,(246,142,126)); f.p([(23.8,9.8),(38.2,9.8),(34,3),(27,1.7),(19.4,5.6)],R,.6,1.2); f.r(23,8,16,3.4,W,1.2); f.c(19,6,2.7,W)
    for a in(14,40): f.l([(a,44),(a,50)],Y,1.7)
    f.l([(2.6,47.4),(5.4,50.4),(47,50.4),(54,45)],Y,2); f.p([(3.4,33.4),(46,33.4),(51,26.6),(55,28.2),(50.6,42.6),(9,44.6),(3.4,39)],(196,40,56),1.6,2.6); f.l([(3.6,34),(46.2,34),(51.4,27.4)],Y,1.7); return f


def sword():
    f=Fig(36); Y=(232,188,76)
    f.p([(16,5),(18,.4),(20,5),(20,25),(16,25)],(214,220,238),.3,1.2); f.l([(18,6.5),(18,22.5)],(174,112,246),1.2)
    f.r(17,27,2,6,(112,72,44)); f.r(10,25,16,3,Y,1); f.c(18,34,2,Y); return f


def snake_part():
    """One ring of the body, 30 units across; the game scales it down along the tail."""
    f=Fig(30); q=7.4
    f.c(15,15,13.6,(66,140,54)); f.c(15,15,12.2,(112,200,82)); f.p([(15-q,15),(15,15-q),(15+q,15),(15,15+q)],(62,136,54),.4); f.c(10.3,9.6,3.2,(168,226,130)); return f


def cat():
    f=Fig(26); k=(58,54,76)
    f.l([(20,20),(24,16),(24,10)],k,2); f.c(13,16,8,k,1.4)
    for a in(-1,1): f.p([(13+a*5,7),(13+a*5,1),(13+a,5)],k,.5)
    f.c(13,9,6,k)
    for a in(10.5,15.5): f.c(a,9,1.6,(206,244,88))
    f.c(24,9,1.8,(255,178,52)); return f


def gift(col, rib):
    f=Fig(20)
    f.r(2,8,16,11,tuple(v*.8 for v in col),1); f.r(2,8,16,8.4,col); f.r(1,5.5,18,4,tuple(min(255,v*1.1+22) for v in col),1)
    f.r(8.8,5.5,2.4,13.5,rib); f.r(2,11.6,16,2.2,rib); f.e(4.5,1.5,5.5,4.5,rib); f.e(10,1.5,5.5,4.5,rib); f.c(10,5,1.6,tuple(v*.84 for v in rib)); return f


GIFTS = ((214, 46, 56), (250, 206, 70)), ((74, 162, 240), (236, 50, 60)), ((82, 190, 100), (250, 206, 70))


def gibs():
    """Head, arm, leg per monster and one bone, two pixels per unit: never shown larger."""
    def out(f, name):
        save(name, straight(cv2.resize(f.img(.6), (round((f.n + 2 * PAD) * 2), round(f.H / f.u * 2)), interpolation=cv2.INTER_AREA)))
    for kind, skin, cloth in (('mummy', (236, 221, 178), (236, 221, 178)), ('zombie', (136, 186, 102), (78, 96, 154)),
                              ('vampire', (234, 229, 243), (46, 34, 64)), ('ghost', (236, 240, 255), (236, 240, 255))):
        f = Fig(10, 11)
        f.c(5, 5, 4.6, skin)
        for x in (3.3, 6.7):
            f.c(x, 4.7, 1, INK)
        out(f, f'gib_{kind}_head.png')
        for part, w, h, col in (('arm', 9, 3, skin), ('leg', 10, 4, cloth)):
            f = Fig(w, h)
            f.r(0, 0, w, h, col, h / 2)
            out(f, f'gib_{kind}_{part}.png')
    f = Fig(10, 4)
    f.r(1.5, 1.1, 7, 1.8, (244, 238, 222), .8)
    for x in (1.6, 8.4):
        for y in (1.2, 2.8):
            f.c(x, y, 1.15, (244, 238, 222))
    out(f, 'gib_bone.png')


def straight(img, alpha=1):
    """From colours multiplied by alpha, as cairo has them, to the ones of a png."""
    img = img.astype(np.float32)
    img[..., :3] = np.where(img[..., 3:] > 0, img[..., :3] * 255 / np.maximum(img[..., 3:], 1), 0)
    img[..., 3] *= alpha
    return img.clip(0, 255).astype(np.uint8)


FIGURES = {'mummy': mummy, 'zombie': zombie, 'vampire': vampire, 'ghost': ghost, 'knight': knight, 'sword': sword, 'spider': spider,
           'snake': snake, 'snake_part': snake_part, 'witch': witch, 'cat': cat, 'santa': santa,
           **{k: (lambda k=k: elf(k)) for k in ('elf', 'candy', 'frost', 'giftelf', 'gnome')},
           **{f'gift{i}': (lambda g=g: gift(*g)) for i, g in enumerate(GIFTS)}}

if __name__ == '__main__':
    ART.mkdir(exist_ok=True)
    for name, make in FIGURES.items():
        if not sys.argv[1:] or name in sys.argv[1:]:
            img = make().img()
            edge = max(img[0, :, 3].max(), img[-1, :, 3].max(), img[:, 0, 3].max(), img[:, -1, 3].max())
            if edge > 40:
                print('cut off at the edge:', name, edge)
            save(f'{name}.png', straight(img, .9 if name == 'ghost' else 1))
    if not sys.argv[1:]:
        gibs()
