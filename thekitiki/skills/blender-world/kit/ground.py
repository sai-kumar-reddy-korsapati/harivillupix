# SPDX-License-Identifier: GPL-3.0-or-later
"""Earth cut open like a cake: layers, holes, trenches, water, damp, running water, cracks and roots.

Metres, z up. The cut face is the plane y = 0 and runs along x; stand on the -y side. Depth goes below the lowest point of the
profile. A number that may change (radius, depth, level) can be a function of FILM seconds, sampled over the shot's clock.
Broad sun from the front left (light.morning(azimuth=-126, height=38)) brings out the gravel and the lip of a hole.
"""
from bisect import bisect_right
from math import ceil, cos, dist, floor, isfinite, pi, sin
from random import Random

from kit.timeline import bake

SURFACES = {'grass': ('#466521', '#a1ae39'), 'stubble': ('#905627', '#e9b857'),
            'dry': ('#923922', '#e67c3c'), 'yard': ('#a2633a', '#e3b579')}
LAYERS = (.11, .39, .23, .27)


def _at(value, t):
    return value(t) if callable(value) else value


def _time(g, t, clock):
    from kit.nodes import _S
    node = g.t.nodes.new('ShaderNodeValue')
    bake(node.outputs[0], 'default_value', float, t, clock)
    return _S(g, node.outputs[0])


class Section:
    """What block() returns: heights and layer borders by x, and the calls that dig, wet and plant it."""
    def __init__(self, profile, depth, layers=LAYERS, seed=1, *, back=15., surface='grass',
                 clock=None, t=None, compact=False):
        self.profile = tuple((float(x), float(z)) for x, z in profile)
        self.xs = [x for x, _ in self.profile]
        if (len(self.xs) < 2 or any(a >= b for a, b in zip(self.xs, self.xs[1:]))
                or not all(isfinite(x) and isfinite(z) for x, z in self.profile)):
            raise ValueError('need finite (x,z) points with strictly increasing x')
        if not (0 < depth < float('inf') and 0 < back < float('inf')):
            raise ValueError('positive depth and back in metres')
        if surface not in SURFACES:
            raise ValueError('surface must be grass, stubble, dry or yard')
        if len(layers) != 4 or not all(isfinite(v) and v > 0 for v in layers):
            raise ValueError('four positive thickness weights, top first')
        self.left, self.right = self.xs[0], self.xs[-1]
        self.low = min(z for x, z in self.profile)
        self.high = max(z for x, z in self.profile)
        self.bottom = self.low - depth
        self.depth, self.back, self.surface = depth, back, surface
        self.layers = tuple(depth * v / sum(layers) for v in layers)
        self.seed, self.phase = seed, Random(seed).uniform(0, 2*pi)
        self.compact = compact
        self.clock = clock
        self.t = float(t if t is not None else clock.second(1) if clock else 0.)

    def height(self, x):
        i = max(1, min(len(self.xs)-1, bisect_right(self.xs, x)))
        a, b = self.profile[i-1]
        c, d = self.profile[i]
        return b + (d-b)*min(1., max(0., (x-a)/(c-a)))

    def borders(self, x):
        """The extra height of a bund is fill. Sand and bedrock stay below it."""
        a, b, c, d = self.layers
        z = self.height(x)
        def wave(i):
            p = self.phase + i * 4.2
            return (.52*sin(.85*x+p) + .26*sin(2.75*x-p)
                    + .14*sin(7.2*x+2*p) + .08*cos(19*x+p))
        return (z, z-a+.32*min(a, b)*wave(1),
                self.bottom+c+d+.33*min(b, c)*wave(2),
                self.bottom+d+.31*min(c, d)*wave(3), self.bottom)

    def hole(self, x, radius=1., depth=4., **kw):
        return hole(self, x, radius, depth, **kw)

    def trench(self, left, right, depth=1.4, reach=1., **kw):
        return trench(self, left, right, depth, reach, **kw)

    def wet(self, path, **kw):
        return wet(path, self.t, clock=self.clock, **kw)

    def flow(self, path, **kw):
        kw.setdefault('seed', self.seed)
        return flow(path, self.t, clock=self.clock, **kw)

    def water(self, body, level, **kw):
        kw.setdefault('bottom', self.bottom+.001)
        kw.setdefault('back', self.back)
        return water(body, level, t=self.t, clock=self.clock, **kw)

    def crack(self, path, **kw):
        kw.setdefault('seed', self.seed)
        return crack(self, path, **kw)

    def roots(self, x, **kw):
        kw.setdefault('seed', self.seed+round(x*100))
        return roots((x, self.height(x)), self.t, clock=self.clock, **kw)


def _earth_mat(kind, colors, wet=False, compact=False):
    from kit.nodes import _new
    mat, g = _new('cut • ' + kind)
    p = g.world()
    x, y, z = g.xyz(p)
    # Compress the bedding vertically, with iron streaks across the sand.
    stretch, size = {'humus': (1.4, 22), 'red': (2., 12), 'sand': (4.8, 38),
                     'stone': (1.8, 8)}.get(kind, (1., 18))
    # In a standalone section, avoid allocating the kit's shared noise atlas.
    # In a populated world it already exists, so texture reads are cheaper.
    def grain_at(scale, point):
        if compact:
            return ((g.noise(point, scale, 3., .62)-.5)*1.7+.5).sat()
        return g.fbm(scale, point)[1]
    if compact:
        grit = grain_at(size,p)
    else:
        _,grit,_,blotch = g.fbm(size,p)
    warp = grain_at(.84,p)
    q = g.comb(x,y,z*stretch+.35*warp)
    grain = grain_at(1.55,q)
    k = (grain*.75 + grit*.43 + warp*.34 - .26).step(.17, .84)
    col = g.mix(k, *colors)
    height = grit*.006 + grain*.017
    if kind == 'stone':
        cracks, _ = g.cells(q, 1.55, 'DISTANCE_TO_EDGE')
        cell = g.cells(q, 1.55)[1]
        inside = (cracks + grit*.032).step(.021, .078)
        col = g.mix(inside, '#312529', g.mul(col, .62+g.rgb(cell)[0]*.83))
        height = height + inside*.028
    elif kind == 'sand':
        line = ((z*65 + grain*7 + warp*12).sin() + grain).step(1., 1.58)
        col = g.mix(.42*line, col, '#ffda86')
    elif kind == 'humus':
        if compact:
            blotch = grit.step(.34,.65)
        col = g.mix(.48*blotch, col, '#321d1c')
    if wet:
        stain = (warp*.52+grain*.28+grit*.20).step(.28, .68)
        col = g.mix(stain, '#291e1f', g.mul(col, .52))
        rough = .13 + .22*stain
    else:
        rough = .88
    g.out(g.bsdf(col, rough, height, emission_color=col, emission_strength=.12))
    return mat


def _mesh(name, points, faces, materials, indices=()):
    import bpy
    me = bpy.data.meshes.new(name)
    me.from_pydata(points, [], faces)
    for mat in materials:
        me.materials.append(mat)
    if indices:
        me.polygons.foreach_set('material_index', indices)
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def _solid(land):
    """Share every edge so a moving boolean cuts both the strata and the lid."""
    cols = []
    for a, b in zip(land.xs, land.xs[1:]):
        n = ceil((b-a)*12)
        cols.extend(a+(b-a)*j/n for j in range(n))
    cols.append(land.right)
    points = [(x, y, z) for x in cols for y in (0., land.back) for z in land.borders(x)]
    faces, ids = [], []
    def add(face, mat):
        faces.append(face)
        ids.append(mat)
    for i in range(0, len(points)-10, 10):
        add((i, i+10, i+15, i+5), 4)
        add((i+4, i+9, i+19, i+14), 3)
        for j in range(4):
            k = i+j
            add((k, k+1, k+11, k+10), j)
            add((k+5, k+15, k+16, k+6), j)
    for j in range(4):
        k = len(points)-10+j
        add((j, j+5, j+6, j+1), j)
        add((k, k+1, k+6, k+5), j)
    return points, faces, ids


def _plain(name, color, rough=.75):
    from kit.nodes import _new
    mat, g = _new(name)
    g.out(g.bsdf(color, rough))
    return mat


def _detail(land):
    """Batch little chips, hanging rootlets and tufts into one mesh."""
    import numpy as np
    from kit.mesh import Soup
    rng = np.random.default_rng(land.seed)
    U = rng.uniform
    span = land.right-land.left
    mats = [_plain('gravel', c) for c in ('#704934', '#c18856', '#d6ac81', '#82432a',
                                            '#b86536', '#e5a954', '#f8ca7f', '#aa8652')]
    s = Soup()
    amounts = (21, 10, 20) if land.compact else (33, 16, 36)
    for idx, amount in enumerate(amounts):
        x = U(land.left, land.right, ceil(amount*span))
        top, base = np.array([land.borders(v)[idx:idx+2] for v in x]).T
        z = base + (top-base)*U(.1, .9, len(x))
        r = (.007+(.052, .041, .019)[idx]*rng.random(len(x))**3)
        # Faceted chips with a short lit bevel and a dark underside.
        th = np.arange(6)*pi/3
        a = th[None, :] + U(-.27, .27, (len(x), 6))
        dx = np.cos(a)*r[:, None]*U(.8, 1.55, (len(x), 6))
        dz = np.sin(a)*r[:, None]*U(.44, .93, (len(x), 6)) + dx*U(-.35,.35,(len(x),1))
        for m, take in enumerate(np.array_split(np.arange(len(x)), 3)):
            if not len(take):
                continue
            rings = []
            for radius, y in ((1., .06), (.75, -.32), (.01, -.45)):
                rings.append(np.stack([x[:, None]+radius*dx, y*r[:, None]+dx*0,
                                       z[:, None]+radius*dz], -1)[take])
            s.add(np.stack(rings, 1), idx*2+m, close=True, smooth=False)
    for _ in range(ceil(span*(4 if land.compact else 6))):
        x = U(land.left, land.right)
        z, base = land.borders(x)[:2]
        h = min(.55, (z-base)*U(.23,.86))
        off = U(-.21,.21)
        p = [(x+off*u+U(-.023,.023), -.006, z-u*h-.012) for u in np.linspace(0,1,7)]
        s.tube(p, np.linspace(.012,.001,7), 4, 7)
        a,b,c = p[3]
        s.tube([p[3], (a-off*.32, b, c-h*.16), (a-off*.48,b,c-h*.32)], [.005,.003,.0005], 4, 7)
    if land.surface in ('grass','stubble'):
        green = land.surface == 'grass'
        colors = ('#547a24','#96b92f','#c2ca53') if green else ('#a46e2b','#d69b3b','#efc566')
        for color in colors:
            n = ceil(span*(15+min(land.back, 24)*1.6))
            x = U(land.left, land.right, n)
            y = land.back*rng.random(n)**3
            z = np.array([land.height(v) for v in x])
            foot = np.repeat(np.stack([x,y,z-.009],1), 2 if land.compact else 5, axis=0)
            dirs = U(-1, 1, foot.shape)
            dirs[:, :2] *= .82 if green else .24
            dirs[:, 2] = 1.
            s.leaves(foot, dirs, U(.08,.32 if green else .18,len(foot)),
                     .032 if green else .017, rows=3, shape='blade' if green else 'strip',
                     droop=.17 if green else .03, mat=len(mats))
            mats.append(_plain('field fringe', color))
    return s.object('roots, gravel and field fringe', mats)


def block(profile, depth=6., layers=LAYERS, seed=1, *, back=15., surface='grass',
          clock=None, t=None, compact=False):
    """A cut block of land from (x, z) surface points: layers are four thickness weights (topsoil, red fill, sand, rock), back = metres into +y, surface 'grass', 'stubble', 'dry' or 'yard'. compact=True for blocks wider than about 30 m (real noise, fewer chips). Returns a Section."""
    land = Section(profile, depth, layers, seed, back=back, surface=surface,
                   clock=clock, t=t, compact=compact)
    palettes = [('humus', ('#321c19', '#895332')),
                ('red', ('#8d321e', '#e7783e')),
                ('sand', ('#c58334', '#f5c765')),
                ('stone', ('#433943', '#9d826b')),
                (land.surface, SURFACES[land.surface])]
    mats = [_earth_mat(kind, colors, compact=land.compact) for kind,colors in palettes]
    points, faces, ids = _solid(land)
    land.obj = _mesh('cut earth', points, faces, mats, ids)
    land.detail = _detail(land)
    return land


def _clear_detail(obj, tool, round_wall):
    """Cull points inside the live excavation, including chips just in front of y=0."""
    import bpy
    tree = bpy.data.node_groups.new('trim field at lip', 'GeometryNodeTree')
    for direction in ('INPUT', 'OUTPUT'):
        tree.interface.new_socket(name='Geometry', in_out=direction, socket_type='NodeSocketGeometry')
    nodes = tree.nodes
    def put(node, key, value):
        if isinstance(value, (float,int)):
            node.inputs[key].default_value = value
        else:
            tree.links.new(value, node.inputs[key])
    def op(kind, a, b):
        node = nodes.new('ShaderNodeMath')
        node.operation = kind
        put(node, 0, a)
        put(node, 1, b)
        return node.outputs[0]
    info = nodes.new('GeometryNodeObjectInfo')
    info.inputs['Object'].default_value = tool
    rel = nodes.new('ShaderNodeVectorMath')
    rel.operation = 'SUBTRACT'
    put(rel, 0, nodes.new('GeometryNodeInputPosition').outputs[0])
    put(rel, 1, info.outputs['Location'])
    def split(v):
        node = nodes.new('ShaderNodeSeparateXYZ')
        put(node, 0, v)
        return node.outputs
    x,y,z = split(rel.outputs[0])
    rx,ry,_ = split(info.outputs['Scale'])
    u = op('DIVIDE', x, rx)
    v = op('DIVIDE', y, ry)
    d = op('ADD' if round_wall else 'MAXIMUM', op('MULTIPLY',u,u), op('MULTIPLY',v,v))
    inside = op('MULTIPLY', op('LESS_THAN',d,1.), op('GREATER_THAN',z,0.))
    cut = nodes.new('GeometryNodeDeleteGeometry')
    cut.domain = 'POINT'
    put(cut, 'Geometry', nodes.new('NodeGroupInput').outputs['Geometry'])
    put(cut, 'Selection', inside)
    put(nodes.new('NodeGroupOutput'), 'Geometry', cut.outputs['Geometry'])
    obj.modifiers.new('trim excavated plants and gravel', 'NODES').node_group = tree


def _excavate(land, shape, rounded, wet):
    n = 72 if rounded else 4
    rim = ([(cos(2*pi*j/n), sin(2*pi*j/n)) for j in range(n)] if rounded
           else [(-1,-1),(1,-1),(1,1),(-1,1)])
    verts = [(x,y,z) for z in (0.,1.) for x,y in rim]
    faces = [tuple(reversed(range(n))), tuple(range(n,2*n))]
    faces.extend((j,(j+1)%n,(j+1)%n+n,j+n) for j in range(n))
    wall = _earth_mat('well wall' if rounded else 'trench wall', ('#7c3c21','#c9874b'), wet, land.compact)
    tool = _mesh('excavation boundary', verts, faces, [wall])
    tool.hide_render = True
    tool.display_type = 'WIRE'
    bake(tool, 'location', lambda t: shape(t)[0], land.t, land.clock)
    bake(tool, 'scale', lambda t: shape(t)[1], land.t, land.clock)
    mod = land.obj.modifiers.new('open section', 'BOOLEAN')
    mod.object, mod.operation = tool, 'DIFFERENCE'
    mod.solver = 'MANIFOLD'
    mod.material_mode = 'TRANSFER'
    _clear_detail(land.detail, tool, rounded)
    return tool


def _opening(land, x, rx, reach, depth):
    floor = land.height(x)-depth
    if min(rx,reach,depth) <= 0 or floor <= land.bottom:
        raise ValueError('positive opening, with floor above the base')
    return (x,0.,floor), (rx,reach,land.high-floor+1.)


def hole(land, x, radius=1., depth=4., *, wet=False):
    """Half a round well at x, open to the viewer. radius and depth (from the surface at x) may be functions of film seconds; the floor must stay above the block's base. wet=True darkens the wall. Returns the cutter."""
    def shape(t):
        r = _at(radius,t)
        return _opening(land, x, r, r, _at(depth,t))
    return _excavate(land, shape, True, wet)


def trench(land, left, right, depth=1.4, reach=1., *, wet=False):
    """Square pit from left to right, reach metres into +y. Every number may be a function of film seconds. Returns the cutter."""
    def shape(t):
        a, b = _at(left,t), _at(right,t)
        return _opening(land, (a+b)*.5, (b-a)*.5, _at(reach,t), _at(depth,t))
    return _excavate(land, shape, False, wet)


def crack(land, path, width=.16, reach=.5, water=True, seed=1, *, to=None, start=0., speed=1.5):
    """A real cleft in the rock along (x, z) points: broken edges, width in metres at its widest, reach metres into +y, filled with water a hand's breadth back. The water stands still; with to=x it runs from both sides to that x from film second start on, at speed m/s. Returns (cutter, water or None)."""
    import numpy as np
    from kit.mesh import Soup
    route, rng = Path(path), np.random.default_rng(seed)
    n = max(6, ceil(route.length/.17))
    d = np.linspace(0., route.length, n)
    d[1:-1] += rng.uniform(-.055, .055, n-2)               # broken stone: straight facets of uneven length
    c = np.array([route.at(v) for v in d])
    v = np.gradient(c, axis=0)
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    side = np.stack([-v[:, 1], v[:, 0]], 1)
    body = np.clip(np.sin(np.pi*(d/route.length*.94+.03)), 0, 1)**.35
    up, down = (width*.5*body*rng.uniform(.5, 1.15, n) for _ in range(2))
    a, b = c+side*up[:, None], c-side*down[:, None]
    ring = [np.stack([p[:, 0], np.full(n, y), p[:, 1]], 1) for p, y in ((a, -.3), (b, -.3), (b, reach), (a, reach))]
    verts = np.stack(ring, 1).reshape(-1, 3)
    faces = [(4*i+j, 4*i+(j+1) % 4, 4*i+4+(j+1) % 4, 4*i+4+j) for i in range(n-1) for j in range(4)]
    faces += [(3, 2, 1, 0), tuple(4*(n-1)+j for j in range(4))]
    wall = _earth_mat('cleft', ('#241f24', '#6b5a50'), True, land.compact)
    tool = _mesh('cleft', [tuple(p) for p in verts], faces, [wall])
    tool.hide_render, tool.display_type = True, 'WIRE'
    mod = land.obj.modifiers.new('open cleft', 'BOOLEAN')
    mod.object, mod.operation, mod.solver, mod.material_mode = tool, 'DIFFERENCE', 'MANIFOLD', 'TRANSFER'
    if not water:
        return tool, None
    s = Soup()
    smooth = np.array([.25, .5, .25])
    up, down = (np.convolve(np.pad(e, 1, 'edge'), smooth, 'valid') for e in (up, down))
    a, b = c+side*up[:, None]*.62, c-side*down[:, None]*1.1      # dark air above, water lying on the lower lip
    edge = [np.stack([p[:, 0], np.full(n, .05), p[:, 1]], 1) for p in (a, b)]
    s.add(np.stack(edge)[None], sway=np.stack([d, d])[None], tint=np.array([[0.], [1.]])*np.ones(n))
    from kit.nodes import _S, _new
    m, g = _new('water in the rock')
    goal = float(d[np.argmin(abs(c[:, 0]-to))]) if to is not None else 0.
    node = g.t.nodes.new('ShaderNodeValue')
    bake(node.outputs[0], 'default_value', lambda t: speed*max(0., t-start) if to is not None else 0., land.t, land.clock)
    gone = _S(g, node.outputs[0])
    along = (g.attr('sway')-goal).abs()+gone               # the pattern slides towards the opening on both sides of it
    f = g.fbm(2.2, g.comb(along*.45, g.attr('tint')*width*2.2, 0.), box=False)
    fine = g.fbm(7., g.comb(along*.5, g.attr('tint')*width*2.5, 1.7), box=False)[1]
    col = g.ramp(f[1]*.7+fine*.3, (.25, '#04566e'), (.55, '#0c93a0'), (.85, '#6fe6d6'))
    col = g.mix((fine*.6+f[1]*.4).step(.56, .72)*gone.step(0., .4)*.8, col, '#dcfff8')
    g.out(g.bsdf(col, .12, f[0]*.03+fine*.01, emission_color=col, emission_strength=.75))
    return tool, s.object('water in the rock', [m])


class Path:
    """Arc-length parameterization in the cut plane."""
    def __init__(self, points):
        self.points, self.lengths = [], []
        self.length = 0.
        for x,z in points:
            p = (float(x), float(z))
            if not all(map(isfinite,p)):
                raise ValueError('finite path points')
            if self.points:
                if p == self.points[-1]:
                    continue
                self.length += dist(self.points[-1],p)
            self.points.append(p)
            self.lengths.append(self.length)
        if not self.length:
            raise ValueError('path needs two distinct points')

    def at(self, d):
        d = min(self.length, max(0.,d))
        j = min(len(self.points)-1, bisect_right(self.lengths,d))
        f = (d-self.lengths[j-1])/(self.lengths[j]-self.lengths[j-1])
        return tuple(a+(b-a)*f for a,b in zip(self.points[j-1],self.points[j]))


def _stream(path, t, clock, start, speed, width, damp):
    """The tangent strip carries distance along and across, independent of camera."""
    import numpy as np
    from kit.mesh import Soup
    from kit.nodes import _new
    route = Path(path)
    if width <= 0 or speed <= 0:
        raise ValueError('positive width and speed')
    m,g = _new('capillary fringe' if damp else 'sand runnel')
    age = _time(g,t,clock)-start
    along = g.attr('sway')
    cross = g.attr('tint')
    grain = g.fbm(8., g.world())[1]
    noise = g.fbm(2., g.world())[0]
    front = age*speed-along
    if damp:
        extent = front.step(0.,width*1.3)
        # Feather the source and advancing tip in the same grain as the bank.
        cap = min(width*.54, route.length*.36)
        ends = along.min(route.length-along)
        edge = (ends/cap + noise*.36 + grain*.19 - .22).step(.16,1.)
        radius = extent*(.39+noise*.59+grain*.41)*(.42+.58*edge)
        alpha = (radius-cross.abs()).step(0.,.37)*edge*.84
        shade = g.bsdf(g.mix(grain, '#261b21', '#653524'), .38, grain*.007)
    else:
        alpha = front.step(0.,width*.75) * (1.-cross.abs()).step(0.,.13)
        alpha = alpha * along.step(0.,min(width,route.length*.12))
        streak = ((along-age*speed)*17 + grain*3 + cross*2).sin()
        light = (streak + grain - cross.abs()*.5).step(.68,1.28)
        col = g.mix(light, g.mix(cross.abs(), '#1595ab','#115667'), '#b2f7ea')
        shade = g.bsdf(col, .22, grain*.004, emission_color=col, emission_strength=.35)
    g.out(g.shmix(alpha, g.n('ShaderNodeBsdfTransparent'), shade))
    n = max(5,ceil(route.length/.05))
    ds = np.unique(np.r_[np.linspace(0.,route.length,n),route.lengths])
    centers = np.array([route.at(v) for v in ds])
    v = np.array([np.subtract(route.at(d+.04),route.at(d-.04)) for d in ds])
    v /= np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1e-8)
    w = width*.5*(1.+.1*np.sin(ds*7.)+.06*np.sin(ds*21.))
    across = np.array([1.,0.,-1.])
    dx, dz = (w[:,None]*v).T
    x = centers[:,0,None] - dz[:,None]*across
    z = centers[:,1,None] + dx[:,None]*across
    y = np.full_like(x, -.027 if damp else -.031)
    soup = Soup()
    soup.add(np.stack([x,y,z],-1), sway=ds[None,:,None], tint=across[None,None,:])
    return soup.object('spreading damp' if damp else 'running water', [m]), route


def wet(path, t=0., *, start=0., speed=1., width=.85, clock=None):
    """Damp spreading along (x, z) points from start (film s) at speed (m/s), width metres in all."""
    return _stream(path,t,clock,start,speed,width,True)[0]


def _launches(first, period, lo, hi):
    """One pass per visible grain. Never interpolate an exit back to the inlet."""
    begin = max(0, floor((lo-first)/period))
    end = floor((hi-first)/period)
    for i in range(begin, end+1):
        yield first+i*period


def flow(path, t=0., *, start=0., speed=1., width=.18, seed=1, grains=24, clock=None):
    """Water with loose grains running along (x, z) points from start (film s) at speed (m/s). Draws the way you give it; it does not solve ground water."""
    from kit.mesh import Soup
    obj, route = _stream(path,t,clock,start,speed,width,False)
    rng = Random(seed)
    sand = _plain('loose quartz', '#ffd16a')
    period = route.length/speed
    lo, hi = (clock.second(0),clock.second(clock.frames+1)) if clock else (t,t)
    for i in range(grains):
        first = start+(i+rng.random())*period/grains
        offset = width*rng.uniform(-.22,.22)
        r = min(.028,width*.12)*rng.uniform(.54,1.)
        for launch in _launches(first,period,lo,hi):
            def position(sec):
                x,z = route.at((sec-launch)*speed)
                return x,-.045,z+offset

            def scale(sec):
                d = (sec-launch)*speed
                f = max(0., min(1.,d/width,(route.length-d)/width))
                return (f,)*3

            s = Soup()
            s.ball((0.,0.,0.), r, .68, sides=6, rows=4)
            o = s.object('carried sand', [sand])
            o['loose'] = True                                  # comes and goes; scripts/joints.py leaves it out
            bake(o,'location',position,t,clock)
            bake(o,'scale',scale,t,clock)
    return obj


def water(body, level, *, t=0., bottom=-6., back=15., clock=None):
    """Standing water between body=(left, right); level (z) may be a function of film seconds and it hides below bottom (z). back = how far it reaches into +y. Lit from within and opaque: what is seen in it stands on the camera side of y = 0."""
    from kit.nodes import _new
    from kit.mesh import Soup
    left,right = body
    if right <= left or back <= .003:
        raise ValueError('water needs a positive span and reach')
    m,g = _new('transmitted daylight')
    x,_,world_z = g.xyz(g.world())
    z = world_z - g.xyz(g.n('ShaderNodeObjectInfo', out='Location'))[2]
    phase = _time(g,t,clock)
    beam = g.fbm(1.,g.comb(x*2.8-z*.94+.07*phase,z*.34),False)[0]
    dust = g.fbm(14.,g.comb(x+.03*phase,z-.05*phase),False)[1]
    col = g.ramp((z*.25+1.).sat(), (0.,'#073952'),(.54,'#087786'),(1.,'#39d4c2'))
    rays = (beam.step(.42,.84)*.54 + dust.step(.82,.91)*.58)*z.step(-3.8,0.)
    col = g.mix(rays, col,'#a3f8dc')
    g.out(g.n('ShaderNodeEmission',color=col,strength=.9))
    top,h = _new('wind on the tank')
    a,b,_ = h.xyz(h.world())
    now = _time(h,t,clock)
    chop = h.fbm(2.,h.comb(a-.22*now,b*3.),False)[1]
    rip = h.fbm(5.,h.comb(a+.09*now,b*5.),False)[1]
    tint = h.mix(chop,'#087585','#49ccb6')
    tint = h.mix(rip.step(.73,.86),tint,'#c9fff4')
    h.out(h.bsdf(tint,.19,chop*.034+rip*.011,emission_color=tint,emission_strength=.15))
    edge,k = _new('meniscus')
    k.out(k.n('ShaderNodeEmission', color='#b6fff6',strength=2.1))
    # Scale the face down from its top, keeping the bottom anchored as level changes.
    s = Soup()
    s.add([[(left,.002,-1.),(right,.002,-1.)],[(left,.002,0.),(right,.002,0.)]])
    face = s.object('water section',[m])
    s = Soup()
    s.add([[(left,.002,0.),(right,.002,0.)],[(left,back,0.),(right,back,0.)]])
    s.add([[(left,.001,-.018),(right,.001,-.018)],[(left,.001,.002),(right,.001,.002)]],1)
    s.add([[(left,.001,.002),(right,.001,.002)],[(left,.038,.002),(right,.038,.002)]],1)
    lid = s.object('waterline',[top,edge])
    for obj in (face,lid):
        bake(obj,'location',lambda sec:(0.,0.,_at(level,sec)),t,clock)
    bake(lid,'hide_render',lambda sec:_at(level,sec)<=bottom,t,clock)
    bake(face,'scale',lambda sec:(1.,1.,max(0.,_at(level,sec)-bottom)),t,clock)
    return face,lid


def _root_paths(x, z, length, seed):
    """Yield the start distance from the crown and a tapering, forked skeleton."""
    rng = Random(seed)
    def branch(origin, angle, reach, radius, start, generation):
        a,b = origin
        points = [(a,b)]
        for _ in range(9):
            angle = max(-1.42, min(1.42, angle*.95 + rng.uniform(-.29,.29)))
            a += reach/9*sin(angle)
            b -= reach/9*cos(angle)
            points.append((a,b))
        yield start, reach, radius, points
        if generation:
            for j in ((2,4,6,7) if generation==2 else (3,6)):
                side = (-1 if j in (2,6) else 1)
                yield from branch(points[j], side*rng.uniform(.68,1.37),
                                  reach*rng.uniform(.28,.53), radius*.48,
                                  start+reach*j/9, generation-1)
    for angle in (0.,-1.04,1.04):
        yield from branch((x,z),angle,length*(1. if angle==0 else .67),
                          min(.042,.021*length)*(1. if angle==0 else .64),0.,2)


def roots(at, t=0., *, length=2., start=0., duration=3., seed=1, clock=None):
    """Tap root and forked laterals growing from (x, z); length in metres, start and duration in film seconds."""
    import bpy
    if length <= 0 or duration <= 0:
        raise ValueError('positive root length and duration')
    skeleton = list(_root_paths(*at,length,seed))
    longest = max(d+size for d,size,_,_ in skeleton)
    root = _plain('fresh growth','#ffda8c')
    result = []
    for d,size,radius,points in skeleton:
        data = bpy.data.curves.new('root fibre','CURVE')
        data.dimensions = '3D'
        data.bevel_depth, data.bevel_resolution = radius, 1
        data.bevel_factor_mapping_end = 'SPLINE'
        spline = data.splines.new('POLY')
        spline.points.add(len(points)-1)
        for j,((x,z),pt) in enumerate(zip(points,spline.points)):
            pt.co, pt.radius = (x,-.036,z,1.), (1.-.98*j/(len(points)-1))**.78
        data.materials.append(root)
        obj = bpy.data.objects.new('root',data)
        bpy.context.scene.collection.objects.link(obj)
        bake(data,'bevel_factor_end',
              lambda sec:max(0.,min(1.,((sec-start)*longest/duration-d)/size)),t,clock)
        result.append(obj)
    return result
