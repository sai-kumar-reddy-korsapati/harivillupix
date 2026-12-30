# SPDX-License-Identifier: GPL-3.0-or-later
"""Procedural surfaces and a material-based cutaway.

Units are metres. Colours are '#rrggbb' or linear (r, g, b). Each function returns a Material: paint(obj, soil('red', wet=.4)).
Surfaces are made in object space: apply scale, or a scaled box gets stretched grain. SLOW marks what only one shot can afford.
"""
import functools
import math
import zlib

import bpy
from mathutils import Vector

from kit.nodes import _G, _S, _lerp, _new, _rgb, _shade


def mat(fn):
    """Same arguments give the same material, so nothing is compiled twice."""
    def wrap(*a, **k):
        key = 'kit_%s_%08x' % (fn.__name__, zlib.crc32(repr((a, sorted(k.items()))).encode()))
        old = bpy.data.materials.get(key)
        if old:
            return old
        m = fn(*a, **k)
        m.name = key
        return m
    return functools.update_wrapper(wrap, fn)


def paint(obj, mat):
    """Put one material on an object (and return the object)."""
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def _soaked(g, col, rough, h, wet, big, dark=.3, level=0.):
    """Wet a surface: darker everywhere, mirror-flat water in the low patches."""
    pool = big.step(.34 + wet * .2, .28 + wet * .2)
    col = g.mul(col, g.mixf(pool, 1. - .6 * wet, dark))
    rough = g.mixf(pool, rough * (1. - .55 * wet), .03)
    return col, rough, g.mixf(pool, h, level)


# ---------------------------------------------------------------- earth and stone

@mat
def soil(kind='red', color=None, wet=0.):
    """Bare earth: 'red' laterite, 'brown' field soil, 'dry' pale dust with pebbles, 'cracked' drought ground, 'rocky' scree. wet 0..1 darkens it and leaves puddles."""
    m, g = _new('soil')
    scan, tint = {'red': ('dirt_dry', '#94614a'), 'brown': ('dirt_dry', '#745a45'), 'dry': ('dirt_dry', '#ab917a'),
                  'cracked': ('cracked_earth', '#9c8672'), 'rocky': ('rocky_ground', '#8b7d70')}[kind]
    c, r, h = g.scan(scan, color or tint, hide_tiles=True)
    f, big = g.fbm(1.7), g.fbm(.3)
    c = g.mix(f[1].step(.45, .8) * .5, c, _shade(color or tint, .5))
    h = h + f[1] * .022 + big[0] * .15
    if wet:
        c, r, h = _soaked(g, c, r, h, wet, big[0] * .6 + f[0] * .4, level=.12)
    g.out(g.bsdf(c, r, h, specular_ior_level=.5 if wet else .25))
    return m


@mat
def mud(color='#5b4030', shine=.6):
    """Churned wet mud with standing water in the hollows (shine 0..1 = how wet)."""
    m, g = _new('mud')
    c, r, h = g.scan('mud_wet', color, hide_tiles=True)
    f, big = g.fbm(1.1), g.fbm(3.5)
    c, r, h = _soaked(g, c, r * .8, h + f[1] * .16 + big[1] * .04, shine, f[0], .45, .10)
    g.out(g.bsdf(c, r, h))
    return m


@mat
def sand(color='#c2a47a', wet=0.):
    """River or beach sand with wind ripples and small shells."""
    m, g = _new('sand')
    c, r, h = g.scan('sand_coastal', color, hide_tiles=True)
    x, y, _ = g.xyz(g.p())
    big = g.fbm(.4)
    rip = ((x * .9 + y * .35 + big[0] * 5.) * 34.).sin()
    g.out(g.bsdf(g.mul(c, 1. - .6 * wet), .92 - .6 * wet, h + rip * (.004 * (1 - wet)) + big[0] * .1))
    return m


@mat
def gravel(color='#8d8780', size=1.):
    """Loose crushed stone or metal chips (size 1 = 2 cm stones)."""
    m, g = _new('gravel')
    c, r, h = g.scan('gravel_grey', color, size=2. * size, hide_tiles=True, vary=.5)
    f = g.fbm(1.)
    c = g.mix(f[1].step(.5, .8) * .5, c, '#7a5f47')
    g.out(g.bsdf(c, .9, h * 1.4 + f[1] * .05))
    return m


@mat
def rock(color='#85776a', moss=0., layers=.6):
    """Natural rock face: strata, cracks, stains (moss 0..1, layers 0..1 = how banded)."""
    m, g = _new('rock')
    p = g.p()
    x, y, z = g.xyz(p)
    c, r, h = g.scan('rocky_ground', color, vary=.5)
    f = g.fbm(1.3)
    band = g.fbm(1., g.comb(x * .22, y * .22, z * 2.2 + f[0] * 1.2))
    c = g.mul(c, band[1] * (1.2 * layers) + (1. - .6 * layers))
    crack = f[2].step(.10, .0)
    c = g.mix(crack * .8, c, _shade(color, .14))
    if moss:
        nz = g.xyz(g.geo('Normal'))[2]
        k = (nz * .5 + f[1] - .55 + moss * .45).step(.35, .6) * moss
        c = g.mix(k, c, g.ramp(g.fbm(12.)[1], (.3, '#1c2a0c'), (.7, '#55682a')))
    g.out(g.bsdf(c, .88, h + band[1] * (.14 * layers) + f[1] * .1 - crack * .06))
    return m


@mat
def granite(color='#8d8883', polish=0., wet=0.):
    """Speckled granite, rough cut to mirror polished (polish 0..1)."""
    m, g = _new('granite')
    r, r2, _ = g.xyz(g.cells(g.p(), 170.)[1])
    f = g.fbm(3.)
    col = g.ramp(r * .8 + f[0] * .3, (.12, '#1d1b1a'), (.3, _shade(color, .7)), (.62, color), (.9, '#d6cfc6'))
    col = g.mix(wet * .8, col, _shade(color, .22))
    rough = max(.06, .72 - .62 * max(polish, wet * .85))
    g.out(g.bsdf(col, f[1] * .15 + rough - .06, g.fbm(30.)[1] * (.008 * (1 - polish)) + f[1] * (.02 * (1 - polish)) if polish < 1 else None))
    return m


@mat
def old_stone(color='#7d7064', kind='blocks', wet=0., soot=.4, size=None):
    """Old worked granite: 'blocks' in rows, 'carved' relief panels, 'floor' slabs, 'plain' dressed face. wet shines, soot adds black streaks."""
    m, g = _new('old_stone')
    scan = {'blocks': 'sandstone_blocks_large', 'carved': 'carved_stone_relief', 'floor': 'stone_floor_tiles', 'plain': 'rubble_stone_wall'}[kind]
    if kind == 'plain':
        c, r, h = g.scan('concrete_brushed', color)
    else:
        c, r, h = g.scan(scan, color, size=size)
    x, y, z = g.xyz(g.p())
    f, fine = g.fbm(1.1), g.fbm(9.)
    c = g.mul(c, fine[1] * .9 + .55)
    if soot:
        streak = g.fbm(1.6, g.comb(x * 2.2, y * 2.2, z * .2))[1]
        c = g.mix(streak.step(.48, .8) * soot, c, _shade(color, .14))
    c = g.mix(f[3].step(.75, 1.) * fine[1] * .5, c, '#8d8f70')       # lichen
    h = h + fine[1] * .008 + f[0] * .02
    if wet:
        c, r, h = _soaked(g, c, r, h, wet, f[0], .4, .012)
    g.out(g.bsdf(c, r, h))
    return m


@mat
def paving(kind='slate', color=None, wet=0.):
    """Laid floors: 'slate' crazy slabs, 'cobble', 'sandstone', 'stone' tiles, 'marble', 'terracotta', 'glazed', 'granite'."""
    m, g = _new('paving')
    scan = {'slate': 'slate_floor_slabs', 'cobble': 'cobble_old', 'sandstone': 'red_sandstone_paving', 'stone': 'stone_floor_tiles',
            'marble': 'marble_floor_tiles', 'terracotta': 'terracotta_tiles', 'glazed': 'glazed_tiles', 'granite': 'granite_tiles_dark'}[kind]
    c, r, h = g.scan(scan, color)
    f = g.fbm(.8)
    if wet:
        c, r, h = _soaked(g, c, r, h, wet, f[0], .4, .01)
    g.out(g.bsdf(c, r, h))
    return m


@mat
def concrete(color='#9b958c', age=.4, wet=0., forms=True):
    """Cast concrete with board joints, pores and rain stains (age 0..1; forms=False for a trowelled floor)."""
    m, g = _new('concrete')
    c, r, h = g.scan('concrete_brushed', color, hide_tiles=True)
    x, y, z = g.xyz(g.p())
    f = g.fbm(1.)
    if forms:
        j = g.n('ShaderNodeTexBrick', dict(offset=0.), out=1, vector=g.box(), scale=1., mortar_size=.005, mortar_smooth=.4, brick_width=2.4, row_height=1.2)
        c = g.mix(j * .55, c, _shade(color, .35))
        h = h - j * .008
    if age:
        streak = g.fbm(1.8, g.comb(x * 2.4, y * 2.4, z * .22))[1]
        c = g.mix(streak.step(.5 - .08 * age, .85) * age, c, _shade(color, .22))
    if wet:
        c, r, h = _soaked(g, c, r, h, wet, f[0], .4, .003)
    g.out(g.bsdf(c, r, h + f[1] * .006, specular_ior_level=.4))
    return m


def cast(color="#a8a297", stain=.4, seams=0.):
    """Add smooth cast concrete with pores, stains and optional formwork seams spaced in metres."""
    m, g = _new("cast concrete")
    x, y, z = g.xyz(g.p())
    cloud, grain = g.fbm(.7), g.fbm(9.)
    c = g.ramp(cloud[1] * .75 + grain[1] * .25, (.25, _shade(color, .78)), (.55, color), (.85, _shade(color, 1.16)))
    run = g.fbm(1.4, g.comb(x * 3., y * 3., z * .18))[1].step(.52, .85)
    c = g.mix(run * stain, c, _shade(color, .42))
    pore = g.fbm(26.)[1].step(.76, .86)
    c = g.mix(pore * .35, c, _shade(color, .4))
    h = grain[0] * .0012 - pore * .0015
    if seams:
        line = ((z / seams).fract() - .5).abs().step(.485, .497)
        c, h = g.mix(line * .5, c, _shade(color, .45)), h - line * .004
    g.out(g.bsdf(c, cloud[0] * .15 + .72, h, specular_ior_level=.35))
    return m

@mat
def plaster(color='#d9c79a', age=.4, ground=0., clean=None):
    """Lime-washed or painted wall: patchy colour, peeling to old plaster, rain streaks, splash dirt up from the ground height. clean=(low, high) keeps peeling and streaks off the wall between those heights of the object."""
    m, g = _new('plaster')
    c, r, h = g.scan('lime_plaster_old', color, vary=.2)
    bare = g.scan('clay_plaster', '#9a7a5c', vary=.2)[0]
    x, y, z = g.xyz(g.p())
    f, fine = g.fbm(.9), g.fbm(6.)
    c = g.mix(.45, c, color)
    chip = (f[1] * .6 + fine[1] * .4).step(.72 - .16 * age, .74 - .16 * age)
    worn = 1.
    if clean:                                                  # old age shows at the foot of a wall and under its top edge
        z0 = g.xyz(g.tex('Object'))[2]
        worn = ((z0 - clean[0] + (f[1] - .5) * 1.1).step(.35, -.25) + (clean[1] - z0 + (f[1] - .5) * 1.1).step(.35, -.25)).sat()
        chip = chip * worn
    c = g.mix(chip, c, bare)
    streak = g.fbm(1.7, g.comb(x * 2.6, y * 2.6, z * .16))[1]
    c = g.mix(streak.step(.55 - .1 * age, .9) * age * (.8 if not clean else worn * .6 + .2), c, _lerp(_shade(color, .2), '#26241f', .5))
    wz = g.xyz(g.world())[2]
    c = g.mix((wz - ground + (fine[1] - .5) * .9).step(.8, .05) * (.3 + .5 * age), c, '#6b4a33')
    g.out(g.bsdf(c, .92, h * .7 - chip * .004, specular_ior_level=.3))
    return m


@mat
def brick(color='#99644e', kind='old', wear=.4):
    """Brickwork: 'old' burnt brick, 'block' laterite or cement block, 'rubble' random stone wall."""
    m, g = _new('brick')
    scan = {'old': 'brick_old_red', 'block': 'laterite_block_wall', 'rubble': 'rubble_stone_wall'}[kind]
    c, r, h = g.scan(scan, None, vary=.45)
    tone = _lerp((1, 1, 1), tuple(a / .3 for a in _rgb(color)), .75)
    c = g.mul(c, tone)
    f = g.fbm(1.2)
    c = g.mix(f[3].step(.8, 1.) * wear, c, '#b5a797')
    g.out(g.bsdf(c, .92, h + f[1] * .01))
    return m


@mat
def asphalt(wet=0., color='#38383a', worn=.5):
    """Road surface with stone chips, tar patches and dust; wet leaves puddles that mirror the lights."""
    m, g = _new('asphalt')
    c, r, h = g.scan('gravel_grey', None, size=1.1, hide_tiles=True, vary=.5)
    f, big = g.fbm(1.5), g.fbm(.35)
    c = g.mul(g.vec('MULTIPLY', c, c), tuple(a / .13 for a in _rgb(color)))       # squared: pale chips in dark tar
    c = g.mul(c, f[1] * .7 + .65)
    crack = big[2].step(.02, 0.) * worn
    c = g.mix(crack, c, '#0c0b0b')
    c = g.mix((big[1] * .6 + f[1] * .4).step(.45, .8) * (.6 * worn * (1 - wet)), c, '#8d7759')
    h = h * .35 + f[0] * .015 - crack * .02
    if wet:
        c, r, h = _soaked(g, c, r, h, wet, big[0] * .55 + f[0] * .45, .3, .012)
    g.out(g.bsdf(c, r, h))
    return m


# ---------------------------------------------------------------- metal

@mat
def steel(color='#b9bcc0', rough=.32, scratches=.4):
    """Bare or galvanised steel with smudges and fine scratches."""
    m, g = _new('steel')
    f = g.fbm(4.)
    x, y, z = g.xyz(g.p())
    line = g.fbm(4., g.comb(x * 1.5, y * 1.5, z * 30.))[1]
    g.out(g.bsdf(g.ramp(f[1], (.3, _shade(color, .62)), (.7, color)), f[1] * .35 + rough - .17 + line * .14 * scratches,
                 line * (.0005 * scratches) + f[0] * .001, metallic=1.))
    return m


def brushed(color="#b9bbbb"):
    """Add brushed stainless steel with fine grain running along local z in metres."""
    m, g = _new("brushed steel")
    x, y, z = g.xyz(g.p())
    grain = g.fbm(9., g.comb(x * 14., y * 14., z * .25))[1]
    soft = g.fbm(.8)[0]
    g.out(g.bsdf(g.ramp(grain * .6 + soft * .4, (.3, _shade(color, .86)), (.7, color)), grain * .12 + .26, grain * .0002, metallic=1.))
    return m

@mat
def rust(color=None, depth=1.):
    """Fully rusted iron: orange bloom over dark scale."""
    m, g = _new('rust')
    c, r, h = g.scan('rusted_iron', color, vary=.6)
    f = g.fbm(14.)
    g.out(g.bsdf(g.mul(c, f[1] * .8 + .6), .85, h * depth + f[1] * (.004 * depth), metallic=.2))
    return m


@mat
def painted_metal(color='#d8971a', wear=.35, dirt=.4):
    """Painted steel for machines and vehicles: chips to rust on edges, scratches, dust on top faces."""
    m, g = _new('painted_metal')
    f, fine = g.fbm(3.), g.fbm(22.)
    edge = 1. - g.ao(.05, inside=True)
    hit = f[1] * .6 + fine[1] * .4 + edge * (.5 * min(1., wear * 2))
    chip, halo = hit.step(.86 - .24 * wear, .88 - .24 * wear), hit.step(.78 - .24 * wear, .88 - .24 * wear)
    c = g.ramp(f[0], (.2, _shade(color, .8)), (.8, _shade(color, 1.06)))
    c = g.mix(halo * .5, c, '#6d3517')
    c = g.mix(chip, c, g.ramp(fine[1], (.3, '#2a140b'), (.7, '#8a4522')))
    nz = g.xyz(g.geo('Normal'))[2]
    x, y, z = g.xyz(g.p())
    run = g.fbm(3., g.comb(x * 2., y * 2., z * .15))[1].step(.5, .85)
    dust = (nz.step(.3, .95) * (f[1] * .8 + .4) + run * .35).sat() * dirt
    c = g.mix(dust, c, '#8a7358')
    g.out(g.bsdf(c, g.mixf(dust, g.mixf(chip, f[0] * .2 + .22, .85), .9), chip * -.0012 + f[0] * .0006, coat_weight=.35, coat_roughness=.18))
    return m


def enamel(color):
    """Add smooth enamel with a clear coat and dust mapped in object-space metres."""
    m, g = _new(f"enamel {color}")
    f = g.fbm(2.)
    c = g.mix(f[1].step(.45, .9) * .05, color, "#8a7f70")
    g.out(g.bsdf(c, f[1] * .1 + .3, coat_weight=1., coat_roughness=.04))
    return m

@mat
def sheet_roof(color='#8d959a', rusty=.4):
    """Corrugated tin roofing with rust runs (color tints it: blue, green or bare)."""
    m, g = _new('sheet_roof')
    c, r, h = g.scan('galvanized_corrugated', color)
    f = g.fbm(1.4)
    k = f[1].step(.72 - .3 * rusty, .85 - .2 * rusty)
    c = g.mix(k, c, g.ramp(g.fbm(9.)[1], (.3, '#4a2110'), (.7, '#a35a2b')))
    g.out(g.bsdf(c, g.mixf(k, .42, .9), h, metallic=(1. - k) * .75))
    return m


@mat
def metal(kind='gold', rough=.24, tarnish=.25, hammered=False):
    """Gold, brass, copper, bronze, silver or iron with handling marks and darker tarnish in the hollows."""
    col, dark = {'gold': ('#ffc65c', '#8a4d12'), 'brass': ('#e3b259', '#4d3314'), 'copper': ('#e08b62', '#40201a'),
                 'bronze': ('#b57f45', '#2c2417'), 'silver': ('#e8e6e0', '#4a463f'), 'iron': ('#6b6765', '#1d1a19')}[kind]
    m, g = _new('metal')
    f = g.fbm(9.)
    old = (f[1] + (1. - g.ao(.03)) * .6).step(.8 - .4 * tarnish, 1.1 - .4 * tarnish)
    c = g.mix(old * min(1., tarnish * 2.2), g.ramp(f[0], (.2, _shade(col, .82)), (.8, col)), dark)
    h = g.fbm(60.)[1] * .0003 + f[0] * .001
    if hammered:
        h = h + g.cells(g.p(), 45.)[0] * .004
    g.out(g.bsdf(c, f[1] * .2 + rough - .1 + old * .25, h, metallic=1.))
    return m


@mat
def molten(heat=1., color='#ff5a12'):
    """Glowing liquid metal or lava with dark skin breaking apart and flowing."""
    m, g = _new('molten')
    p, t = g.p(), g.time()
    x, y, z = g.xyz(p)
    warp = g.fbm(1.4, g.comb(x - t * .06, y, z))
    n = g.fbm(2.4, g.comb(x + warp[0] * .8 - t * .14, y + warp[1] * .8 + t * .05, z))[1]
    skin = n.step(.50 + .14 * heat, .64 + .14 * heat)
    hot = g.ramp(n, (.2, '#fff0b0'), (.42, '#ffb030'), (.56, color), (.72, '#a81a04'))
    g.out(g.bsdf('#140b08', .45, skin * .02 + n * .02, emission_color=hot, emission_strength=(1. - skin * .94) * 3.2 * heat))
    return m


# ---------------------------------------------------------------- wood, plant and cloth

def _turn(g, along):
    """Object position turned so the scan's vertical runs along the chosen axis."""
    x, y, z = g.xyz(g.p())
    return {'z': g.comb(x, y, z), 'x': g.comb(z, y, x), 'y': g.comb(x, z, y)}[along]


@mat
def wood(kind='planks', color=None, along='z', polish=.0):
    """Wood: 'planks' grey weathered boards, 'teak' clean grain, 'painted' flaking boards, 'plywood'. along = axis the grain runs on; polish 0..1."""
    m, g = _new('wood')
    scan = {'planks': 'planks_weathered', 'teak': 'teak_veneer', 'painted': 'painted_planks_blue', 'plywood': 'plywood'}[kind]
    x, y, z = g.xyz(_turn(g, along))
    v = g.comb(z, y, x) if kind != 'planks' else g.comb(x, y, z)     # these scans have grain across, planks up
    c, r, h = g.scan(scan, color, v, vary=.45)
    f = g.fbm(10., g.comb(x, y, z * .12))
    c = g.mul(c, f[1] * .5 + .75)
    g.out(g.bsdf(c, r * (1. - .55 * polish), h + f[1] * .001, coat_weight=polish * .6, coat_roughness=.2))
    return m


@mat
def bark(color='#6f6250'):
    """Deeply furrowed tree bark, furrows along local z."""
    m, g = _new('bark')
    c, r, h = g.scan('bark_furrowed', color, vary=.5)
    f = g.fbm(2.)
    g.out(g.bsdf(g.mul(c, f[1] * .8 + .6), .95, h * 1.6 + f[0] * .03))
    return m


@mat
def palm_bark(color='#8f8271', rings=8.):
    """Ringed grey trunk of coconut, areca or palmyra along local z (rings per metre)."""
    m, g = _new('palm_bark')
    x, y, z = g.xyz(g.p())
    f = g.fbm(2.2)
    k = (z * rings + f[0] * .6).fract()
    n = g.fbm(9., g.comb(x, y, z * .3))[1]
    c = g.ramp(n * .6 + f[1] * .4, (.2, _shade(color, .45)), (.5, color), (.75, _shade(color, 1.35)))
    c = g.mix(k.step(.22, 0.) * .75, c, _shade(color, .16))
    g.out(g.bsdf(c, .92, k * .014 + n * .02))
    return m


@mat
def bamboo(color='#b3924f', age=.4):
    """Bamboo pole along local z: ringed joints, pale to grey-brown."""
    m, g = _new('bamboo')
    x, y, z = g.xyz(g.p())
    node = (((z + g.rand() * 3.) / .38).fract() - .5).abs().step(.47, .497)
    f = g.fbm(3., g.comb(x * 5., y * 5., z * .4))
    c = g.ramp(f[1] * .6 + g.fbm(1.)[0] * .4, (.25, _shade(color, .5)), (.5, color), (.75, _shade(color, 1.3)))
    c = g.mix(f[0].step(.4, .8) * age, c, '#6a5c47')
    g.out(g.bsdf(g.mix(node * .7, c, _shade(color, .28)), .45 + age * .25, node * .006 + f[1] * .0015))
    return m


@mat
def thatch(color='#8a7350', age=.5):
    """Palm-leaf or straw roof: layered strands running down the slope."""
    m, g = _new('thatch')
    p = g.p()
    x, y, z = g.xyz(p)
    nx, ny, _ = (a.abs() for a in g.xyz(g.tex('Normal')))
    along = g.mixf(g.math('GREATER_THAN', nx, ny), x, y)
    f = g.fbm(2.5)
    strandj = g.fbm(1., g.comb(along * 9., z * .3, 0.), box=False)[1] * .5
    lay = (z / .24 + (f[1] - .5) * .5 + strandj).fract()
    strand = g.fbm(1., g.comb(along * 42. + f[0] * .8, z * 2.4, 0.), box=False)[1]
    c = g.ramp(strand * .75 + f[0] * .3, (.3, _shade(color, .2)), (.52, color), (.75, _lerp(_shade(color, 1.6), '#cdb98a', .5)))
    c = g.mix(g.fbm(.8)[1].step(.35, .7) * age, c, g.mul(c, (.5, .5, .55)))
    c = g.mix(lay.step(.2, 0.) * .8, c, _shade(color, .08))
    g.out(g.bsdf(c, .95, strand * .035 + lay * .04, specular_ior_level=.2))
    return m


@mat
def bamboo_mat(color=None):
    """Woven split-bamboo wall, mat or basket side."""
    m, g = _new('bamboo_mat')
    c, r, h = g.scan('bamboo_woven', color)
    g.out(g.bsdf(c, r, h))
    return m


@mat
def terracotta(color='#a8532f', age=.5):
    """Fired clay for tiles and pots: uneven firing, black mould; every object gets its own shade."""
    m, g = _new('terracotta')
    c, r, h = g.scan('clay_plaster', color, vary=.4)
    f = g.fbm(5.)
    c = g.mul(c, g.rand() * .7 + .62)
    c = g.mix((f[1] * .5 + g.fbm(1.2)[1] * .5).step(.56 - .08 * age, .8) * age, c, '#2a211b')
    g.out(g.bsdf(c, .86, h * .3 + f[1] * .003))
    return m


@mat
def pantiles(color='#a8532f', age=.5, tile=(.2, .28)):
    """Whole roof of round clay tiles as one surface (tile = width, exposed length); put on a sloped slab whose ridge is at its local origin line."""
    m, g = _new('pantiles')
    x, y, z = g.xyz(g.tex('Object'))
    nx, ny, _ = (a.abs() for a in g.xyz(g.tex('Normal')))
    side = g.math('GREATER_THAN', nx, ny)
    f = g.fbm(6.)
    u, d = g.mixf(side, x, y) / tile[0] + (f[0] - .5) * .1, g.mixf(side, y, x).abs() / tile[1]
    fu, fv = u.fract() - .5, d.fract()
    wn = g.n('ShaderNodeTexWhiteNoise', dict(noise_dimensions='2D'), vector=g.comb(g.math('FLOOR', u), g.math('FLOOR', d), 0.))
    barrel = g.math('SQRT', (1. - fu * fu * 4.).max(0.))
    c = g.ramp(wn * .6 + f[1] * .4, (.15, _shade(color, .38)), (.55, color), (.95, _lerp(_shade(color, 1.45), '#d09468', .4)))
    c = g.mix((f[1] * .4 + g.fbm(.8)[1] * .6).step(.5, .75) * age, c, '#241d18')
    c = g.mix(barrel.step(.45, .05).max(fv.step(.93, 1.)) * .85, c, _shade(color, .07))
    g.out(g.bsdf(c, .86, barrel * .05 + (1. - fv) * .025 + wn * .012 + f[1] * .003))
    return m


@mat
def cloth(color='#a01f2c', kind='cotton', border=None, check=None, shine=.0):
    """Cloth: 'cotton', 'silk', 'brocade', 'linen', 'denim', 'jute', 'velvet', 'leather'. border colours the lowest eighth, check adds crossing stripes."""
    m, g = _new('cloth')
    scan = {'cotton': 'cotton_handloom_plain', 'silk': 'silk_satin_crepe', 'brocade': 'brocade_jacquard', 'linen': 'linen_rough',
            'denim': 'denim_twill', 'jute': 'jute_burlap', 'velvet': 'velvet_velour', 'leather': 'leather_brown'}[kind]
    c, r, h = g.scan(scan, color)
    if kind in ('cotton', 'silk'):
        c = g.mix(.5, c, color)
    f = g.fbm(3.)
    if check:
        u, v, _ = g.xyz(g.box())
        a, b = ((u / .09).fract() - .5).abs().step(.40, .43), ((v / .09).fract() - .5).abs().step(.40, .43)
        c = g.mix(a.max(b) * .8, c, check)
    if border:
        c = g.mix(g.xyz(g.tex('Generated'))[2].step(.13, .12), c, border)
    silky = kind in ('silk', 'brocade')
    g.out(g.bsdf(c, r * .6 if silky else r, h + f[0] * .012, sheen_weight=.15 if silky else .4, sheen_roughness=.4,
                 sheen_tint=_lerp(color, '#ffffff', .5), specular_ior_level=.6 if silky else .3, metallic=shine))
    return m


@mat
def skin(tone='#8a5a3c', sweat=.15):
    """Living skin with pores, blood under it and a little shine (tone '#5b3826' deep to '#c08a63' light)."""
    m, g = _new('skin')
    f = g.fbm(9.)
    c = g.ramp(f[0], (.1, _lerp(_shade(tone, .9), '#7a2a1c', .08)), (.9, _shade(tone, 1.06)))
    g.out(g.bsdf(c, f[1] * .2 + .42 - .25 * sweat, g.fbm(160.)[1] * .0006 + f[1] * .001, subsurface_weight=.22,
                 subsurface_radius=(1., .32, .16), subsurface_scale=.012, specular_ior_level=.42))
    return m


@mat
def leaf(color='#4c7a22', back=None, gloss=.42, wind=0., vary=.35, light=.4):
    """Plant leaf that glows when lit from behind; vary shifts each plant's shade, wind (metres) sways it by its mesh's 'sway' attribute."""
    m, g = _new('leaf')
    p, r = g.world(), g.rand()
    x, y, z = g.xyz(p)
    big = g.fbm(.5, p, box=False)
    a, b, c = _shade(color, 1 - .6 * vary), _rgb(color), _lerp(_shade(color, 1 + .8 * vary), back or '#b7a63a', .35 * vary + .05)
    col = g.ramp(r * .4 + big[1] * .35 + g.attr('tint') * .5, (.2, a), (.5, b), (.85, c))
    pr = g.bsdf(col, gloss, specular_ior_level=.45)
    tr = g.n('ShaderNodeBsdfTranslucent', color=g.mul(col, (1.9, 2.1, .7)))
    disp = None
    if wind:
        w, t = g.attr('sway') * wind, g.time()
        gust = g.fbm(.9, g.comb(x - t * 2.4, y, 0.), box=False)[0]
        fast = (t * 3.1 + x * .9 + y * 1.3 + r * 40.).sin()
        off = g.comb(((gust - .42) * 3. + fast * .22) * w, ((gust - .5) * 1.2 + fast * .16) * w, fast * .12 * w)
        disp = g.n('ShaderNodeVectorDisplacement', dict(space='WORLD'), vector=off, midlevel=0., scale=1.)
        m.displacement_method = 'DISPLACEMENT'
        m.max_vertex_displacement = wind * 3
    g.out(g.shmix(light, pr, tr), displacement=disp)
    return m


@mat
def rope(color='#a88a5a'):
    """Twisted coir, jute or cotton rope along local z."""
    m, g = _new('rope')
    x, y, z = g.xyz(g.tex('Object'))
    tw, f = (g.math('ARCTAN2', y, x) * 2. + z * 150.).sin(), g.fbm(60.)[1]
    c = g.ramp(tw * .25 + f * .6 + .12, (.2, _shade(color, .3)), (.55, color), (.8, _shade(color, 1.4)))
    g.out(g.bsdf(c, .95, tw * .003 + f * .002, sheen_weight=.4))
    return m


# ---------------------------------------------------------------- clear, wet, soft and glowing

@mat
def glass(color='#eef6f4', rough=0., thin=True):
    """Glass. thin=True is a cheap window pane or sheet; thin=False (SLOW) is a solid lens, bottle or block that bends the view."""
    m, g = _new('glass')
    if thin:
        fr, f = g.n('ShaderNodeFresnel', ior=1.5), g.fbm(1.5)
        gl = g.n('ShaderNodeBsdfGlossy', color='#ffffff', roughness=f[1] * .06 + rough)
        g.out(g.shmix(fr * 1.4 + .03 + f[1] * .05, g.n('ShaderNodeBsdfTransparent', color=color), gl))
    else:
        m.use_raytrace_refraction = True
        g.out(g.bsdf(color, rough + .01, transmission_weight=1., ior=1.48))
    return m


def pane(color="#1d2a30"):
    """Return opaque reflective window glass using a unitless mesh tint from 0 to 1."""
    m = bpy.data.materials.get(f"pane {color}")
    if m:
        return m
    m, g = _new(f"pane {color}")
    t = g.attr("tint")
    c = g.ramp(t, (0., "#0e1518"), (.5, color), (.93, "#33454c"), (.97, "#77756d"), (1., "#8f897d"))
    g.out(g.bsdf(c, g.mixf(t.step(.93, .97), .06, .3), specular_ior_level=.9, coat_weight=.6, coat_roughness=.03))
    return m

def _waves(g, p, ripple, flow, rain, t):
    """Water surface height in metres at world position p."""
    x, y, _ = g.xyz(p)
    sp, ang = math.hypot(*flow), math.atan2(flow[1], flow[0])
    cu, su = math.cos(ang), math.sin(ang)
    a, b = x * cu + y * su, y * cu - x * su          # along and across the flow
    st = .5 if sp > .05 else 1.

    def layer(scale, vx, vy, ch):                    # two copies sliding past each other never look like a moving picture
        one = g.fbm(scale, g.comb(a * st - t * (sp * st + vx), b - t * vy, 0.), box=False, smooth=True)[ch]
        two = g.fbm(scale * 1.13, g.comb(a * st * .92 + b * .39 - t * (sp * st - vx * .7) + 31.7, b * .92 - a * st * .39 + t * vy * 1.3, 0.), box=False, smooth=True)[ch]
        return one + two
    gust = g.fbm(.22, g.comb(x - t * .5, y * 2.2, 0.), box=False)[0].step(.3, .7)     # calm lanes and ruffled patches
    h = (layer(.8, .25, .1, 0) * .085 + layer(3.6, .16, .13, 0) * .022 + layer(13., .10, .07, 0) * .005) * (gust * .85 + .3) * ripple
    if rain:
        for sc, k, r in ((2.6, .9, .19), (4.6, 1.4, .11)):
            d, c = g.cells(g.comb(x + sc, y - sc, 0.), sc, dims='2D')
            r1, r2, _ = g.xyz(c)
            d = d / sc
            ph = (t * k + r1 * 7.).fract()
            front = (d - ph * r) / .012
            ring = g.math('EXPONENT', front * front * -1.) * (front * 2.4 + 1.57).sin() * (1. - ph) * d.step(.45 / sc, .3 / sc)
            h = h + ring * .0035 * rain * g.math('LESS_THAN', r2, .35 + .6 * min(1., rain))
    return h


@mat
def water(color='#22372f', ripple=.35, flow=(0., 0.), clear=0., rain=0., foam=0., murk='#5b5a3a', swell=0.):
    """Moving water for tanks, rivers, seas and floods: ripple = surface roughness, flow = metres a second, clear 0..1 shows the bed, rain adds rings, foam adds white water and lapping lines at a shore, swell = height of real waves (needs a dense mesh)."""
    m, g = _new('water')
    p, t = g.world(), g.time()
    dist = g.n('ShaderNodeCameraData', out='View Distance')
    c = g.mix(g.fbm(.12, p, box=False)[0].step(.3, .75) * .6, color, murk)
    r = (dist * ((.4 + ripple) / 900.)).min(.16) + .012       # far ripples blur into roughness
    nor = g.bump(_waves(g, p, ripple, flow, rain, t))
    if foam:
        x, y, _ = g.xyz(p)
        q = g.comb(x - t * flow[0], y - t * flow[1], 0.)
        w = g.fbm(1.1, g.comb(x - t * flow[0] * .8, y - t * flow[1] * .8 + t * .2, 0.), box=False)
        f = (g.fbm(1.6, g.vec('ADD', q, g.comb(w[0], w[1], 0.)), box=False)[1] * .6 + w[1] * .4).step(.72 - .3 * foam, .86 - .3 * foam)
        f = f * (g.fbm(14., q, box=False)[1] * .8 + .5).sat()
        c, r = g.mix(f, c, '#dfe6e2'), g.mixf(f, r, .6)
    shore = g.attr('shore')                                    # a mesh may carry a 'shore' attribute, 1 in the shallows; 0 anywhere else
    c = g.mix(shore * .7, c, murk)
    if foam:
        lap = (shore * 9. + t * .55 + g.fbm(.5, p, box=False)[0] * 2.5).fract().step(.72, 1.) * shore.step(.08, .5) * g.fbm(7., p, box=False)[1].step(.35, .6)
        c, r = g.mix(lap, c, '#e8efec'), g.mixf(lap, r, .7)
    sh = g.bsdf(c, r, ior=1.333, normal=nor)
    if clear:
        fr = g.n('ShaderNodeFresnel', ior=1.333, normal=nor)
        tr = g.n('ShaderNodeBsdfTransparent', color=_lerp('#ffffff', _shade(color, 3.), .5))
        sh = g.shmix((fr * 1.6 + (1. - clear)).sat(), tr, sh)
    else:                                                      # the last hand's breadth of water at a shore is see-through
        sh = g.shmix(shore.step(.97, .70), g.n('ShaderNodeBsdfTransparent', color=(1, 1, 1)), sh)
    disp = None
    if swell:
        x, y, _ = g.xyz(p)
        w = g.fbm(.42, g.comb(x * .45, y + t * 1.4, 0.), box=False, smooth=True)[0] + g.fbm(.9, g.comb(x * .6 + t * .4, y + t * 1.1, 0.), box=False, smooth=True)[0] * .4
        disp = g.n('ShaderNodeDisplacement', dict(space='WORLD'), height=(w - .7) * (1. - shore), midlevel=0., scale=swell * 2.6)
        m.displacement_method, m.max_vertex_displacement = 'DISPLACEMENT', swell * 4.
    g.out(sh, displacement=disp)
    return m


@mat
def liquid(kind='milk', color=None):
    """Milk, curd, honey, oil, ghee, tea, blood or juice (pass color for juice and dyes); honey, oil, ghee and juice let light through (SLOW)."""
    base, r, sss, tr = {'milk': ('#f4efe2', .16, .5, 0.), 'curd': ('#f6f1e4', .32, .6, 0.), 'honey': ('#c46a08', .05, .3, .75),
                        'oil': ('#c9a11d', .03, .1, .85), 'ghee': ('#eab53c', .12, .5, .35), 'tea': ('#8a4a22', .08, .4, 0.),
                        'blood': ('#5e0606', .10, .4, .1), 'juice': ('#d9551c', .07, .4, .35)}[kind]
    c = color or base
    m, g = _new('liquid')
    m.use_raytrace_refraction = tr > 0
    b = g.fbm(3., smooth=True)[0]
    g.out(g.bsdf(g.ramp(b, (.2, _shade(c, .86)), (.8, c)), r, b * .01, subsurface_weight=sss, subsurface_scale=.03,
                 subsurface_radius=(1., .75, .45), transmission_weight=tr, ior=1.45, coat_weight=.6, coat_roughness=.03))
    return m


@mat
def plastic(color='#2a62b8', rough=.35, dust=.2):
    """Moulded plastic with faint orange-peel, scuffs and dust."""
    m, g = _new('plastic')
    f = g.fbm(3.)
    d = (g.xyz(g.geo('Normal'))[2].step(.2, 1.) * .6 + .2) * f[1].step(.3, .75) * dust
    c = g.mix(d, g.ramp(f[0], (.2, _shade(color, .85)), (.8, _shade(color, 1.05))), '#9a8b78')
    g.out(g.bsdf(c, f[1] * .2 + rough - .1 + d * .4, g.fbm(30.)[0] * .0008, subsurface_weight=.05, subsurface_scale=.01))
    return m


@mat
def rubber(color='#1b1b1c', dust=.25):
    """Tyre or belt rubber, matt with brown dust in the texture."""
    m, g = _new('rubber')
    f, fine = g.fbm(4.), g.fbm(40.)[1]
    c = g.mix(f[1].step(.35, .8) * dust, g.ramp(fine, (.3, _shade(color, .7)), (.7, _shade(color, 1.8))), '#6d5a47')
    g.out(g.bsdf(c, .82, fine * .0015 + f[1] * .002, specular_ior_level=.35))
    return m


@mat
def paper(color='#e8dfc8', age=.3):
    """Paper, card or sacking with fibres and foxing."""
    m, g = _new('paper')
    f, fine = g.fbm(6.), g.fbm(80.)[1]
    c = g.mix(f[1].step(.45, .9) * age, g.ramp(fine, (.3, _shade(color, .85)), (.7, color)), '#8c6a3d')
    g.out(g.bsdf(c, .92, fine * .0004 + f[1] * .004, subsurface_weight=.08, subsurface_scale=.01))
    return m


@mat
def glow(color='#ffb45a', strength=4.):
    """Plain light-giving surface: bulb, window, screen, sign."""
    m, g = _new('glow')
    g.out(g.n('ShaderNodeEmission', color=color, strength=strength))
    return m


@mat
def xray(color='#58c8ff', edge=2.2, body=.05):
    """See-through shell with bright edges, for showing what is inside something."""
    m, g = _new('xray')
    m.surface_render_method = 'BLENDED'
    m.use_transparency_overlap = False
    f = g.n('ShaderNodeLayerWeight', out='Facing', blend=.5) ** edge
    g.out(g.shmix((f * .8 + body).sat(), g.n('ShaderNodeBsdfTransparent', color=(1, 1, 1)),
                  g.n('ShaderNodeEmission', color=color, strength=f * 2.2 + .3)))
    m['no_haze'] = True
    return m


@mat
def flow_glow(color='#ffd24a', speed=1.2, spacing=.35, strength=2.2):
    """Bright pulses travelling along local z: show current, water, air or force moving through a pipe, wire or path."""
    m, g = _new('flow_glow')
    z = g.xyz(g.tex('Object'))[2]
    k = ((z - g.time() * speed) / spacing).fract()
    pulse = k.step(0., .75) * k.step(1., .92)
    g.out(g.n('ShaderNodeEmission', color=g.mix(pulse, _shade(color, .35), _lerp(color, '#ffffff', .3)), strength=pulse * strength + .25))
    m['no_haze'] = True
    return m


def cutaway(objects, location=(0, 0, 0), normal=(0, -1, 0), cut='#c8452c'):
    """Slice objects open: all on the normal side of a plane vanishes and the cut shows in one colour. Returns the plane handle; animate its location to open the cut."""
    h = bpy.data.objects.new('cut_plane', None)
    h.location = location
    h.rotation_euler = Vector(normal).to_track_quat('Z', 'Y').to_euler()
    h.empty_display_size = .5
    bpy.context.scene.collection.objects.link(h)
    done = {}
    for o in (objects if isinstance(objects, (list, tuple)) else [objects]):
        for slot in o.material_slots:
            src = slot.material
            if src is None:
                continue
            if src.name not in done:
                m = src.copy()
                g = _G(m.node_tree)
                end = next(n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL')
                was = _S(g, end.inputs['Surface'].links[0].from_socket)
                tc = m.node_tree.nodes.new('ShaderNodeTexCoord')
                tc.object = h
                z = g.xyz(_S(g, tc.outputs['Object']))[2]
                f = g.fbm(9.)
                face = g.ramp(f[1], (.3, _shade(cut, .7)), (.7, cut))
                inside = g.bsdf(face, .8, emission_color=face, emission_strength=.6)      # light hardly gets between thin walls
                body = g.shmix(g.geo('Backfacing'), was, inside)
                g.put(end.inputs['Surface'], g.shmix(g.math('GREATER_THAN', z, 0.), body, g.n('ShaderNodeBsdfTransparent')))
                done[src.name] = m
            slot.material = done[src.name]
    return h
