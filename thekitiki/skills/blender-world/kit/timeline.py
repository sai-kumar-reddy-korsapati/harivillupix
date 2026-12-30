# SPDX-License-Identifier: GPL-3.0-or-later
"""One clock for the whole film: camera way, spoken words, and motions with weight, all in FILM seconds.

Because every position is worked out from the film second, any stretch can be drawn alone and neighbouring shots agree.
"""
from bisect import bisect_right
import math
import warnings

from kit.voice import word_second


def _slope(a, b):
    # Harmonic mean of adjacent speeds, flat at a reversal or a hold.
    return 2*a*b/(a+b) if a*b > 0 else 0.


class path:
    """Camera way through keys (second, eye, target, lens mm[, hold seconds]), all in film time. Never swings past a key, stops only at a hold or a reversal. sway is a slow drift as a share of the distance; 0 for exact marks."""
    def __init__(self, keys, sway=.001):
        self.sway = sway
        self.times, self.values = [], []
        for k in keys:
            if isinstance(k, dict):
                k = (k.get("t", k.get("time")), k["eye"], k["target"], k["lens"], k.get("hold", 0))
            t, eye, target, lens, *rest = k
            hold, = rest or [0]
            v = (*eye, *target, lens)
            if (len(eye) != 3 or len(target) != 3 or not all(map(math.isfinite, (*v, t, hold)))
                    or lens <= 0 or hold < 0 or math.dist(eye, target) == 0):
                raise ValueError(f"invalid camera key at {t}")
            if self.times and t <= self.times[-1]:
                raise ValueError("camera times must increase beyond the previous hold")
            self.times.append(t)
            self.values.append(v)
            if hold:
                self.times.append(t + hold)
                self.values.append(v)
        if not self.times:
            raise ValueError("need a camera key")
        speeds = [tuple((b-a)/(u-t) for a, b in zip(p, q))
                  for t, u, p, q in zip(self.times, self.times[1:], self.values, self.values[1:])]
        zero = (0.,)*7
        self.slopes = [zero, *(tuple(map(_slope, a, b)) for a, b in zip(speeds, speeds[1:])), zero]

    def at(self, t):
        i = bisect_right(self.times, t) - 1
        if i < 0 or i == len(self.times)-1:
            v = self.values[max(i, 0)]
        else:
            h = self.times[i+1] - self.times[i]
            s = (t-self.times[i])/h
            w = s*s*(3-2*s)
            v = tuple(a+(b-a)*w + h*s*(1-s)*((1-s)*m-s*n)
                      for a, b, m, n in zip(self.values[i], self.values[i+1], self.slopes[i], self.slopes[i+1]))
        eye, target = v[:3], v[3:6]
        d = math.dist(eye, target)
        if d < 1e-8:
            raise ValueError(f"eye meets target at {t:.4f}s")
        # A shared translation keeps the horizon and aim still even during a hold.
        r = self.sway * d
        delta = (r*math.sin(1.27*t), .4*r*math.sin(.93*t), .7*r*math.sin(1.63*t))
        return (*(tuple(x+y for x, y in zip(p, delta)) for p in (eye, target)), v[6])


class film:
    """The clock of one shot inside the whole film. Build it first, before anything that moves. Frame 1 is the shot's start; samples() also covers the shutter just outside the shot."""
    def __init__(self, ctx, start=None):
        global _clock
        _clock = self
        self.fps, self.frames = ctx.fps, ctx.frames
        self.first = round((ctx.start if start is None else start) * self.fps)

    def second(self, frame):
        """Film second of a frame of this shot."""
        return (self.first + frame - 1) / self.fps

    def frame(self, second):
        """Frame of this shot (may be a fraction or lie outside it) at a film second."""
        return second * self.fps - self.first + 1

    def _driver(self):
        """Blender driver expression, for film seconds, subframes included."""
        return f"((frame-1+{self.first})/{self.fps})"

    driver = property(_driver)

    def samples(self):
        """(frame, film second) twice a frame, shutter margins included: the instants to key."""
        for i in range(2*self.frames + 3):
            yield i/2, self.second(i/2)

    def camera(self, route, watch=()):
        """Key a camera along a path, two keys a frame. Warns when it turns faster than 40 degrees/s, travels more than its own distance to the target in a second, or loses a watched object."""
        from kit.camera import camera
        from mathutils import Vector
        cam = camera(lift=0)
        cam.rotation_mode = 'QUATERNION'
        last = previous = None
        warned = set()
        for f, t in self.samples():
            eye, target, lens = route.at(t)
            aim = Vector(target)-Vector(eye)
            q = (-aim).to_track_quat('Z', 'Y')
            if previous and 0 < f <= self.frames:
                turn, travel = _rates(previous, (eye, target), self.fps*2)
                for label, value, limit in (("aim (degrees/s)", turn, 40), ("eye (target distances/s)", travel, 1)):
                    if value > limit and label not in warned:
                        warnings.warn(f"{t:.3f}s {label} {value:.2f} exceeds {limit}")
                        warned.add(label)
            previous = eye, target
            if last and last.dot(q) < 0:
                q.negate()
            last = q
            cam.location, cam.rotation_quaternion, cam.data.lens = eye, q, lens
            cam.keyframe_insert('location', frame=f)
            cam.keyframe_insert('rotation_quaternion', frame=f)
            cam.data.keyframe_insert('lens', frame=f)
        _linear(cam, cam.data)
        if watch:
            self.watch(cam, watch)
        return cam

    def watch(self, cam, names):
        """Optional per-frame check of evaluated object origins, including parents."""
        import bpy
        from bpy_extras.object_utils import world_to_camera_view
        scene = bpy.context.scene
        saved = scene.frame_current, scene.frame_subframe
        if isinstance(names, str) or hasattr(names, 'name'):
            names = [names]
        objects = {scene.objects[n] if isinstance(n, str) else n for n in names}
        try:
            for f in range(1, self.frames+1):
                if not objects:
                    break
                scene.frame_set(f)
                for o in list(objects):
                    x, y, z = world_to_camera_view(scene, cam, o.matrix_world.translation)
                    if not (0 <= x <= 1 and 0 <= y <= 1 and cam.data.clip_start <= z <= cam.data.clip_end):
                        warnings.warn(f"{self.second(f):.3f}s {o.name} outside picture")
                        objects.remove(o)
        finally:
            scene.frame_set(saved[0], subframe=saved[1])


def _linear(*objects, channels=()):
    from kit.camera import curves_of
    for obj in objects:
        for curve in curves_of(obj):
            if channels and curve.data_path not in channels:
                continue
            for k in curve.keyframe_points:
                k.interpolation = 'LINEAR'


def bake(owner, key, fn, t=0., clock=None):
    """Key any property from fn(film second) over this shot, shutter included. No keys when it never changes; without a clock only fn(t) is set."""
    if clock is None:
        setattr(owner, key, fn(t))
        return
    setattr(owner, key, fn(clock.second(1)))
    from kit.camera import curves_of
    values = [(f, fn(sec)) for f, sec in clock.samples()]
    if all(v == values[0][1] for _, v in values):
        return
    for frame, value in values:
        setattr(owner, key, value)
        owner.keyframe_insert(data_path=key, frame=frame)
    for curve in curves_of(owner.id_data):
        for point in curve.keyframe_points:
            point.interpolation = 'LINEAR'
    setattr(owner, key, fn(clock.second(1)))


def through(*points):
    """A smooth function of time through (second, value) points that never swings past one: depths, levels, turns."""
    T, V = [float(p[0]) for p in points], [float(p[1]) for p in points]
    speed = [(b-a)/(u-t) for a, b, t, u in zip(V, V[1:], T, T[1:])]
    M = [0., *map(_slope, speed, speed[1:]), 0.]

    def at(t):
        if t <= T[0] or t >= T[-1]:
            return V[0] if t <= T[0] else V[-1]
        i = bisect_right(T, t)-1
        h = T[i+1]-T[i]
        s = (t-T[i])/h
        return V[i]+(V[i+1]-V[i])*s*s*(3-2*s) + h*s*(1-s)*((1-s)*M[i]-s*M[i+1])
    return at


def spoken(ctx, line, word=None, part=0., *, occurrence=None):
    """Film second of a word or a fraction (0 to 1) of a voice line."""
    row = next((x for x in ctx.lines if x['i'] == line), None)
    if row is None:
        raise ValueError(f"no voice line {line}; there are {[x['i'] for x in ctx.lines]}")
    if word:
        second = word_second(row, word, occurrence)
        if second is None:
            if occurrence is not None:
                raise ValueError(f"line {line} has no occurrence {occurrence} of {word!r}")
            raise ValueError(f"'{word}' is not in line {line}: {row['text']}")
        return second
    return row['start'] + part * (row['end'] - row['start'])


def put(owner, name, value):
    """Write a property only when it is new. In a frame handler always do this for hide_render, camera, exposure and blur: writing the same value again makes Blender copy the whole scene."""
    if getattr(owner, name) != value:
        setattr(owner, name, value)


def _rates(prev, now, fps):
    (p, a), (q, b) = prev, now
    u = [(x-y)/math.dist(p, a) for x, y in zip(a, p)]
    v = [(x-y)/math.dist(q, b) for x, y in zip(b, q)]
    return (math.degrees(2*math.asin(min(1, math.dist(u, v)/2)))*fps,
            math.dist(p, q)*fps/math.dist(p, a))


_clock = None


def _animate(obj, begin, end, pose, *channels, events=()):
    """Bake only during motion. Outside it use the static pose for this piece."""
    if _clock is None:
        raise RuntimeError("call film(ctx, start) before animating")
    lo, hi = _clock.second(0), _clock.second(_clock.frames+1)
    if hi < begin or lo > end:
        pose(lo)
        return
    times = {t for _, t in _clock.samples() if begin <= t <= end}
    for t in sorted(times | {begin, end, *events}):
        pose(t)
        for key in channels:
            obj.keyframe_insert(key, frame=_clock.frame(t))
    _linear(obj, channels=channels)


def _cue(obj, hit, z, kind):
    """One little crown of spray or grit. Zero area at both ends."""
    if not kind:
        return
    import bpy
    verts, faces = [], []
    for i in range(14):
        a = i*2.4
        x, y, h = math.cos(a), math.sin(a), .25 + i%5*.14
        j = len(verts)
        verts.extend([(x-.07,y,h), (x+.07,y,h), (x,y+.09,h), (x*1.1,y*1.1,h+.23)])
        faces.extend([(j,j+1,j+2), (j,j+3,j+1), (j+1,j+3,j+2), (j+2,j+3,j)])
    mesh = bpy.data.meshes.new(kind)
    mesh.from_pydata(verts, [], faces)
    cue = bpy.data.objects.new(obj.name+"."+kind, mesh)
    cue["loose"] = True
    bpy.context.collection.objects.link(cue)
    m = bpy.data.materials.new(kind)
    m.diffuse_color = (.67,.89,1,1) if kind == "splash" else (.75,.45,.23,1)
    mesh.materials.append(m)
    cue.parent = obj.parent
    cue.location = (*obj.location.xy, z)
    size = min(.9, max(.24, obj.dimensions.x*.8))

    def pose(t):
        s = min(1., max(0., (t-hit)/.42))
        r = size*(.46+s)*min(1., 12*s, 8*(1-s))
        cue.scale = (r, r, .95*s*(1-s))
        cue.location.z = z-.14*size*s**6

    _animate(cue, hit, hit+.42, pose, "location", "scale")


def _fall(t, height):
    if t < 0:
        return height
    flight = math.sqrt(height/4.905)
    if t < flight:
        return height-4.905*t*t
    t -= flight
    return max(0., 4.905*t*(.19*flight-t))


def drop(obj, t, height, *, cue="dust", surface=None):
    """Let obj fall from height metres above its pose; released at t (film s), one small bounce. cue 'dust', 'splash' or None. Returns the second it hits."""
    if height <= 0:
        raise ValueError("drop height must be positive")
    hit = t + math.sqrt(height/4.905)
    z = obj.location.z
    floor = z+min(v[2]*obj.scale.z for v in obj.bound_box)
    def pose(s):
        obj.location.z = z+_fall(s-t, height)
    _cue(obj, hit, floor if surface is None else surface, cue)
    _animate(obj, t, hit+.2*(hit-t), pose, 'location', events=(hit,))
    return hit


def _stretch(obj, t0, end, edges, *events):
    x, y, scale = obj.scale
    z = obj.location.z
    bottom, top = min(v[2] for v in obj.bound_box), max(v[2] for v in obj.bound_box)
    def pose(t):
        lo, hi = edges(t)
        r = min(1., (hi-lo)*1000)
        obj.scale = (x*r, y*r, scale*(hi-lo))
        obj.location.z = z+scale*(bottom+lo*(top-bottom))-obj.scale.z*bottom
    _animate(obj, t0, end, pose, 'location', 'scale', events=events)


def grow(obj, t0, t1, *, cue="dust"):
    """Raise an upright mesh from its base between two film seconds, with a small settle. Returns t1, the first full height."""
    if t1 <= t0:
        raise ValueError("growth needs positive time")
    def edges(t):
        s = max(0., min(1., (t-t0)/(t1-t0)))
        settle = .014*math.sin(math.pi*min(1., max(0., (t-t1)/.22)))**2
        return 0, s*s*(3-2*s)-settle
    _cue(obj, t1, obj.location.z+max(v[2]*obj.scale.z for v in obj.bound_box), cue)
    _stretch(obj, t0, t1+.22, edges, t1)
    return t1


def pour(obj, t0, t1, *, cue="splash"):
    """Falling water: an upright mesh from outlet to pool, opened at t0 and closed at t1 (film s); both ends fall as water does. Returns the second it lands."""
    low, high = min(v[2] for v in obj.bound_box), max(v[2] for v in obj.bound_box)
    height = (high-low)*obj.scale.z
    if height <= 0 or t1 <= t0:
        raise ValueError("pour needs height and positive duration")
    flight = math.sqrt(height/4.905)
    def edges(t):
        return tuple(1-min(1., max(0., (t-s)/flight))**2 for s in (t0, t1))
    _cue(obj, t0+flight, obj.location.z+low*obj.scale.z, cue)
    _stretch(obj, t0, t1+flight, edges, t0+flight, t1)
    return t0+flight
