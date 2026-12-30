# SPDX-License-Identifier: GPL-3.0-or-later
"""Upright cameras: a still one, eight finished moves inside one shot, and a test for the edges of the picture.

Moves run over the scene's frame range, or over frames=(first, last). For a camera that runs on over several shots use
timeline.film.camera instead. The sensor is 36 mm on the long side, so lens numbers are for the height of the picture.
"""
import math

import bpy
from mathutils import Matrix, Vector

from kit.light import _dir
from kit.mesh import _link

LENSES = {'huge': 18, 'wide': 24, 'story': 32, 'natural': 45, 'portrait': 70, 'detail': 100}


def curves_of(obj):
    """Every animation curve of an object, for changing easing after keys are set."""
    ad = obj.animation_data
    if not ad or not ad.action:
        return []
    return [c for layer in ad.action.layers for strip in layer.strips for bag in strip.channelbags for c in bag.fcurves]


def _span(frames):
    sc = bpy.context.scene
    return frames or (sc.frame_start, sc.frame_end)


def _ease(t, kind='smooth'):
    t = min(1., max(0., t))
    if kind == 'linear':
        return t
    if kind == 'out':
        return 1 - (1 - t) ** 2.4
    if kind == 'in':
        return t ** 2.2
    return t * t * t * (t * (6 * t - 15) + 10) * .75 + t * .25      # never quite stops, so cuts stay alive


def _aim(o, eye, target, roll=0.):
    e, t = Vector(eye), Vector(target)
    o.location = e
    o.rotation_mode = 'QUATERNION'
    o.rotation_quaternion = (e - t).to_track_quat('Z', 'Y') @ Matrix.Rotation(math.radians(roll), 4, 'Z').to_quaternion()


def camera(eye=(0, -8, 2), target=(0, 0, 1), lens='story', fstop=None, focus=None, roll=0., lift=.05):
    """Still camera for vertical video. lens is a name in LENSES or mm; the target sits a little above centre, clear of captions; fstop (e.g. 2.0) blurs what is off focus."""
    sc = bpy.context.scene
    c = bpy.data.cameras.new('cam')
    o = _link(bpy.data.objects.new('cam', c))
    sc.camera = o
    c.sensor_fit, c.sensor_height, c.sensor_width = 'VERTICAL', 36., 36.
    c.lens, c.shift_y = LENSES.get(lens, lens), -lift
    c.clip_start, c.clip_end = .05, 20000.
    _aim(o, eye, target, roll)
    if fstop:
        c.dof.use_dof, c.dof.aperture_fstop = True, fstop
        if hasattr(focus, 'location'):
            c.dof.focus_object = focus
        else:
            c.dof.focus_distance = max(.1, (Vector(focus if focus is not None else target) - Vector(eye)).length)
        c['focus_target'] = focus is None
    return o


def _bake(o, path, frames, ease='smooth', lens=None):
    """Key the camera on every frame from path(t) -> (eye, target)."""
    a, b = _span(frames)
    last = None
    for f in range(a, b + 1):
        t = _ease((f - a) / max(1, b - a), ease)
        e, tg = path(t)
        _aim(o, e, tg)
        if last and o.rotation_quaternion.dot(last) < 0:
            o.rotation_quaternion.negate()
        last = o.rotation_quaternion.copy()
        o.keyframe_insert('location', frame=f)
        o.keyframe_insert('rotation_quaternion', frame=f)
        if o.data.dof.use_dof and o.data.get('focus_target'):
            o.data.dof.focus_distance = max(.1, (Vector(tg) - Vector(e)).length)
            o.data.dof.keyframe_insert('focus_distance', frame=f)
        if lens:
            o.data.lens = lens[0] + (lens[1] - lens[0]) * t
            o.data.keyframe_insert('lens', frame=f)
    _aim(o, *path(0.))
    return o


def move(eye, eye2, target, target2=None, lens='story', frames=None, ease='smooth', fstop=None):
    """One clean move from eye to eye2 while the look point goes from target to target2 (push, pull, slide, rise)."""
    e, e2, t, t2 = Vector(eye), Vector(eye2), Vector(target), Vector(target2 or target)
    return _bake(camera(eye, target, lens, fstop), lambda k: (e.lerp(e2, k), t.lerp(t2, k)), frames, ease)


def keys(keys, lens='wide', fstop=None):
    """Smooth path through timed points without stops: keys = [(frame, eye, target), ...]. Two equal points in a row make it rest there; use it when the camera must be somewhere on a word."""
    F = [float(k[0]) for k in keys]
    P = [[*map(float, k[1]), *map(float, k[2])] for k in keys]
    n = len(P)

    def slope(i, c):                                                    # monotone, so it never swings past a point
        if i in (0, n - 1):
            return 0.
        a, b = (P[i][c] - P[i - 1][c]) / (F[i] - F[i - 1]), (P[i + 1][c] - P[i][c]) / (F[i + 1] - F[i])
        return 0. if a * b <= 0 else 2 * a * b / (a + b)
    M = [[slope(i, c) for c in range(6)] for i in range(n)]
    a, b = _span(None)

    def at(t):
        f = min(max(a + (b - a) * t, F[0]), F[-1])
        i = max(0, min(n - 2, sum(f >= x for x in F) - 1))
        d = F[i + 1] - F[i]
        u = (f - F[i]) / d
        v = [(2 * u ** 3 - 3 * u ** 2 + 1) * P[i][c] + (u ** 3 - 2 * u ** 2 + u) * d * M[i][c] + (3 * u ** 2 - 2 * u ** 3) * P[i + 1][c] + (u ** 3 - u ** 2) * d * M[i + 1][c] for c in range(6)]
        return Vector(v[:3]), Vector(v[3:])
    return _bake(camera(P[0][:3], P[0][3:], lens, fstop), at, None, 'linear')


def reveal(target, start=3., end=14., height=(.6, 6.), azimuth=(200, 180), lens='wide', frames=None, fstop=None):
    """Begin close and low on a detail, then pull back and rise until the whole place shows (azimuth 180 stands on the -y side)."""
    t = Vector(target)

    def path(k):
        d = _dir(azimuth[0] + (azimuth[1] - azimuth[0]) * k, 0)
        h = height[0] + (height[1] - height[0]) * k ** 1.4
        return t + d * (start * (end / start) ** k) + Vector((0, 0, h)), t + Vector((0, 0, h * .12))
    return _bake(camera(*path(0), lens, fstop), path, frames)


def orbit(target, radius=8., height=2.5, azimuth=(160, 215), lens='story', frames=None, ease='smooth', rise=0., fstop=None):
    """Swing round the subject from one side to the other, optionally rising."""
    t = Vector(target)

    def path(k):
        return t + _dir(azimuth[0] + (azimuth[1] - azimuth[0]) * k, 0) * radius + Vector((0, 0, height + rise * k)), t
    return _bake(camera(*path(0), lens, fstop), path, frames, ease)


def crane(base, target, low=.8, high=9., lens='wide', frames=None, forward=0., fstop=None):
    """Lift straight up from low to high (or down) over the scene while holding the target; forward metres push in as well."""
    b, t = Vector(base), Vector(target)
    d = Vector((t.x - b.x, t.y - b.y, 0)).normalized()

    def path(k):
        return Vector((b.x, b.y, low + (high - low) * k)) + d * forward * k, t
    return _bake(camera(*path(0), lens, fstop), path, frames)


def _spline(pts, t):
    pts = [Vector(p) for p in pts]
    if len(pts) == 1:
        return pts[0]
    x = t * (len(pts) - 1)
    i = min(int(x), len(pts) - 2)
    u = x - i
    p1, p2 = pts[i], pts[i + 1]
    p0 = pts[i - 1] if i else p1 * 2 - p2
    p3 = pts[i + 2] if i + 2 < len(pts) else p2 * 2 - p1
    return .5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3)


def fly(points, targets=None, lens='wide', frames=None, ease='smooth', ahead=.12):
    """Fly along a smooth path through the points; looks at targets if given, otherwise ahead along the path."""
    def path(k):
        e = _spline(points, k)
        if targets:
            return e, _spline(targets, k)
        if k + ahead <= 1:
            return e, _spline(points, k + ahead)
        end, back = _spline(points, 1.), _spline(points, 1. - ahead)
        return e, end + (end - back) * ((k + ahead - 1) / ahead)
    return _bake(camera(*path(0), lens), path, frames, ease)


def follow(obj, offset=(1.5, -5, 1.8), look=(0, 0, 1), lens='story', frames=None, lag=6, fstop=None):
    """Travel with a moving object, trailing its motion by a few frames so the move feels handheld-smooth."""
    sc = bpy.context.scene
    a, b = _span(frames)
    raw = []
    for f in range(a - lag * 2, b + lag * 2 + 1):
        sc.frame_set(f)
        raw.append(obj.matrix_world.translation.copy())
    sc.frame_set(a)

    def path(k):
        i = round(k * (b - a)) + lag * 2
        win = raw[max(0, i - lag * 2):i + lag + 1]
        m = sum(win, Vector()) / len(win)
        return m + Vector(offset), m + Vector(look)
    return _bake(camera(*path(0), lens, fstop), path, frames, 'linear')


def into_cut(target, far=9., near=2.2, height=1.6, azimuth=180, lens=('story', 'story'), plane=None, frames=None):
    """Push straight into a cutaway; pass the handle from cutaway() as plane to open the cut in the first half of the move."""
    t, d = Vector(target), _dir(azimuth, 0)
    ls = [LENSES.get(x, x) for x in lens]

    def path(k):
        return t + d * (far * (near / far) ** k) + Vector((0, 0, height * (1 - k * .6))), t
    o = _bake(camera(*path(0), ls[0]), path, frames, 'smooth', ls)
    if plane is not None:
        a, b = _span(frames)
        end = plane.location.copy()
        plane.location = end + plane.rotation_euler.to_matrix() @ Vector((0, 0, far * .5))
        plane.keyframe_insert('location', frame=a)
        plane.location = end
        plane.keyframe_insert('location', frame=a + (b - a) // 2)
    return o


def fit_distance(size, lens='story', fill=.8):
    """How far the camera must stand so something `size` metres wide fills that share of the vertical frame's width."""
    return size / 2 / (36 * 9 / 16 / 2 / LENSES.get(lens, lens) * fill)


def in_safe_area(obj, frame=None, side=.06, top=.12, bottom=.22):
    """True if the object's box stays clear of the edges and of the app's buttons and captions at a frame."""
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene
    if frame is not None:
        sc.frame_set(frame)
    r = sc.render
    keep = r.resolution_x, r.resolution_y
    r.resolution_x, r.resolution_y = 1080, 1920
    bpy.context.view_layer.update()
    pts = [world_to_camera_view(sc, sc.camera, obj.matrix_world @ Vector(c)) for c in obj.bound_box]
    r.resolution_x, r.resolution_y = keep
    return all(p.z > 0 and side <= p.x <= 1 - side and bottom <= p.y <= 1 - top for p in pts)
