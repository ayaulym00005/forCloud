"""Материалы из библиотеки ассетов. Все функции get-or-create по имени."""
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent.parent


# ---------- цвет ----------
def srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_lin(h):
    """'#FF7A1A' → линейный RGB (для Base Color / Emission)."""
    h = h.lstrip("#")
    return tuple(srgb_to_lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))


def rgba(h, a=1.0):
    return (*hex_lin(h), a)


# ---------- базовое ----------
def _new(name):
    m = bpy.data.materials.get(name)
    if m:
        return m, False
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, True


def _bsdf(m):
    return m.node_tree.nodes.get("Principled BSDF")


def principled(name, color="#CCCCCC", rough=0.5, metal=0.0, emission=None, strength=0.0,
               transmission=0.0, ior=1.45, coat=0.0, sss=0.0, aniso=0.0, alpha=1.0, spec=0.5):
    m, new = _new(name)
    if not new:
        return m
    b = _bsdf(m)
    b.inputs["Base Color"].default_value = rgba(color) if isinstance(color, str) else (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Transmission Weight"].default_value = transmission
    b.inputs["IOR"].default_value = ior
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Subsurface Weight"].default_value = sss
    b.inputs["Anisotropic"].default_value = aniso
    b.inputs["Specular IOR Level"].default_value = spec
    b.inputs["Alpha"].default_value = alpha
    if emission:
        b.inputs["Emission Color"].default_value = rgba(emission)
        b.inputs["Emission Strength"].default_value = strength
    if alpha < 1 or transmission > 0:
        m.surface_render_method = "BLENDED" if alpha < 1 else "DITHERED"
    return m


def emission(name, color="#FFFFFF", strength=1.0):
    m, new = _new(name)
    if not new:
        return m
    nt = m.node_tree
    nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = rgba(color)
    em.inputs["Strength"].default_value = strength
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs[0], out.inputs["Surface"])
    return m


def attr_emission(name, attr_strength, attr_color=None, color="#FFB347", base="#111111",
                  rough=0.3, scale=1.0):
    """Эмиссия, управляемая custom property объекта (Attribute, тип Object).
    Драйверы пишут в obj[attr_strength] (и obj[attr_color]) — материал общий."""
    m, new = _new(name)
    if not new:
        return m
    nt = m.node_tree
    b = _bsdf(m)
    b.inputs["Base Color"].default_value = rgba(base)
    b.inputs["Roughness"].default_value = rough
    a = nt.nodes.new("ShaderNodeAttribute")
    a.attribute_type = "OBJECT"
    a.attribute_name = attr_strength
    mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = scale
    nt.links.new(a.outputs["Fac"], mul.inputs[0])
    nt.links.new(mul.outputs[0], b.inputs["Emission Strength"])
    if attr_color:
        c = nt.nodes.new("ShaderNodeAttribute")
        c.attribute_type = "OBJECT"
        c.attribute_name = attr_color
        nt.links.new(c.outputs["Color"], b.inputs["Emission Color"])
    else:
        b.inputs["Emission Color"].default_value = rgba(color)
    return m


def thin_glass(name, tint="#FFFFFF", gloss_rough=0.03, ior=1.45):
    """Тонкое стекло (купол): Transparent + Glossy по Френелю.
    Читается одинаково в EEVEE без raytracing и в Cycles."""
    m, new = _new(name)
    if not new:
        return m
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    tr.inputs["Color"].default_value = rgba(tint)
    gl = nt.nodes.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = gloss_rough
    fr = nt.nodes.new("ShaderNodeFresnel")
    fr.inputs["IOR"].default_value = ior
    # минимальная доля отражения, чтобы купол читался даже анфас
    mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MAXIMUM"
    mx.inputs[1].default_value = 0.06
    nt.links.new(fr.outputs[0], mx.inputs[0])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mx.outputs[0], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(gl.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    m.surface_render_method = "BLENDED"
    m.use_transparency_overlap = True
    return m


def image_mat(name, path, rough=0.4, coat=1.0, fallback="#808080"):
    m, new = _new(name)
    if not new:
        return m
    b = _bsdf(m)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.08
    p = Path(path)
    if p.exists():
        tex = m.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(p), check_existing=True)
        m.node_tree.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = rgba(fallback)
    return m


# ---------- A-FLY ----------
FLY_WHITE = "#E8E6E1"
FLY_ORANGE = "#FF7A1A"
FLY_SPOT = "#FFF1D6"


def fly_hull():
    """Белая керамика #E8E6E1, R 0.35, оранжевая полоса 6 см по бокам (маска по Object-координатам:
    корпус вытянут вдоль Y, полоса — |z| < 0.03 на боковых сторонах, от глаза до движителей)."""
    m, new = _new("MAT_FLY_HULL")
    if not new:
        return m
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = _bsdf(m)
    b.inputs["Roughness"].default_value = 0.35
    b.inputs["Coat Weight"].default_value = 0.25
    b.inputs["Coat Roughness"].default_value = 0.15
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Object"], sep.inputs[0])

    def band(inp, lo, hi, soft=0.002):
        a = N.new("ShaderNodeMapRange"); a.interpolation_type = "SMOOTHSTEP"
        a.inputs["From Min"].default_value = lo - soft
        a.inputs["From Max"].default_value = lo + soft
        L.new(inp, a.inputs["Value"])
        c = N.new("ShaderNodeMapRange"); c.interpolation_type = "SMOOTHSTEP"
        c.inputs["From Min"].default_value = hi + soft
        c.inputs["From Max"].default_value = hi - soft
        L.new(inp, c.inputs["Value"])
        mm = N.new("ShaderNodeMath"); mm.operation = "MULTIPLY"
        L.new(a.outputs[0], mm.inputs[0]); L.new(c.outputs[0], mm.inputs[1])
        return mm.outputs[0]

    absx = N.new("ShaderNodeMath"); absx.operation = "ABSOLUTE"
    L.new(sep.outputs["X"], absx.inputs[0])
    mz = band(sep.outputs["Z"], -0.03, 0.03)
    mx = band(absx.outputs[0], 0.06, 1.0)
    my = band(sep.outputs["Y"], -0.30, 0.25, 0.004)
    m1 = N.new("ShaderNodeMath"); m1.operation = "MULTIPLY"
    L.new(mz, m1.inputs[0]); L.new(mx, m1.inputs[1])
    m2 = N.new("ShaderNodeMath"); m2.operation = "MULTIPLY"
    L.new(m1.outputs[0], m2.inputs[0]); L.new(my, m2.inputs[1])
    mix = N.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[6].default_value = rgba(FLY_WHITE)
    mix.inputs[7].default_value = rgba(FLY_ORANGE)
    L.new(m2.outputs[0], mix.inputs["Factor"])
    L.new(mix.outputs[2], b.inputs["Base Color"])
    return m


def fly_set():
    """Все материалы A-FLY."""
    return dict(
        hull=fly_hull(),
        orange=principled("MAT_FLY_ORANGE", FLY_ORANGE, rough=0.4, coat=0.2),
        dark=principled("MAT_FLY_DARK", "#2A2C30", rough=0.45, metal=0.2),
        metal=principled("MAT_FLY_METAL", "#9A9DA3", rough=0.28, metal=1.0, aniso=0.5),
        glass=thin_glass("MAT_FLY_GLASS"),
        lens=principled("MAT_FLY_LENS", "#050608", rough=0.08, coat=1.0, spec=1.0),
        lens_glint=principled("MAT_FLY_LENS_GLINT", "#0A1530", rough=0.05, emission="#2F6BFF",
                              strength=0.35, coat=1.0),
        # сила «8» из документа — значение eye_power; в материале ×0.3, чтобы AgX не выжигал цвет в белый
        eye=attr_emission("MAT_FLY_EYE", "glow", "eye_col", base="#1A1410", rough=0.25, scale=0.3),
        lamp=attr_emission("MAT_FLY_LAMP", "lamp", color=FLY_SPOT, base="#D8D4CC", rough=0.1),
        draw=image_mat("MAT_FLY_DRAW", ROOT / "assets" / "textures" / "drawing.png"),
    )
