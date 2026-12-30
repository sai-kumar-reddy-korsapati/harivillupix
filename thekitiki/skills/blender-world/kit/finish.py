# SPDX-License-Identifier: GPL-3.0-or-later
"""The last call of every scene: air between things, film colour, gentle bloom and vignette."""
import bpy

from kit.light import _SUN, _air
from kit.nodes import _G, _S, _rgb


def _haze_group(L):
    t = bpy.data.node_groups.new('haze', 'ShaderNodeTree')
    t.interface.new_socket('Surface', in_out='INPUT', socket_type='NodeSocketShader')
    t.interface.new_socket('Surface', in_out='OUTPUT', socket_type='NodeSocketShader')
    g = _G(t)
    gi, go = t.nodes.new('NodeGroupInput'), t.nodes.new('NodeGroupOutput')
    dist = g.n('ShaderNodeCameraData', out='View Distance')
    x, y, z = g.xyz(g.vec('SCALE', g.geo('Incoming'), scale=-1.))
    pz = g.xyz(g.geo('Position'))[2]
    mean = (pz - z * dist * .5).max(0.)          # mean height of the sight line
    fog = 1. - g.math('EXPONENT', dist * g.math('EXPONENT', mean / -L['haze_height']) * -L['haze'])
    air, _, _ = _air(g, g.vec('NORMALIZE', g.comb(x, y, z.abs() * .5 + .015)), L)
    fog = fog * (1. - g.n('ShaderNodeLightPath', out='Is Shadow Ray'))
    g.put(go.inputs[0], g.shmix(fog.min(.97), _S(g, gi.outputs[0]), g.n('ShaderNodeEmission', color=air, strength=1.)))
    return t


def add_haze(density=None, color=None, height=None):
    """Put air between the camera and every material in the file. finish() does this; use it alone only without finish()."""
    L = dict(_SUN)
    if not L:
        return
    L['haze'] = L['haze'] if density is None else density
    L['haze_height'] = height or L['haze_height']
    if color is not None:
        L.update(low=_rgb(color), mid=_rgb(color))
    if L['haze'] <= 0:
        return
    grp = _haze_group(L)
    for m in bpy.data.materials:
        if not m.node_tree or m.get('hazed') or m.get('no_haze'):
            continue
        for end in [n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL']:
            s = end.inputs['Surface']
            if s.is_linked:
                src = s.links[0].from_socket
                nd = m.node_tree.nodes.new('ShaderNodeGroup')
                nd.node_tree = grp
                m.node_tree.links.new(src, nd.inputs[0])
                m.node_tree.links.new(nd.outputs[0], s)
        m['hazed'] = True


def _comp(bloom, vignette, warm):
    sc = bpy.context.scene
    t = bpy.data.node_groups.new('finish', 'CompositorNodeTree')
    t.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    sc.compositing_node_group = t
    sc.render.use_compositing = True
    g = _G(t)
    rl, go = t.nodes.new('CompositorNodeRLayers'), t.nodes.new('NodeGroupOutput')
    img = _S(g, rl.outputs['Image'])
    if bloom > 0:
        gl = t.nodes.new('CompositorNodeGlare')
        i = gl.inputs
        i['Type'].default_value, i['Quality'].default_value = 'Bloom', 'Medium'
        i['Threshold'].default_value, i['Smoothness'].default_value = 1.1, .5
        i['Strength'].default_value, i['Size'].default_value = bloom, .55
        i['Clamp'].default_value, i['Maximum'].default_value = True, 25.
        g.put(i['Image'], img)
        img = _S(g, gl.outputs['Image'])
    if warm:
        img = g.mix(1., img, (1 + .14 * warm, 1., 1 - .18 * warm), 'MULTIPLY')
    if vignette > 0:
        em, bl = t.nodes.new('CompositorNodeEllipseMask'), t.nodes.new('CompositorNodeBlur')
        em.inputs['Size'].default_value = (.95, .98)
        s = sc.render.resolution_y * sc.render.resolution_percentage / 100 * .16
        bl.inputs['Size'].default_value = (s, s)
        t.links.new(em.outputs[0], bl.inputs['Image'])
        img = g.mix(1., img, _S(g, bl.outputs[0]) * vignette + (1. - vignette), 'MULTIPLY')
    t.links.new(img.s, go.inputs[0])


def finish(exposure=0., bloom=.3, vignette=.28, haze=None, contrast=None, warm=None):
    """Call last in every shot: air between things, film colour, gentle bloom and vignette. exposure is in stops on top of the light set-up. Size and samples are set in scripts/run_scene.py."""
    sc = bpy.context.scene
    L = dict(_SUN) or dict(haze=0., exposure=0., look='Medium High Contrast', warm=0.)
    add_haze(haze)
    v = sc.view_settings
    sc.display_settings.display_device = 'sRGB'
    v.view_transform = 'AgX'
    v.look = 'AgX - ' + (contrast or L['look'])
    v.exposure, v.gamma = L['exposure'] + exposure, 1.
    _comp(bloom, vignette, L['warm'] if warm is None else warm)
    return sc
