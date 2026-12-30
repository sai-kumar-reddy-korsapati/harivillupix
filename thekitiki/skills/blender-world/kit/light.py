# SPDX-License-Identifier: GPL-3.0-or-later
"""Eight finished light set-ups (sky, sun, haze colour, exposure together) and single lamps.

Call exactly one set-up per scene; finish() reads its haze and exposure. azimuth is where the sun stands: 0 = beyond the scene
(+y), 90 = right (+x), 180 = behind a camera that looks along +y. height is in degrees, lamps are in watts.
"""
import math

import bpy
from mathutils import Vector

from kit.materials import glow, paint
from kit.mesh import _link
from kit.nodes import _G, _S, _new, _rgb, _shade

_SUN = {}   # last light set-up; finish() reads it for the haze


def _air(g, d, L):
    """Sky colour without clouds in direction d (also the haze colour, so far things melt into the sky)."""
    z = g.xyz(d)[2]
    col = g.ramp(z.max(0.) ** L.get('curve', .55), (0., L['low']), (.38, L['mid']), (1., L['high']))
    s = g.vec('DOT_PRODUCT', d, tuple(L['dir'])).max(0.)
    col = g.vec('ADD', col, g.mul(g.comb(*L['glow']), s ** 6. * (.35 * L['halo']) + s ** 48. * (.9 * L['halo'])))
    return g.mul(col, L['air']), s, z


def _sky(L):
    sc = bpy.context.scene
    w = bpy.data.worlds.new('sky_' + L['name'])
    sc.world = w
    w.node_tree.nodes.clear()
    g = _G(w.node_tree)
    d = g.vec('NORMALIZE', g.tex('Generated'))
    col, s, z = _air(g, d, L)
    x, y, _ = g.xyz(d)

    def add(c, what, k):
        return g.vec('ADD', c, g.mul(g.comb(*what), k))
    if L.get('stars'):
        dd, c = g.cells(d, 110.)
        col = add(col, (1., .95, .9), dd.step(.07, 0.) * g.xyz(c)[0].step(.55, 1.) * z.step(.05, .4) * L['stars'])
    k = g.vec('DOT_PRODUCT', d, tuple(L['dir']))
    if L.get('moon'):
        col = add(col, (1., .95, .85), k.step(.99965, .9998) * (g.fbm(26., d)[0].step(.3, .7) * .35 + .65) * L['moon'])
    if L.get('disc'):
        col = add(col, L['glow'], k.step(.99955, .99985) * L['disc'])
    cl = L.get('clouds', 0.)
    if cl > 0:
        # a flat cloud layer overhead; a second look nearer the sun shades the far side of each cloud
        t, sd, seed = g.time(), Vector(L['dir']), L.get('seed', 3.)
        inv = 1. / (z.max(0.) + .12)
        px, py = x * inv + seed * 1.7, y * inv + seed * .9

        def den(dx, dy):
            v = g.comb((px + dx) * .8 + t * .004, py + dy, 0.)
            return g.fbm(1., v, box=False)[0] * .62 + g.fbm(3.7, v, box=False)[1] * .38
        a, b = den(0., 0.), den(sd.x * .16, sd.y * .16)
        lo = .72 - .36 * cl
        cov = a.step(lo, lo + L.get('soft', .16)) * z.step(0., .12)
        lit = ((a - b) * L.get('relief', 3.) + .55 - (a - lo) * .9).sat()
        cc = add(g.mix(lit, L['cloud_dark'], L['cloud_lit']), L['glow'], s ** 5. * (.5 * L['halo']) * (1. - cov * .6))
        cc = g.mix(z.step(.30, .02) * .75, g.mul(cc, L['air']), col)
        col = g.mix(cov * L.get('cloud_alpha', .95), col, cc)
    col = g.mix(z.step(-.015, -.06), col, _shade(L['ground'], L['air']))
    # the camera sees the sky at full value; as a light source it can be weaker or stronger
    cam = g.n('ShaderNodeLightPath', out='Is Camera Ray')
    bg = g.n('ShaderNodeBackground', color=col, strength=g.mixf(cam, L.get('fill', 1.), 1.))
    o = w.node_tree.nodes.new('ShaderNodeOutputWorld')
    g.put(o.inputs['Surface'], bg)
    if hasattr(w, 'sun_threshold'):
        w.sun_threshold = 0.
    return w


def _dir(azimuth, height):
    a, e = math.radians(azimuth), math.radians(height)
    return Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))


def _rig(name, azimuth, height, sun_color, sun, size, haze, **over):
    d = _dir(azimuth, height)
    L = dict(name=name, dir=d, halo=1., air=1., haze=haze, haze_height=60., exposure=0., look='Medium High Contrast', warm=0.)
    L.update(over)
    for k in ('low', 'mid', 'high', 'glow', 'ground'):
        L[k] = _rgb(L[k])
    _SUN.clear()
    _SUN.update(L)
    _sky(L)
    lamp = bpy.data.lights.new('sun_' + name, 'SUN')
    lamp.color, lamp.energy, lamp.angle = _rgb(sun_color), sun, math.radians(size)
    lamp.shadow_maximum_resolution = .015                       # metres; finer costs seconds and does not show on a phone
    o = bpy.data.objects.new('sun_' + name, lamp)
    o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    return _link(o)


def morning(azimuth=-60, height=24, haze=.0035, clouds=.35, seed=3.):
    """Fresh early light: warm low sun, pale blue sky, thin mist. azimuth 0 = beyond the scene (+y), 90 = right (+x)."""
    return _rig('morning', azimuth, height, '#ffdcae', 4.6, .8, haze, low='#e9dcc4', mid='#a9c6dd', high='#4c84bd', glow='#ffd49a',
                ground='#6e5a45', clouds=clouds, cloud_lit='#fff6ea', cloud_dark='#93a3b5', seed=seed, haze_height=25., fill=1.1, exposure=.55)


def noon(azimuth=140, height=66, haze=.0012, clouds=.45, seed=7.):
    """Harsh tropical midday: high white sun, hard short shadows, pale hot sky."""
    return _rig('noon', azimuth, height, '#fff3e0', 5.4, .55, haze, low='#d8dcd8', mid='#8fb6d9', high='#3573b5', glow='#fff3dd', halo=.6,
                ground='#8a6f52', clouds=clouds, cloud_lit='#ffffff', cloud_dark='#a3b1c0', seed=seed, fill=.95, exposure=.35)


def golden_hour(azimuth=-28, height=9, haze=.0045, clouds=.5, seed=5.):
    """Last hour of sun: long shadows, burning edges, amber haze. Sun in front of the camera (azimuth near 0) gives glow and glitter."""
    return _rig('golden', azimuth, height, '#ffa552', 6., .7, haze, low='#f3b070', mid='#c9a596', high='#4a6d9b', glow='#ff9a45', halo=1.5,
                ground='#5a3d28', clouds=clouds, cloud_lit='#ffd2a0', cloud_dark='#7a6a80', seed=seed, disc=30., air=.95, fill=1.05,
                haze_height=45., warm=.25)


def overcast(azimuth=30, height=55, haze=.006, dark=.35, seed=11.):
    """Rain sky: heavy grey cloud, soft shadowless light, wet air. dark 0..1 brings the storm closer."""
    k = 1. - .55 * dark
    return _rig('overcast', azimuth, height, '#dfe8f0', 1.1 * k, 25., haze, low=_shade('#c3ccd0', k), mid=_shade('#9daab2', k),
                high=_shade('#76858f', k), glow='#e8eef2', halo=.25, ground='#4a463c', clouds=.95, cloud_lit=_shade('#c9d2d8', k),
                cloud_dark=_shade('#56626c', k), soft=.3, relief=2., cloud_alpha=.85, seed=seed, fill=1.25, haze_height=80., look='Base Contrast')


def night(azimuth=25, height=32, moon=1., haze=.008, clouds=.35, seed=9.):
    """Clear or cloudy night: cool moonlight and deep blue sky, made to be lit by lamps you add."""
    return _rig('night', azimuth, height, '#9fbaff', .45 * moon, 1.5, haze, low='#24344f', mid='#101d36', high='#060b1a', glow='#6f8fc8', halo=.35,
                ground='#07080c', clouds=clouds, cloud_lit='#4a5c7e', cloud_dark='#0b1120', seed=seed, stars=1.4, moon=5. * moon, air=.8,
                fill=1.6, haze_height=30., exposure=.25)


def interior(windows=((0, 3, 2.2),), size=(1.4, 1.8), toward=(0, 0, 0), sun=(-35, 38), dust=.035, room=((-5, -5, 0), (5, 5, 5))):
    """Room lit through openings: sun shafts in dusty air plus soft sky light at every window centre given (dust=0 is cheaper)."""
    o = _rig('interior', sun[0], sun[1], '#ffe0b4', 7., .5, 0., low='#cfd8dd', mid='#a8c0d4', high='#6f9ac4', glow='#fff0d8', ground='#4a3a2c',
             fill=.12, exposure=.35)
    for w in windows:
        area_lamp(w, toward, size, 60. * size[0] * size[1], '#cfe0f2')
    if dust > 0:
        air_volume(room[0], room[1], dust, '#fff2dd', forward=.55)
    return o


def underground(lamps=(), dust=.03, room=((-8, -10, -2), (8, 20, 6))):
    """Tunnel, mine or well shaft: no sky, warm work lamps at the points given, light hanging in the dust (dust=0 is cheaper)."""
    o = _rig('underground', 0, 60, '#8fa8c8', 0., 2., 0., low='#0b0c0f', mid='#0a0b0e', high='#0a0b0e', glow='#000000', ground='#0a0806', exposure=.4)
    for p in lamps:
        point_lamp(p, 220., '#ffb668', .08)
    if dust > 0:
        air_volume(room[0], room[1], dust, '#ffdcb0', forward=.3)
    return o


def studio(back='#0d1b2a', key='#fff1e0', rim='#6fb8ff', target=(0, 0, 1), size=3.):
    """Dark studio for x-ray, cutaway and single-object shots: soft key, cool rims, graded backdrop."""
    b, t, k = _rgb(back), Vector(target), size * size
    o = _rig('studio', -40, 50, key, 0., 5., 0., low=_shade(b, 2.6), mid=b, high=_shade(b, .4), glow=(0, 0, 0), ground=_shade(b, .5), curve=.8, fill=1.4)
    area_lamp(t + Vector((-1.3, -1.2, 1.5)) * size, t, (size, size), 75. * k, key)
    area_lamp(t + Vector((1.5, 1.1, .9)) * size, t, (size * .5, size * 1.5), 110. * k, rim)
    area_lamp(t + Vector((-1.4, 1.4, .3)) * size, t, (size * .3, size * 1.5), 55. * k, rim)
    return o


def _lamp(kind, location, power, color, target=None):
    l = bpy.data.lights.new(kind.lower(), kind)
    l.shadow_maximum_resolution = .012
    l.energy, l.color = power, _rgb(color)
    o = bpy.data.objects.new(kind.lower(), l)
    o.location = location
    if target is not None:
        o.rotation_euler = (Vector(location) - Vector(target)).to_track_quat('Z', 'Y').to_euler()
    return _link(o)


def point_lamp(location, power=60., color='#ffb464', radius=.05, bulb=False, reach=None, shadow=True):
    """Bare lamp in watts; bulb=True also shows a glowing bulb; reach (metres) and shadow=False save time when there are many."""
    o = _lamp('POINT', location, power, color)
    o.data.shadow_soft_size, o.data.use_shadow = radius, shadow
    if reach:
        o.data.use_custom_distance, o.data.cutoff_distance = True, reach
    if bulb:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=radius, location=location)
        paint(bpy.context.object, glow(color, 25.)).visible_shadow = False
    return o


def spot_lamp(location, target, power=400., color='#ffd9a0', angle=50., blend=.5, radius=.1):
    """Aimed lamp: street light, torch, head-lamp or stage light."""
    o = _lamp('SPOT', location, power, color, target)
    o.data.shadow_soft_size, o.data.spot_size, o.data.spot_blend = radius, math.radians(angle), blend
    return o


def area_lamp(location, target, size=(2, 2), power=200., color='#ffffff'):
    """Soft rectangular light: window, sky opening or film softbox."""
    o = _lamp('AREA', location, power, color, target)
    o.data.shape, o.data.size, o.data.size_y = 'RECTANGLE', size[0], size[1]
    return o


def air_volume(low, high, density=.02, color='#ffffff', forward=.4, uneven=.6):
    """SLOW. Box of dusty or misty air that makes light beams visible; keep it only as big as the shot needs."""
    a, b = Vector(low), Vector(high)
    bpy.ops.mesh.primitive_cube_add(size=1., location=(a + b) / 2)
    o = bpy.context.object
    o.name, o.scale = 'air', b - a
    m, g = _new('air')
    t = g.time()
    x, y, z = g.xyz(g.world())
    n = g.noise(g.comb(x - t * .15, y, z - t * .05), .5, 2, .6).step(.3, .7)
    g.out(None, g.n('ShaderNodeVolumePrincipled', color=color, density=(n * (uneven * 2.) + (1. - uneven)) * density, anisotropy=forward))
    paint(o, m)
    o.visible_shadow = False
    return o
