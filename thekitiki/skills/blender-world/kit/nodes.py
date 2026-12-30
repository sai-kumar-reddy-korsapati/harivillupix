# SPDX-License-Identifier: GPL-3.0-or-later
"""Shader nodes in short form: arithmetic on sockets, one shared noise picture, scanned surfaces with a fallback.

The noise picture stands in for noise nodes: one texture read instead of six octaves of maths, and noise is most of a frame's time.
Scans are optional. THEKITIKI_ASSETS names a folder with surface/<name>/albedo.jpg, height.png (or .jpg) and arm.jpg or
roughness.jpg, names as in SCANS. A missing scan becomes noise in that scan's mean colour.
"""
import os
from pathlib import Path

import bpy
import numpy as np

ASSETS = Path(os.environ['THEKITIKI_ASSETS']).expanduser() if os.environ.get('THEKITIKI_ASSETS') else None


def _rgb(c):
    """Linear rgb from '#rrggbb' or an rgb tuple."""
    if isinstance(c, str):
        c = c.lstrip('#')
        v = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v)
    return tuple(c[:3])


def _shade(c, k):
    return tuple(max(0., x * k) for x in _rgb(c))


def _lerp(a, b, t):
    a, b = _rgb(a), _rgb(b)
    return tuple(x + (y - x) * t for x, y in zip(a, b))


# name: (metres across, height range in metres, mean linear colour; the mean lets a scan be re-tinted, so change it with the scan)
SCANS = {
    'asphalt_wet': (2.5, .01, (.025, .024, .022)), 'bamboo_woven': (1.7, .008, (.315, .191, .099)),
    'bark_furrowed': (1., .03, (.124, .101, .061)), 'brick_old_red': (2., .02, (.385, .302, .204)),
    'brocade_jacquard': (.28, .0006, (.291, .004, .014)), 'carved_stone_relief': (1.8, .02, (.469, .333, .249)),
    'clay_plaster': (2., .01, (.169, .102, .045)), 'cobble_old': (2.4, .05, (.198, .184, .15)),
    'concrete_brushed': (2.5, .006, (.179, .142, .102)), 'copper_smooth': (.5, .0005, (.425, .166, .042)),
    'cotton_handloom_plain': (.3, .0006, (.059, .051, .012)), 'cracked_earth': (4., .10, (.306, .178, .08)),
    'denim_twill': (.27, .0005, (.068, .14, .241)), 'dirt_dry': (2.07, .04, (.471, .262, .128)),
    'forest_floor_mossy': (3., .05, (.285, .171, .051)), 'galvanized_corrugated': (2.7, .03, (.099, .098, .083)),
    'glazed_tiles': (1.9, .003, (.41, .319, .237)), 'gold_clean': (.5, .0005, (.994, .77, .335)),
    'granite_blocks_rough': (1.9, .04, (.171, .119, .069)), 'granite_tiles_dark': (2.3, .008, (.076, .077, .077)),
    'grass_leafy': (2., .05, (.315, .232, .103)), 'gravel_grey': (2., .05, (.41, .389, .335)),
    'hammered_metal': (.5, .001, (.56, .312, .082)), 'jute_burlap': (.27, .0012, (.272, .193, .103)),
    'laterite_block_wall': (1.5, .035, (.424, .256, .158)), 'laterite_soil': (2., .06, (.131, .049, .028)),
    'leather_brown': (.4, .0008, (.083, .027, .008)), 'lime_plaster_old': (2., .012, (.589, .443, .29)),
    'lime_plaster_white': (1., .004, (.204, .167, .098)), 'linen_rough': (.27, .0005, (.284, .408, .613)),
    'marble_floor_tiles': (1.5, .002, (.443, .337, .194)), 'moss_rock_ground': (2., .04, (.165, .108, .026)),
    'mud_wet': (1.3, .05, (.078, .061, .04)), 'painted_metal_rusty': (1., .001, (.412, .288, .135)),
    'painted_planks_blue': (1., .004, (.1, .142, .147)), 'planks_weathered': (1., .008, (.157, .135, .108)),
    'plywood': (.5, .0005, (.21, .12, .053)), 'red_sandstone_paving': (2.15, .015, (.134, .101, .072)),
    'red_sandstone_wall': (2., .03, (.27, .21, .152)), 'rocky_ground': (3., .09, (.225, .193, .164)),
    'rubble_stone_wall': (2., .08, (.248, .189, .129)), 'rusted_iron': (2.2, .004, (.128, .043, .015)),
    'sand_coastal': (3.94, .04, (.115, .09, .053)), 'sandstone_blocks_large': (3., .04, (.377, .289, .176)),
    'silk_satin_crepe': (.263, .0003, (.704, .414, .181)), 'slate_floor_slabs': (1.8, .02, (.136, .094, .065)),
    'stone_floor_tiles': (1.96, .02, (.303, .276, .234)), 'teak_veneer': (1., .001, (.433, .224, .095)),
    'terracotta_tiles': (2.08, .006, (.075, .02, .01)), 'velvet_velour': (.28, .0008, (.421, .026, .063)),
}


def _noise_picture():
    """1024 px seamless noise, 8 features across: red soft, green rough, blue veins (0 = vein), alpha blotches."""
    im = bpy.data.images.get('kit_noise')
    if im:
        return im
    n = 1024
    rs = np.random.default_rng(7)
    fx, fy = np.meshgrid(np.fft.fftfreq(n, 1 / n), np.fft.rfftfreq(n, 1 / n), indexing='ij')
    f = np.hypot(fx, fy)
    f[0, 0] = 1

    def make(power, low=7., high=512.):
        amp = np.where((f >= low * .6) & (f <= high), np.maximum(f, low) ** -power, 0)
        a = np.fft.irfft2(np.fft.rfft2(rs.standard_normal((n, n))) * amp, s=(n, n))
        return a / a.std()
    soft, rough, v = make(2.1), make(1.55), make(1.9)
    warp = np.clip(.5 + .16 * soft, 0, 1), np.clip(.5 + .16 * rough, 0, 1), np.clip(np.abs(v) * .8, 0, 1), np.clip(.5 + .5 * np.tanh(make(1.7) * 2.2), 0, 1)
    im = bpy.data.images.new('kit_noise', n, n, alpha=True, float_buffer=True)
    im.colorspace_settings.name = 'Non-Color'
    im.alpha_mode = 'CHANNEL_PACKED'
    im.pixels.foreach_set(np.stack(warp, -1).astype(np.float32).ravel())
    im.update()
    im.pack()
    return im


def _picture(path, data):
    path = str(path)
    im = next((i for i in bpy.data.images if i.filepath == path), None)
    if im is None:
        im = bpy.data.images.load(path)
        im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'
    return im


class _S:
    """A node output that can be used in arithmetic."""
    __slots__ = ('g', 's')

    def __init__(self, g, s):
        self.g, self.s = g, s

    def _m(self, op, *a):
        return self.g.math(op, self, *a)

    def __add__(self, o): return self._m('ADD', o)
    __radd__ = __add__
    def __sub__(self, o): return self._m('SUBTRACT', o)
    def __rsub__(self, o): return self.g.math('SUBTRACT', o, self)
    def __mul__(self, o): return self._m('MULTIPLY', o)
    __rmul__ = __mul__
    def __truediv__(self, o): return self._m('DIVIDE', o)
    def __rtruediv__(self, o): return self.g.math('DIVIDE', o, self)
    def __pow__(self, o): return self._m('POWER', o)
    def max(self, o): return self._m('MAXIMUM', o)
    def min(self, o): return self._m('MINIMUM', o)
    def abs(self): return self._m('ABSOLUTE')
    def sat(self): return self.max(0.).min(1.)
    def fract(self): return self._m('FRACT')
    def sin(self): return self._m('SINE')

    def step(self, lo, hi):
        """Smooth 0..1 as this goes from lo to hi (hi may be below lo)."""
        if lo > hi:
            return 1. - self.step(hi, lo)
        return self.g.n('ShaderNodeMapRange', dict(interpolation_type='SMOOTHSTEP'), value=self, from_min=lo, from_max=hi)


class _G:
    """Short hand for building a node tree."""

    def __init__(self, tree):
        self.t = tree
        self._cache = {}

    def n(self, kind, props=None, out=0, **inputs):
        nd = self.t.nodes.new(kind)
        for k, v in (props or {}).items():
            setattr(nd, k, v)
        live = {}
        for i in nd.inputs:
            if i.enabled:
                live.setdefault(i.name.lower().replace(' ', '_'), i)
        for k, v in inputs.items():
            self.put(live[k], v)
        return _S(self, nd.outputs[out])

    def put(self, sock, v):
        if isinstance(v, _S):
            self.t.links.new(v.s, sock)
        elif v is not None:
            if sock.type == 'RGBA':
                v = (v, v, v, 1.) if isinstance(v, (int, float)) else (*_rgb(v), 1.)
            elif sock.type in ('VECTOR', 'ROTATION'):
                v = (v, v, v) if isinstance(v, (int, float)) else _rgb(v)
            sock.default_value = v

    def math(self, op, a, b=None, c=None):
        nd = self.t.nodes.new('ShaderNodeMath')
        nd.operation = op
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.put(nd.inputs[i], v)
        return _S(self, nd.outputs[0])

    def vec(self, op, a, b=None, scale=None):
        nd = self.t.nodes.new('ShaderNodeVectorMath')
        nd.operation = op
        self.put(nd.inputs[0], a)
        if b is not None:
            self.put(nd.inputs[1], b)
        if scale is not None:
            self.put(nd.inputs['Scale'], scale)
        return _S(self, nd.outputs['Value' if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else 'Vector'])

    def mul(self, col, k):
        """Colour times a number or another colour."""
        return self.vec('SCALE', col, scale=k) if isinstance(k, (int, float)) or (isinstance(k, _S) and k.s.type == 'VALUE') else self.vec('MULTIPLY', col, k)

    def xyz(self, v):
        nd = self.t.nodes.new('ShaderNodeSeparateXYZ')
        self.put(nd.inputs[0], v)
        return [_S(self, o) for o in nd.outputs]

    def comb(self, x=0., y=0., z=0.):
        return self.n('ShaderNodeCombineXYZ', x=x, y=y, z=z)

    # ---- pictures
    def img(self, im, v, box=True, blend=.3, smooth=False):
        """(colour, alpha) of an image; box=True wraps it round any shape, otherwise it lies on x, y."""
        nd = self.t.nodes.new('ShaderNodeTexImage')
        nd.image = im
        if smooth:
            nd.interpolation = 'Cubic'
        if box:
            nd.projection, nd.projection_blend = 'BOX', blend
        self.put(nd.inputs[0], v)
        return _S(self, nd.outputs[0]), _S(self, nd.outputs[1])

    def fbm(self, scale, v=None, box=True, smooth=False):
        """Cheap noise, features 1/scale metres: [soft, rough, veins, blotches], each about 0.5 on average. smooth=True for bumps on shiny things."""
        v = self.p() if v is None else v
        c, a = self.img(_noise_picture(), self.vec('SCALE', v, scale=scale / 8.), box, smooth=smooth)
        return [*self.rgb(c), a]

    def rgb(self, c):
        nd = self.t.nodes.new('ShaderNodeSeparateColor')
        self.put(nd.inputs[0], c)
        return [_S(self, o) for o in nd.outputs]

    def scan(self, name, color=None, v=None, box=True, size=None, vary=.35, hide_tiles=False):
        """Scanned surface: (colour, roughness, height in metres). color re-tints it; hide_tiles blends a second turned copy."""
        across, height, mean = SCANS[name]
        across = size or across
        height *= across / SCANS[name][0]
        d = ASSETS / 'surface' / name if ASSETS else None
        hp = next(iter(sorted(d.glob('height.*'))), None) if d else None
        v = self.p() if v is None else v
        big = self.fbm(.35, v, box)
        if not (hp and (d / 'albedo.jpg').exists()):
            f = self.fbm(6., v, box)
            t = f[1] * .6 + big[0] * .4
            c = color or mean
            return self.ramp(t, (.25, _shade(c, .5)), (.5, c), (.75, _shade(c, 1.4))), self.math('ADD', .8, 0.), f[1] * height
        uv = self.vec('SCALE', v, scale=1. / across)
        arm = d / 'arm.jpg'
        rough_im = arm if arm.exists() else d / 'roughness.jpg'

        def read(at):
            c = self.img(_picture(d / 'albedo.jpg', False), at, box)[0]
            h = self.img(_picture(hp, True), at, box)[0]
            return c, self.rgb(h)[0]
        c, h = read(uv)
        if hide_tiles:
            x, y, z = self.xyz(uv)
            c2, h2 = read(self.comb(x * .57 - y * .46 + .37, x * .46 + y * .57 + .71, z * .73))
            k = (big[3] + (h2 - h) * .8).step(.35, .65)
            c, h = self.mix(k, c, c2), self.mixf(k, h, h2)
        r = self.rgb(self.img(_picture(rough_im, True), uv, box)[0])[1] if rough_im.exists() else self.math('ADD', .8, 0.)
        if color is not None:
            c = self.mul(c, tuple(a / max(b, .004) for a, b in zip(_rgb(color), mean)))
        if vary:
            c = self.mul(c, big[0] * (vary * 2.) + (1. - vary))
        return c, r, h * height

    # ---- maths nodes
    def noise(self, v, scale, detail=3., rough=.55, dist=0., w=None, color=False):
        """Real noise node: only where the shared picture cannot do (moving through time, sky)."""
        return self.n('ShaderNodeTexNoise', dict(noise_dimensions='4D' if w is not None else '3D'), out=int(color),
                      vector=v, scale=scale, detail=detail, roughness=rough, distortion=dist, **({'w': w} if w is not None else {}))

    def cells(self, v, scale, feature='F1', rand=1., dims='3D'):
        """Voronoi: (distance, random colour)."""
        nd = self.t.nodes.new('ShaderNodeTexVoronoi')
        nd.voronoi_dimensions, nd.feature = dims, feature
        self.put(nd.inputs['Vector'], v)
        nd.inputs['Scale'].default_value = scale
        nd.inputs['Randomness'].default_value = rand
        return _S(self, nd.outputs['Distance']), (_S(self, nd.outputs['Color']) if feature != 'DISTANCE_TO_EDGE' else None)

    def ramp(self, f, *stops):
        """Colour ramp from (position, colour) stops."""
        nd = self.t.nodes.new('ShaderNodeValToRGB')
        el = nd.color_ramp.elements
        while len(el) < len(stops):
            el.new(.5)
        for i, (p, c) in enumerate(stops):
            el[i].position = p
            el[i].color = (*_rgb(c), 1.)
        self.put(nd.inputs[0], f)
        return _S(self, nd.outputs[0])

    def mix(self, f, a, b, mode='MIX'):
        nd = self.t.nodes.new('ShaderNodeMix')
        nd.data_type, nd.blend_type, nd.clamp_factor = 'RGBA', mode, True
        for i, v in ((0, f), (6, a), (7, b)):
            self.put(nd.inputs[i], v)
        return _S(self, nd.outputs[2])

    def mixf(self, f, a, b):
        nd = self.t.nodes.new('ShaderNodeMix')
        for i, v in ((0, f), (2, a), (3, b)):
            self.put(nd.inputs[i], v)
        return _S(self, nd.outputs[0])

    def once(self, key, make):
        if key not in self._cache:
            self._cache[key] = make()
        return self._cache[key]

    def geo(self, name):
        nd = self.once('geo', lambda: self.t.nodes.new('ShaderNodeNewGeometry'))
        return _S(self, nd.outputs[name])

    def tex(self, name):
        nd = self.once('tex', lambda: self.t.nodes.new('ShaderNodeTexCoord'))
        return _S(self, nd.outputs[name])

    def rand(self):
        """One random number per object or instance."""
        nd = self.once('info', lambda: self.t.nodes.new('ShaderNodeObjectInfo'))
        return _S(self, nd.outputs['Random'])

    def p(self):
        """Object position in metres, shifted per object so no two match."""
        return self.once('p', lambda: self.vec('ADD', self.tex('Object'), self.comb(self.rand() * 91., self.rand() * 57., self.rand() * 23.)))

    def world(self):
        return self.geo('Position')

    def box(self):
        """Flat (u, v) in metres on whichever side of a box the pixel is: u runs along, v runs up."""
        def make():
            x, y, z = self.xyz(self.tex('Object'))
            nx, ny, nz = (a.abs() for a in self.xyz(self.tex('Normal')))
            top = self.math('GREATER_THAN', nz, .75)
            side = self.math('GREATER_THAN', nx, ny)
            return self.comb(self.mixf(top, self.mixf(side, x, y), x), self.mixf(top, z, y), 0.)
        return self.once('box', make)

    def attr(self, name, color=False):
        nd = self.t.nodes.new('ShaderNodeAttribute')
        nd.attribute_name = name
        return _S(self, nd.outputs['Color' if color else 'Factor'])

    def time(self):
        """Seconds since frame 0."""
        def make():
            nd = self.t.nodes.new('ShaderNodeValue')
            nd.outputs[0].driver_add('default_value').driver.expression = 'frame/%g' % max(1, bpy.context.scene.render.fps)
            return _S(self, nd.outputs[0])
        return self.once('time', make)

    def bump(self, height, normal=None, strength=1.):
        """Bump from a height in metres."""
        return self.n('ShaderNodeBump', strength=strength, distance=1., height=height, normal=normal)

    def ao(self, dist=.25, inside=False):
        """0 in creases, 1 in the open (costs a little)."""
        return self.n('ShaderNodeAmbientOcclusion', dict(samples=4, inside=inside), out='AO', distance=dist)

    def bsdf(self, color, rough=.6, height=None, **kw):
        if height is not None:
            kw['normal'] = self.bump(height)
        return self.n('ShaderNodeBsdfPrincipled', base_color=color, roughness=rough, **kw)

    def out(self, shader, volume=None, displacement=None):
        nd = self.t.nodes.new('ShaderNodeOutputMaterial')
        for k, v in (('Surface', shader), ('Volume', volume), ('Displacement', displacement)):
            if v is not None:
                self.put(nd.inputs[k], v)

    def shmix(self, f, a, b):
        nd = self.t.nodes.new('ShaderNodeMixShader')
        for i, v in enumerate((f, a, b)):
            self.put(nd.inputs[i], v)
        return _S(self, nd.outputs[0])


def _new(name):
    m = bpy.data.materials.new(name)
    m.node_tree.nodes.clear()
    return m, _G(m.node_tree)
