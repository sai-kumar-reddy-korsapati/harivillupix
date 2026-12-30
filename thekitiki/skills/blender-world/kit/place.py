# SPDX-License-Identifier: GPL-3.0-or-later
"""What stands around the thing you explain: ground to the horizon, hills, trees and grass.

A cut that floats before an empty sky reads as a toy, so put real country behind it. Metres, z up, the camera looks along +y.
Nothing here is animated by keys; wind is a function of the frame inside the leaf surface.
"""
import math

import bpy
import numpy as np

from kit.materials import bark, leaf, palm_bark, plastic
from kit.mesh import UP, Soup, curve, unit
from kit.nodes import _new, _rgb, _shade
from kit.parts import copy


def _n2(x, y, scale, octaves=4, seed=0, rough=.5):
    """Smooth noise -1..1 at points, features about `scale` metres."""
    tot, amp, norm = 0., 1., 0.
    for o in range(octaves):
        u, v = x / scale + seed * 17.3 + o * 5.1, y / scale + seed * 9.7 + o * 3.3
        i, j = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
        a, b = u - i, v - j
        a, b = a * a * a * (a * (a * 6 - 15) + 10), b * b * b * (b * (b * 6 - 15) + 10)

        def h(p, q):
            k = (p * 374761393 + q * 668265263 + (seed + o) * 1442695041) & 0xffffffff
            k = ((k ^ (k >> 13)) * 1274126177) & 0xffffffff
            return ((k ^ (k >> 16)) & 0xffff) / 32767.5 - 1.
        tot = tot + amp * ((h(i, j) * (1 - a) + h(i + 1, j) * a) * (1 - b) + (h(i, j + 1) * (1 - a) + h(i + 1, j + 1) * a) * b)
        norm += amp
        amp *= rough
        scale *= .5
    return tot / norm


def hills(distance=420., height=70., arc=(-50, 50), center=(0, 0), layers=2, kind='scrub', seed=15):
    """Ranges of worn old hills on the horizon ('scrub', 'forest' or 'rock'), each layer further and taller."""
    out = []
    tint = {'scrub': ('#5f6a3a', '#8a7a5e'), 'forest': ('#35502a', '#5a6a3a'), 'rock': ('#7f7466', '#a0917c')}[kind]
    m, g = _new('hill_' + kind)
    p = g.world()
    f, big = g.fbm(.09, p), g.fbm(.012, p)
    nz = g.xyz(g.geo('Normal'))[2]
    k = (nz + (f[1] - .5) * .9).step(.55, .95)
    c = g.mix(k, g.mul(g.comb(*_rgb(tint[1])), f[1] * 1.2 + .4), g.ramp(f[1] * .7 + big[1] * .3, (.3, _shade(tint[0], .45)), (.7, _shade(tint[0], 1.2))))
    g.out(g.bsdf(c, 1., f[1] * 5., specular_ior_level=.1))
    for j in range(layers):
        D, Hh = distance * (1 + .75 * j), height * (1 + .55 * j)
        a = np.radians(np.linspace(arc[0] - 12, arc[1] + 12, 260))
        t = np.linspace(0, 1, 60)
        A, T = np.meshgrid(a, t)
        R = D + (T - .5) * Hh * 5
        X, Y = center[0] + np.sin(A) * R, center[1] + np.cos(A) * R
        ridge = 1 - np.abs(_n2(X, Y, Hh * 4., 5, seed + j, .52)) * 1.7
        prof = np.sin(np.pi * T) ** .8
        Z = Hh * prof * np.clip(.5 + .75 * _n2(X, Y, Hh * 7, 2, seed + 7 + j), .08, 1.4) * (.45 + .55 * ridge) - 4
        s = Soup()
        s.add(np.stack([X, Y, Z], -1)[:, ::-1])
        out.append(s.object('hills', [m]))
        out[-1].visible_shadow = False
    return out


def country(land, reach=1500., color=None):
    """The ground going on behind and beside a ground.block() up to the horizon, at the height of the block's rear edge."""
    kinds = {'grass': ('#4d6626', '#8c8f3c'), 'stubble': ('#8a5a2c', '#c79a52'), 'dry': ('#8d4a2c', '#c27a48'), 'yard': ('#99683f', '#c79a6c')}
    dark, light = (_shade(color, .6), color) if color else kinds[land.surface]
    m, g = _new('country')
    p = g.world()
    f, big = g.fbm(.5, p, box=False), g.fbm(.045, p, box=False)
    g.out(g.bsdf(g.ramp(f[1] * .45 + big[1] * .55, (.25, dark), (.75, light)), 1., f[1] * .08, specular_ior_level=.1))
    z0, z1, back = land.height(land.left), land.height(land.right), land.back
    s = Soup()
    x = [-reach, land.left, *np.linspace(land.left, land.right, 60)[1:-1], land.right, reach]
    z = np.array([land.height(v) for v in x])
    s.add([[(a, back, b) for a, b in zip(x, z)], [(a, reach, b) for a, b in zip(x, z)]])
    s.add([[(-reach, 0., z0), (land.left, 0., z0)], [(-reach, back, z0), (land.left, back, z0)]])
    s.add([[(land.right, 0., z1), (reach, 0., z1)], [(land.right, back, z1), (reach, back, z1)]])
    o = s.object('country', [m])
    o.visible_shadow = False                                   # a plain this big shades itself and flips between sun and shade
    return o


# ---------------------------------------------------------------- palms

def _frond(s, rs, base, az, elev, length, leaflets, width, mat, tint, sway0=.25):
    """One feather leaf: arching midrib with drooping leaflets on both sides."""
    out = np.array([math.cos(az), math.sin(az), 0.])
    d = out * math.cos(elev) + UP * math.sin(elev)
    t = np.linspace(0, 1, 9)
    bend = length * (.22 + .30 * max(0., math.cos(elev)))
    rib = base + d * (length * t)[:, None] - UP * (bend * t ** 2.3)[:, None]
    side0 = np.cross(out, UP)
    rib = rib + side0 * (rs.normal(0, .06) * length * t ** 2)[:, None]
    s.tube(rib, np.linspace(.035, .006, 9), 4, mat, sway=sway0 + .55 * t, tint=min(1., tint + .3))
    k = np.linspace(.14, .99, leaflets)
    pos = np.stack([np.interp(k, t, rib[:, i]) for i in range(3)], -1)
    tan = unit(np.stack([np.interp(k, t, np.gradient(rib[:, i])) for i in range(3)], -1))
    side = unit(np.cross(tan, UP))
    up = np.cross(side, tan)
    ln = length * .235 * np.sin(np.pi * np.clip(k * .82 + .16, 0, 1)) ** .7
    for sg in (-1, 1):
        fwd = .45 + .7 * k ** 2
        dv = side * sg + tan * fwd[:, None] + up * (.28 - .3 * k)[:, None] + rs.normal(0, .07, (leaflets, 3))
        s.leaves(pos, dv, ln * rs.uniform(.85, 1.1, leaflets), width * rs.uniform(.8, 1.15, leaflets), rows=4, droop=.42 + .25 * rs.random(leaflets),
                 shape='blade', mat=mat, sway=(sway0 + .3, 1.), tint=np.clip(tint + rs.normal(0, .08, leaflets), 0, 1), up=up)


def _palm(rs, height=11., lean=.12, far=False):
    """mats: trunk, leaf, dry leaf, nut."""
    s = Soup()
    a = rs.uniform(0, 6.28)
    t = np.linspace(0, 1, 6 if far else 14)
    ln = lean * height
    path = np.stack([np.cos(a) * ln * t ** .8, np.sin(a) * ln * t ** .8, height * t], -1)
    path[:, 0] += rs.normal(0, .02) * height * np.sin(t * 3.1)
    s.tube(path, .13 + .16 * np.exp(-t * 14) + .03 * (1 - t), 6 if far else 12, 0, sway=t * .12)
    top = path[-1] + UP * .05
    n = 18 if far else 27
    for i in range(n):
        k = i / (n - 1)
        _frond(s, rs, top, i * 2.39996 + rs.normal(0, .12), math.radians(86 - 112 * k) + rs.normal(0, .07), rs.uniform(4., 4.9) * (.72 + .28 * min(1, k * 3)),
               22 if far else 58, .16 if far else .062, 1, .1 + .55 * k ** 2)
    for i in range(1 if far else 3):
        _frond(s, rs, top - UP * .2, rs.uniform(0, 6.28), math.radians(-62), 3.4, 14 if far else 36, .12 if far else .05, 2, .8, .1)
    if not far:
        m = rs.integers(7, 14)
        ang = rs.uniform(0, 6.28, m)
        s.ball(top + np.stack([np.cos(ang) * .3, np.sin(ang) * .3, rs.uniform(-.55, -.18, m)], -1), rs.uniform(.10, .135, m), 1.2, 3)
    return s


def _fan_palm(rs, height=13., far=False):
    """Black straight trunk, round crown of stiff fans. mats: trunk, leaf, dry leaf, nut."""
    s = Soup()
    t = np.linspace(0, 1, 5 if far else 12)
    path = np.stack([rs.normal(0, .02) * height * t ** 2, rs.normal(0, .02) * height * t ** 2, height * t], -1)
    s.tube(path, .2 + .12 * np.exp(-t * 12) - .03 * t, 6 if far else 12, 0, sway=t * .05)
    top = path[-1]
    n = 22 if far else 38
    for i in range(n):
        k = i / (n - 1)
        az, el = i * 2.39996, math.radians(80 - 135 * k)
        d = np.array([math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)])
        pet = 1.15 * rs.uniform(.85, 1.1)
        end = top + d * pet
        s.tube(np.stack([top, top + d * pet * .5, end]), .03, 4, 1 if k < .8 else 2, sway=np.array([.05, .1, .2]), tint=.7)
        side = unit(np.cross(d, UP) + 1e-6)
        fup = np.cross(side, d)
        seg = 13 if far else 30
        th = np.linspace(-2.0, 2.0, seg)
        dv = d * np.cos(th)[:, None] + side * np.sin(th)[:, None] + fup * (.22 + rs.normal(0, .05, seg))[:, None]
        s.leaves(np.repeat(end[None], seg, 0), dv, .98 * (.82 + .18 * np.cos(th * .7)) * rs.uniform(.93, 1.05, seg), .27 if far else .125, rows=3, droop=.10 + .3 * k,
                 shape='strip', mat=1 if k < .86 else 2, sway=(.2, .6), tint=.2 + .5 * k, up=fup)
    if not far:
        m = 12
        ang = rs.uniform(0, 6.28, m)
        s.ball(top + np.stack([np.cos(ang) * .34, np.sin(ang) * .34, rs.uniform(-.4, 0, m)], -1), .1, 1., 3)
    return s


# ---------------------------------------------------------------- broad-leaved trees

TREES = {   # crown width, crown height, trunk height share, trunk radius, clumps, leaves a clump, leaf length, width, droop, gap
    'round': dict(w=9., h=6.5, bole=.28, r=.38, clumps=190, leaves=115, L=.30, W=.085, droop=.9, flat=.75),
    'airy': dict(w=8., h=6.5, bole=.34, r=.28, clumps=170, leaves=130, L=.24, W=.055, droop=.6, flat=.85),
    'giant': dict(w=16., h=8.5, bole=.30, r=.9, clumps=330, leaves=100, L=.30, W=.17, droop=.5, flat=.6),
    'wide': dict(w=11., h=8., bole=.28, r=.5, clumps=240, leaves=120, L=.22, W=.075, droop=.4, flat=.7),
    'tall': dict(w=9., h=9., bole=.3, r=.5, clumps=200, leaves=90, L=.25, W=.17, droop=1.1, flat=.95),
    'bush': dict(w=2., h=1.4, bole=.05, r=.05, clumps=34, leaves=60, L=.11, W=.05, droop=.3, flat=.8),
}


def _broad(rs, kind='round', height=9., far=False):
    """Trunk, limbs reaching to clumps of leaves in a lumpy crown. mats: bark, leaf."""
    k = TREES[kind]
    f = height / (k['h'] / (1 - k['bole']) if k['bole'] < .2 else k['h'] / (1 - k['bole'] * .8))
    w, h = k['w'] * f, k['h'] * f
    z0 = height - h
    n = int(k['clumps'] * (.38 if far else 1.))
    # lumpy crown: points near the surface of several overlapping lobes
    lobes = 7 if kind != 'bush' else 4
    lc = np.stack([np.cos(np.arange(lobes) * 2.4) * w * .25, np.sin(np.arange(lobes) * 2.4) * w * .25, rs.uniform(-.12, .24, lobes) * h], -1)
    lc[0] = (0, 0, h * .2)
    which = rs.integers(0, lobes, n)
    d = unit(rs.normal(size=(n, 3)))
    d[:, 2] = np.where(d[:, 2] < -.35, -d[:, 2], d[:, 2])
    C = lc[which] + d * np.array([w * .27, w * .27, h * .32 * k['flat'] / .75]) * rs.uniform(.55, 1.05, (n, 1))
    C[:, 2] += z0 + h * .5
    s = Soup()
    fork = np.array([rs.normal(0, .02) * height, rs.normal(0, .02) * height, height * k['bole']])
    rad = k['r'] * f
    if kind != 'bush':
        t = np.linspace(0, 1, 7)
        flare = 1 + 1.1 * np.exp(-t * 9)
        s.tube(np.stack([fork[0] * t ** 2, fork[1] * t ** 2, fork[2] * t - .1], -1), rad * flare * (1 - .25 * t), 8 if far else 14, 0)
    # limbs: one to each lobe, then a branch to every clump
    for j in range(lobes):
        e = lc[j] + UP * (z0 + h * .42)
        bend = (fork + e) / 2 + np.array([rs.normal(0, .06) * w, rs.normal(0, .06) * w, -.05 * h])
        limb = curve([fork, bend, e], 6 if far else 10)
        s.tube(limb, np.linspace(rad * .55, rad * .16, len(limb)), 5 if far else 9, 0, sway=np.linspace(0, .1, len(limb)))
        idx = np.where(which == j)[0]
        if len(idx) and (not far or kind == 'giant'):
            st = limb[rs.integers(len(limb) // 2, len(limb), len(idx))]
            u = np.linspace(0, 1, 5)[None, :, None]
            pth = st[:, None] * (1 - u) + C[idx][:, None] * u + UP * (-.05 * h * np.sin(np.pi * u))
            s.tube(pth, np.linspace(rad * .11, rad * .025, 5)[None], 4, 0, sway=np.linspace(.05, .3, 5)[None])
    if kind == 'giant':
        m = 14 if far else 34
        a, r = rs.uniform(0, 6.28, m), w * rs.uniform(.08, .36, m)
        zt = z0 + h * rs.uniform(.1, .3, m)
        zb = np.where(rs.random(m) < .55, 0., zt * rs.uniform(.25, .7, m))
        u = np.linspace(0, 1, 6)
        x = (np.cos(a) * r)[:, None] + rs.normal(0, .05, (m, 6)).cumsum(1)
        y = (np.sin(a) * r)[:, None] + rs.normal(0, .05, (m, 6)).cumsum(1)
        s.tube(np.stack([x, y, zt[:, None] * (1 - u) + zb[:, None] * u], -1), (rs.uniform(.02, .1, m)[:, None] * f), 5, 0)
    ln = int(k['leaves'] * (.34 if far else 1.))
    big = 2.1 if far else 1.
    R = w * (.105 if kind != 'bush' else .2)
    ld = unit(rs.normal(size=(n * ln, 3)))
    CC = np.repeat(C, ln, 0)
    B = CC + ld * R * rs.uniform(.25, 1., (n * ln, 1)) ** .6 * np.array([1.15, 1.15, .8])
    out = unit(CC - np.array([0, 0, z0 + h * .3]))
    D = ld * .7 + out * .5 + rs.normal(0, .35, ld.shape)
    size = f if kind == 'bush' else 1.
    tint = np.clip(np.repeat(rs.normal(.42, .16, n), ln) + rs.normal(0, .1, n * ln) + .18 * ld[:, 2], 0, 1)
    s.leaves(B, D, k['L'] * big * size * rs.uniform(.7, 1.2, n * ln), k['W'] * big * size * 1.25, rows=2 if far else 3, droop=k['droop'] * .6, fold=0.,
             shape='leaf' if not far else 'strip', mat=1, sway=(.35, .8), tint=tint)
    return s


# ---------------------------------------------------------------- small plants

def _tuft(rs, blades=26, height=.5, spread=.1, width=.008, droop=.5, rows=4, lean=.5, tint=(.4, .15), sway=1.):
    """One tuft of grass."""
    a, r = rs.uniform(0, 6.28, blades), spread * rs.random(blades) ** .5
    B = np.stack([np.cos(a) * r, np.sin(a) * r, np.zeros(blades)], -1)
    ln = rs.random(blades) * lean
    b = a + rs.normal(0, .8, blades)
    D = np.stack([np.cos(b) * ln, np.sin(b) * ln, np.ones(blades)], -1)
    s = Soup()
    s.leaves(B, D, height * rs.uniform(.6, 1.1, blades), width, rows=rows, droop=droop * (.3 + ln * 1.4), shape='blade', sway=(0., sway), tint=np.clip(rs.normal(*tint, blades), 0, 1), up=np.array([.3, .9, .1]))
    return s


# ---------------------------------------------------------------- planting

_HEIGHT = {'palm': 11., 'fan_palm': 13., 'round': 9., 'airy': 9., 'giant': 12., 'wide': 11., 'tall': 12., 'bush': 1.3}


def _coats(kind):
    if kind in ('palm', 'fan_palm'):
        dry = leaf('#7f6845', vary=.35, light=.2, gloss=.7, wind=.10)
        return ([palm_bark(), leaf('#557a26', gloss=.38, wind=.16), dry, plastic('#8b8a3a', dust=0.)] if kind == 'palm'
                else [palm_bark('#4b4642', 5.), leaf('#55703a', gloss=.45, wind=.05), dry, plastic('#2a2018', dust=0.)])
    trunk, green = {'round': ('#6f6250', '#3b5c22'), 'airy': ('#5c4c40', '#64863a'), 'giant': ('#8b8072', '#44682a'),
                    'wide': ('#4f453d', '#56733a'), 'tall': ('#94897a', '#5b8434'), 'bush': ('#6f6250', '#56752f')}[kind]
    return [bark(trunk), leaf(green, gloss=.4, wind=.10)]


def tree(kind='round', location=(0, 0, 0), height=None, seed=1, far=False):
    """One tree, height in metres: 'palm', 'fan_palm', 'round', 'airy', 'giant' (hanging roots), 'wide', 'tall' or 'bush'. far=True is the light version for more than about 28 m."""
    rs, h = np.random.default_rng(seed), height or _HEIGHT[kind]
    s = _palm(rs, h, far=far) if kind == 'palm' else _fan_palm(rs, h, far=far) if kind == 'fan_palm' else _broad(rs, kind, h, far)
    o = s.object(kind, _coats(kind))
    o.location, o.rotation_euler.z = location, seed * 1.7
    return o


def trees(kind, points, height=None, scale=(.8, 1.15), seed=1, far=True, shadow=False):
    """One tree kind at many (x, y, z) points; two meshes shared by all copies, so a hundred cost little memory."""
    rs = np.random.default_rng(seed)
    first = [tree(kind, (0, 0, 0), height, seed + i, far) for i in range(2)]
    out = []
    for i, p in enumerate(points):
        o = first[i] if i < 2 else copy(first[i % 2], kind)
        k = rs.uniform(*scale)
        o.location, o.scale, o.rotation_euler.z = p, (k, k, k), rs.uniform(0, 6.28)
        o.visible_shadow = shadow
        out.append(o)
    for o in first[len(out):]:
        bpy.data.objects.remove(o)
    return out


def treeline(center=(0, 0, 0), distance=(70, 120), arc=(-60, 60), count=40, kinds=('round', 'airy', 'wide', 'bush'), seed=5):
    """A belt of far trees over an arc of directions in degrees (0 = +y); center sets the ground height."""
    rs, out = np.random.default_rng(seed), []
    for i, kind in enumerate(kinds):
        n = max(1, count // len(kinds))
        a, r = np.radians(rs.uniform(*arc, n)), rs.uniform(*distance, n)
        P = np.stack([center[0] + np.sin(a) * r, center[1] + np.cos(a) * r, np.full(n, center[2] - .1)], -1)
        out += trees(kind, P, scale=(1.6, 3.6) if kind == 'bush' else (.75, 1.15), seed=seed + i)
    return out


def grass(points, height=.35, spread=.12, blades=26, color='#64812f', wind=.03, seed=4):
    """Tufts of single blades at (x, y, z) points, all in one mesh: for the metre next to the lens, not for fields."""
    rs, s = np.random.default_rng(seed), Soup()
    for p in points:
        t = _tuft(rs, blades, height * rs.uniform(.7, 1.2), spread)
        s.v.append(t.v[0] + np.asarray(p, float))
        s.q.append(t.q[0] + s.n)
        for a, b in ((s.m, t.m), (s.s, t.s), (s.t, t.t), (s.sm, t.sm)):
            a.append(b[0])
        s.n += t.n
    return s.object('grass', [leaf(color, wind=wind)])
