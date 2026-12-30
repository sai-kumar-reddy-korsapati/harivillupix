# SPDX-License-Identifier: GPL-3.0-or-later
"""A fingerprint of every shot's finished scene, so that film.py draws a shot again only when its pictures would change.

Runs inside Blender; film.py starts it:  scene_print.py BLENDER-WORLD-SCRIPTS shots.json preview|full s01 s02 ...
It builds each shot as run_scene does and hashes everything Blender knows about it: meshes, surfaces, lights, camera, settings and
all keyframes. A new wording in a comment changes nothing; a word of the voice that moved changes only the shots that hang on it.
Not seen: movement made by Python handlers while drawing.
"""
import hashlib
import re
import sys
from pathlib import Path

import bpy
import numpy as np

SKIP = {"rna_type", "session_uid", "users", "tag", "is_evaluated", "original", "preview", "library", "library_weak_reference", "asset_data", "override_library",
        "is_library_indirect", "is_missing", "is_runtime_data", "name_full", "id_data", "select", "select_control_point", "select_left_handle", "select_right_handle",
        "show_expanded", "cursor", "bindcode", "is_dirty", "depsgraph", "execution_time", "persistent_uid"}
HEAVY = {"vertices", "edges", "loops", "polygons", "loop_triangles", "loop_triangle_polygons", "corner_normals", "vertex_normals", "polygon_normals", "uv_layers", "vertex_colors",
         "color_attributes", "attributes", "pixels"}
KINDS = {"FLOAT": ("value", 1, np.float32), "INT": ("value", 1, np.int32), "BOOLEAN": ("value", 1, bool), "INT8": ("value", 1, np.int32), "FLOAT_VECTOR": ("vector", 3, np.float32),
         "FLOAT2": ("vector", 2, np.float32), "FLOAT_COLOR": ("color", 4, np.float32), "BYTE_COLOR": ("color", 4, np.float32), "INT32_2D": ("value", 2, np.int32),
         "INT16_2D": ("value", 2, np.int32), "QUATERNION": ("value", 4, np.float32)}


def numbers(h, items, name, wide, kind):
    a = np.empty(len(items) * wide, kind)
    items.foreach_get(name, a)
    h.update(np.round(a, 5).tobytes() if kind is np.float32 else a.tobytes())


def stir(u):
    u = (u ^ (u >> np.uint64(33))) * np.uint64(0xff51afd7ed558ccd)
    return (u ^ (u >> np.uint64(29))) * np.uint64(0xc4ceb9fe1a85ec53)


def rows(mesh, domain, many):
    """One number per vertex, edge, corner or face, out of everything stored on it."""
    out = np.zeros(many, np.uint64)
    for a in sorted(mesh.attributes, key=lambda a: a.name):
        if a.domain != domain or a.data_type not in KINDS or a.name in (".corner_vert", ".corner_edge", ".edge_verts") or "select" in a.name or len(a.data) != many:
            continue
        name, wide, kind = KINDS[a.data_type]
        v = np.empty(many * wide, kind)
        a.data.foreach_get(name, v)
        v = np.round(v.astype(np.float64) * (1e5 if kind is np.float32 else 1)).astype(np.int64).astype(np.uint64).reshape(many, wide)
        out = stir(out + np.uint64(int(hashlib.sha256(a.name.encode()).hexdigest()[:15], 16)))
        for k in range(wide):
            out = stir(out + v[:, k])
    return out


def mesh_hash(h, m):
    """A mesh without the order of its parts: Blender's own sphere numbers its vertices differently on every start."""
    def get(items, name, wide=1):
        a = np.empty(len(items) * wide, np.int32)
        items.foreach_get(name, a)
        return a
    three, five = np.uint64(3), np.uint64(5)
    vert = rows(m, "POINT", len(m.vertices))
    total = [stir(vert).sum()]
    if len(m.edges):
        a, b = get(m.edges, "vertices", 2).reshape(-1, 2).T
        total.append(stir(vert[a] + vert[b] + three * rows(m, "EDGE", len(m.edges))).sum())
    if len(m.polygons):
        first, many = get(m.polygons, "loop_start"), len(m.loops)
        corner = stir(vert[get(m.loops, "vertex_index")] + five * rows(m, "CORNER", many))
        following = np.arange(1, many + 1)
        order = np.sort(first)
        following[np.append(order[1:], many) - 1] = order                           # the last corner of a face is followed by its first
        face = np.add.reduceat(stir(three * corner + five * corner[following]), order)
        total.append(stir(face + rows(m, "FACE", len(first))[np.argsort(first)]).sum())
    h.update(repr([int(t) for t in total] + [len(m.vertices), len(m.edges), len(m.polygons)]).encode())


def struct(h, x, seen, depth=0):
    """Every value of a piece of Blender data; other data-blocks only by name, pieces met before only by their number."""
    key = x.as_pointer(), x.bl_rna.identifier
    if key in seen or depth > 9:
        h.update(b"@%d" % seen.get(key, -1))
        return
    seen[key] = len(seen)
    h.update(x.bl_rna.identifier.encode())
    for p in x.bl_rna.properties:
        n = p.identifier
        if n in SKIP or n in HEAVY and isinstance(x, (bpy.types.Mesh, bpy.types.Image, bpy.types.PointCloud, bpy.types.Curves)):
            continue
        try:
            v = getattr(x, n)
        except (AttributeError, RuntimeError, ValueError, UnicodeDecodeError):
            continue
        if p.type == "COLLECTION":
            if n == "keyframe_points" and len(v):
                for part in ("co", "handle_left", "handle_right"):
                    numbers(h, v, part, 2, np.float32)
                h.update("".join(k.interpolation[0] for k in v).encode())
                continue
            h.update(n.encode())
            for y in v:
                if isinstance(y, bpy.types.ID):
                    h.update(y.name.encode())
                elif y is not None:
                    struct(h, y, seen, depth + 1)
        elif p.type == "POINTER":
            if isinstance(v, bpy.types.ID) and not (isinstance(v, bpy.types.NodeTree) and v.is_embedded_data):
                h.update((n + v.name).encode())
            elif v is not None:
                struct(h, v, seen, depth + 1)
        else:
            if getattr(p, "is_array", False):
                v = np.ravel(np.array(v)).tolist()
            if isinstance(v, (set, frozenset)):
                v = sorted(v)
            if p.type == "FLOAT":
                v = [round(k, 5) for k in v] if isinstance(v, list) else round(v, 5)
            h.update(f"{n}={v}".encode("utf-8", "replace"))
    try:
        own = sorted((k, v.name if isinstance(v, bpy.types.ID) else repr(v.to_list() if hasattr(v, "to_list") else v)) for k, v in x.items())
        h.update(re.sub(r"address=0x\w+| at 0x\w+", "", repr(own)).encode())            # an address in memory is another one every time
    except (TypeError, AttributeError, RuntimeError):
        pass


def scene_hash(scene):
    h = hashlib.sha256()
    for group in ("scenes", "worlds", "objects", "collections", "meshes", "curves", "hair_curves", "pointclouds", "volumes", "metaballs", "materials", "node_groups",
                  "textures", "lights", "cameras", "shape_keys", "actions", "particles", "armatures", "lattices", "images", "fonts"):
        for x in sorted(getattr(bpy.data, group, ()), key=lambda y: y.name):
            h.update((group + x.name).encode())
            struct(h, x, {})
            if isinstance(x, bpy.types.Mesh):
                mesh_hash(h, x)
            elif isinstance(x, (bpy.types.PointCloud, bpy.types.Curves)):
                for a in x.attributes:
                    if a.data_type in KINDS and not a.name.startswith(".select"):
                        h.update(a.name.encode())
                        numbers(h, a.data, *KINDS[a.data_type])
            elif isinstance(x, bpy.types.Image):
                file = Path(bpy.path.abspath(x.filepath)) if x.filepath else None
                if file and file.is_file():
                    h.update(file.read_bytes())
                elif x.source == "GENERATED" and x.has_data and x.size[0]:
                    numbers_ = np.empty(len(x.pixels), np.float32)
                    x.pixels.foreach_get(numbers_)
                    h.update(numbers_.tobytes())
    return h.hexdigest()[:24]


def main():
    np.seterr(over="ignore")
    world, file, size_name, *wanted = sys.argv[sys.argv.index("--") + 1:]
    sys.path.insert(0, world)
    sys.dont_write_bytecode = True
    import plan as shotlist
    from run_scene import build
    file = Path(file)
    plan, lines = shotlist.read(file)
    size = plan.get("size", (1080, 1920))
    if size_name == "preview":
        size = size[0] // 2, size[1] // 2
    for shot in plan["shots"]:
        if shot["id"] in wanted:
            scene, _ = build(file.parent / shot.get("scene", plan.get("scene", "world.py")), shot, plan.get("fps", 24), size, lines, size_name)
            print("PRINT", shot["id"], scene_hash(scene), flush=True)


main()
