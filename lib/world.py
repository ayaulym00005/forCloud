"""World-окружения: L-SPACE, L-OCEAN (фон), студия, чёрный, белая циклорама. Солнце."""
import math

import bpy

from lib import materials as M


def _world(name):
    sc = bpy.context.scene
    w = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    sc.world = w
    out = nt.nodes.new("ShaderNodeOutputWorld")
    out.location = (600, 0)
    return w, nt, out


def black(name="W_BLACK"):
    w, nt, out = _world(name)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0, 0, 0, 1)
    bg.inputs["Strength"].default_value = 0
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    return w


def flat(color=(0.18, 0.18, 0.18), strength=1.0, name="W_FLAT"):
    w, nt, out = _world(name)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*color, 1)
    bg.inputs["Strength"].default_value = strength
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    return w


def studio(name="W_STUDIO"):
    """Нейтральный серый градиент для turntable."""
    w, nt, out = _world(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.035, 0.037, 0.04, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.12, 0.125, 0.13, 1)
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.0
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], bg.inputs["Color"])
    nt.links.new(bg.outputs[0], out.inputs["Surface"])
    return w


def space(stars=True, density=1.0, brightness=1.0, name="W_SPACE"):
    """L-SPACE: чёрный фон, звёзды через Voronoi, ~2 % тёплых/голубых."""
    w, nt, out = _world(name)
    N, L = nt.nodes, nt.links
    bg = N.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0, 0, 0, 1)
    if not stars:
        bg.inputs["Strength"].default_value = 0
        L.new(bg.outputs[0], out.inputs["Surface"])
        return w
    tc = N.new("ShaderNodeTexCoord")
    vor = N.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 260 * density
    vor.inputs["Randomness"].default_value = 1.0
    L.new(tc.outputs["Generated"], vor.inputs["Vector"])
    # ядро звезды: узкий белый пик у distance=0
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.interpolation = "EASE"
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].position = 0.045
    ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
    L.new(vor.outputs["Distance"], ramp.inputs[0])
    # не в каждой ячейке звезда; яркость случайна
    sep = N.new("ShaderNodeSeparateColor")
    L.new(vor.outputs["Color"], sep.inputs[0])
    gate = N.new("ShaderNodeMath"); gate.operation = "GREATER_THAN"
    gate.inputs[1].default_value = 0.55
    L.new(sep.outputs[0], gate.inputs[0])
    bri = N.new("ShaderNodeMath"); bri.operation = "POWER"
    bri.inputs[1].default_value = 4.0
    L.new(sep.outputs[1], bri.inputs[0])
    m1 = N.new("ShaderNodeMath"); m1.operation = "MULTIPLY"
    L.new(gate.outputs[0], m1.inputs[0]); L.new(bri.outputs[0], m1.inputs[1])
    m2 = N.new("ShaderNodeMath"); m2.operation = "MULTIPLY"
    L.new(ramp.outputs[0], m2.inputs[0]); L.new(m1.outputs[0], m2.inputs[1])
    # оттенок: 2 % тёплых и голубых (по третьему каналу случайного цвета)
    tint = N.new("ShaderNodeValToRGB")
    tint.color_ramp.interpolation = "CONSTANT"
    els = tint.color_ramp.elements
    els[0].position = 0.0; els[0].color = (1.0, 0.78, 0.55, 1)
    els[1].position = 0.01; els[1].color = (1, 1, 1, 1)
    e3 = els.new(0.99); e3.color = (0.62, 0.78, 1.0, 1)
    L.new(sep.outputs[2], tint.inputs[0])
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    L.new(tint.outputs[0], mix.inputs[6]); L.new(m2.outputs[0], mix.inputs[7])
    L.new(mix.outputs[2], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 3.0 * brightness
    L.new(bg.outputs[0], out.inputs["Surface"])
    return w


def ocean_bg(name="W_OCEAN"):
    """L-OCEAN фон: почти чёрный глубокий сине-зелёный (объём — в builders.build_ocean)."""
    return flat(color=M.hex_lin("#0A2A3A"), strength=0.004, name=name)


def sun(name, strength=3.0, angle_deg=0.05, rot=(math.radians(60), 0, math.radians(30)),
        color=(1, 1, 1)):
    """Sun Lamp. L-SPACE: сила 3, угол 0,05°."""
    ld = bpy.data.lights.new(name, "SUN")
    ld.energy = strength
    ld.angle = math.radians(angle_deg)
    ld.color = color
    o = bpy.data.objects.new(name, ld)
    o.rotation_euler = rot
    bpy.context.scene.collection.objects.link(o)
    return o


def light(name, kind="AREA", energy=100.0, location=(0, 0, 3), target=None, color=(1, 1, 1),
          size=1.0, spot_deg=45.0, blend=0.15):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = color
    if kind == "AREA":
        ld.size = size
    elif kind == "SPOT":
        ld.spot_size = math.radians(spot_deg)
        ld.spot_blend = blend
        ld.shadow_soft_size = size
    else:
        ld.shadow_soft_size = size
    o = bpy.data.objects.new(name, ld)
    o.location = location
    bpy.context.scene.collection.objects.link(o)
    if target is not None:
        from lib.camera import look_at
        look_at(o, target)
    return o
