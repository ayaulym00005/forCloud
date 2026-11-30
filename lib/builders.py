"""Ассеты: build_firefly(), ... Каждый builder возвращает корневой Empty ассета.

Соглашение по осям для аппаратов: «вперёд» = −Y, «вверх» = +Z.
"""
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

from lib import materials as M

ROOT = Path(__file__).resolve().parent.parent


# =====================================================================
# Общие помощники геометрии
# =====================================================================
def collection(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def _obj(name, mesh, coll, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), mat=None):
    o = bpy.data.objects.new(name, mesh)
    coll.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    if parent is not None:
        o.parent = parent
    if mat is not None:
        if isinstance(mat, (list, tuple)):
            for m in mat:
                o.data.materials.append(m)
        else:
            o.data.materials.append(mat)
    return o


def empty(name, coll, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), size=0.1, kind="PLAIN_AXES"):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = size
    e.empty_display_type = kind
    coll.objects.link(e)
    e.location = loc
    e.rotation_euler = rot
    if parent is not None:
        e.parent = parent
    return e


def _finish(bm, name, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    return me


def lathe(name, profile, segs=48, cap_ends=False, smooth=True):
    """Тело вращения вокруг оси Y. profile — [(y, r), ...] по порядку."""
    bm = bmesh.new()
    rings = []
    for y, r in profile:
        ring = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            ring.append(bm.verts.new((r * math.cos(a), y, r * math.sin(a))))
        rings.append(ring)
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(segs):
            k2 = (k + 1) % segs
            bm.faces.new((a[k], a[k2], b[k2], b[k]))
    if cap_ends:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _finish(bm, name, smooth)


def tube_y(name, r, length, segs=32, y0=0.0):
    """Цилиндр вдоль Y (с торцами)."""
    return lathe(name, [(y0, 0.0), (y0, r), (y0 + length, r), (y0 + length, 0.0)], segs)


def ring_arc(name, r_in, r_out, a0, a1, thick, segs=12):
    """Сегмент кольца в плоскости XZ (нормаль −Y), углы в радианах от +Z по часовой (вид спереди)."""
    bm = bmesh.new()
    def pt(r, a, y):
        # вид спереди (камера смотрит вдоль +Y): +X справа → «по часовой» = от +Z к −X?..
        # для камеры, смотрящей на робота спереди, правая сторона кадра = −X робота
        return (-r * math.sin(a), y, r * math.cos(a))
    front, back = [], []
    for k in range(segs + 1):
        a = a0 + (a1 - a0) * k / segs
        front.append((bm.verts.new(pt(r_in, a, 0)), bm.verts.new(pt(r_out, a, 0))))
        back.append((bm.verts.new(pt(r_in, a, thick)), bm.verts.new(pt(r_out, a, thick))))
    for k in range(segs):
        fi, fo = front[k]; fi2, fo2 = front[k + 1]
        bi, bo = back[k]; bi2, bo2 = back[k + 1]
        bm.faces.new((fi, fi2, fo2, fo))
        bm.faces.new((bo, bo2, bi2, bi))
        bm.faces.new((fo, fo2, bo2, bo))
        bm.faces.new((bi, bi2, fi2, fi))
    for (i, o), (bi, bo) in ((front[0], back[0]), (front[-1], back[-1])):
        bm.faces.new((i, o, bo, bi))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _finish(bm, name, smooth=False)


def rbox(name, size, coll, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), mat=None, bevel=0.005):
    """Скруглённый бокс; origin в центре."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    me = _finish(bm, name, smooth=False)
    o = _obj(name, me, coll, parent, loc, rot, mat)
    if bevel:
        b = o.modifiers.new("Bevel", "BEVEL")
        b.width = bevel
        b.segments = 3
        b.limit_method = "NONE"
        me.shade_smooth_by_angle(angle=math.radians(40)) if hasattr(me, "shade_smooth_by_angle") else None
    return o


def uv_sphere(name, r, coll, parent=None, loc=(0, 0, 0), mat=None, segs=32, rings=16, half=None):
    """half='-Y' — оставить только полусферу в сторону −Y."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    if half == "-Y":
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, "X"))
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, 0), plane_no=(0, 1, 0), clear_outer=True)
    return _obj(name, _finish(bm, name), coll, parent, loc, mat=mat)


def subsurf(o, levels=2, render=None):
    m = o.modifiers.new("Subsurf", "SUBSURF")
    m.levels = levels
    m.render_levels = render if render is not None else levels
    return m


def prop_ui(obj, key, value, mn=None, mx=None, desc=""):
    obj[key] = value
    kw = {"description": desc}
    if mn is not None:
        kw["min"] = mn
    if mx is not None:
        kw["max"] = mx
    obj.id_properties_ui(key).update(**kw)


def drive(target, path, expr, vars, index=-1):
    """vars: {'имя': (объект, 'data_path')}"""
    fc = target.driver_add(path, index) if index >= 0 else target.driver_add(path)
    d = fc.driver
    d.type = "SCRIPTED"
    for n, (ob, dp) in vars.items():
        v = d.variables.new()
        v.name = n
        v.type = "SINGLE_PROP"
        v.targets[0].id = ob
        v.targets[0].data_path = dp
    d.expression = expr
    return fc


# =====================================================================
# A-FLY «Светлячок»
# =====================================================================
MOOD = {"calm": 0, "curious": 1, "alarm": 2, "dying": 3}
FLY_AMBER = "#FFB347"
FLY_RED = "#FF3B30"
_MOOD_COL = {0: M.hex_lin(FLY_AMBER), 1: M.hex_lin(FLY_AMBER),
             2: M.hex_lin(FLY_RED), 3: M.hex_lin(FLY_AMBER)}


def fly_glow(mood, i, frame, power, lit):
    """Сила эмиссии сегмента i (0..5, по часовой с 12 часов) для настроения mood.
    lit — сколько сегментов горит (6.0 = все; дробная часть — последний мерцает)."""
    t = frame / 24.0
    on = min(1.0, max(0.0, lit - i))
    if 0.0 < on < 1.0:  # гаснущий/загорающийся сегмент мерцает
        on *= 0.55 + 0.45 * abs(math.sin(frame * 1.9) * math.sin(frame * 0.67 + i))
    mood = int(round(mood))
    if mood == 0:      # спокойствие: мягкая пульсация 0,5 Гц
        k = 0.75 + 0.25 * math.sin(2 * math.pi * 0.5 * t)
    elif mood == 1:    # любопытство: бегущий огонь, 1 оборот/с
        head = (t * 1.0 % 1.0) * 6.0
        d = (head - i) % 6.0
        k = 0.15 + 0.85 * max(0.0, 1.0 - d / 2.5)
    elif mood == 2:    # тревога: мигание 2 Гц
        k = 1.0 if (t * 2.0) % 1.0 < 0.5 else 0.06
    else:              # разряд: ровный тусклеющий свет, гашение задаётся lit/power
        k = 0.8
    return power * k * on


def fly_col(mood, c):
    return _MOOD_COL[int(round(mood))][c]


def fly_eye_light(mood, frame, power, lit):
    return sum(fly_glow(mood, i, frame, power, lit) for i in range(6)) / 6.0


def fly_prop(frame, speed, dead, idx):
    """Вращение пропеллера: драйвер frame*40 (градусов) × скорость; dead — индекс отказавшего."""
    if int(dead) == idx:
        return 0.0
    return math.radians(frame * 40.0) * speed


def register_drivers():
    ns = bpy.app.driver_namespace
    ns["fly_glow"] = fly_glow
    ns["fly_col"] = fly_col
    ns["fly_eye_light"] = fly_eye_light
    ns["fly_prop"] = fly_prop


def _fly_hull_profile():
    """(t от носа, r). Длина корпуса 0,85 м + купол ≈ 0,9 м; диаметр 0,35 м."""
    raw = [(0.035, 0.092), (0.022, 0.100), (0.020, 0.112), (0.030, 0.135), (0.055, 0.155),
           (0.095, 0.169), (0.15, 0.175), (0.30, 0.175), (0.43, 0.168), (0.56, 0.150),
           (0.67, 0.125), (0.75, 0.098), (0.81, 0.070), (0.84, 0.040), (0.85, 0.0)]
    return raw


FLY_FRONT = -0.40  # y носа корпуса (глаз выступает дальше, до ≈ −0.46)


def build_firefly(name="A-FLY", location=(0, 0, 0), rotation=(0, 0, 0), coll=None,
                  mood="calm", spot_power=1.0, lit=6.0, eye_power=8.0):
    """A-FLY. Корень — Empty `name` с custom properties:
       mood (0 calm,1 curious,2 alarm,3 dying), eye_power, lit (0..6), spot_power (0..1),
       arm_L / arm_R (0 сложен … 1 вытянут), prop_speed, prop_dead (−1 = все работают).
    Вперёд — −Y."""
    register_drivers()
    mats = M.fly_set()
    draw_path = ROOT / "assets" / "textures" / "drawing.png"
    if not draw_path.exists():
        bpy.data.materials.remove(mats["draw"])
        mats["draw"] = M.image_mat("MAT_FLY_DRAW", ROOT / "assets" / "textures" / "drawing_placeholder.png")
    C = coll or collection(name)
    root = empty(name, C, loc=location, rot=rotation, size=0.5, kind="ARROWS")
    prop_ui(root, "mood", MOOD[mood] if isinstance(mood, str) else mood, 0, 3,
            "0 calm · 1 curious · 2 alarm · 3 dying")
    prop_ui(root, "eye_power", float(eye_power), 0.0, 50.0, "сила эмиссии глаза (спокойствие = 8)")
    prop_ui(root, "lit", float(lit), 0.0, 6.0, "сколько сегментов горит")
    prop_ui(root, "spot_power", float(spot_power), 0.0, 1.0, "прожекторы, доля от 400 Вт")
    prop_ui(root, "arm_L", 0.0, 0.0, 1.0, "левый манипулятор: 0 сложен, 1 вытянут")
    prop_ui(root, "arm_R", 0.0, 0.0, 1.0, "правый манипулятор")
    prop_ui(root, "prop_speed", 1.0, 0.0, 5.0, "множитель скорости пропеллеров")
    prop_ui(root, "prop_dead", -1, -1, 3, "индекс отказавшего движителя")

    P = lambda n: f"{name}_{n}"

    # --- корпус ---
    prof = [(FLY_FRONT + t, r) for t, r in _fly_hull_profile()]
    hull = _obj(P("hull"), lathe(P("hull"), prof, 64), C, root, mat=mats["hull"])
    subsurf(hull, 1, 2)
    # тёмный ободок вокруг глаза
    bez = _obj(P("bezel"), lathe(P("bezel"), [(FLY_FRONT + 0.03, 0.088), (FLY_FRONT + 0.012, 0.090),
                                               (FLY_FRONT + 0.008, 0.100), (FLY_FRONT + 0.022, 0.108)], 64),
               C, root, mat=mats["dark"])
    subsurf(bez, 1)
    # задний колпачок
    uv_sphere(P("tail"), 0.035, C, root, loc=(0, FLY_FRONT + 0.84, 0), mat=mats["dark"])

    # --- глаз ---
    eye = empty(P("eye"), C, root, loc=(0, FLY_FRONT + 0.03, 0), size=0.05)
    back = _obj(P("eye_back"), lathe(P("eye_back"), [(0.0, 0.0), (0.0, 0.092), (0.01, 0.092)], 48),
                C, eye, mat=mats["dark"])
    lens = _obj(P("lens"), tube_y(P("lens"), 0.032, 0.045, 32, y0=-0.045), C, eye, mat=mats["lens"])
    # передняя линза: тёмное стекло + тонкое синее кольцо-блик
    _obj(P("lens_front"), lathe(P("lens_front"), [(-0.0458, 0.0), (-0.0462, 0.012), (-0.0458, 0.0205)], 32),
         C, eye, mat=mats["lens"])
    glint = _obj(P("lens_glint"), lathe(P("lens_glint"), [(-0.0456, 0.0205), (-0.0458, 0.0235), (-0.0454, 0.026)], 32),
                 C, eye, mat=mats["lens_glint"])
    segs = []
    for i in range(6):
        a0 = math.radians(i * 60 + 5)
        a1 = math.radians(i * 60 + 55)
        s = _obj(P(f"seg{i}"), ring_arc(P(f"seg{i}"), 0.047, 0.068, a0, a1, 0.008), C, eye,
                 loc=(0, -0.012, 0), mat=mats["eye"])
        s["glow"] = 0.0
        s["eye_col"] = [1.0, 0.5, 0.1]
        V = {"mood": (root, '["mood"]'), "power": (root, '["eye_power"]'), "lit": (root, '["lit"]')}
        drive(s, '["glow"]', f"fly_glow(mood, {i}, frame, power, lit)", V)
        for c in range(3):
            drive(s, '["eye_col"]', f"fly_col(mood, {c})", {"mood": (root, '["mood"]')}, index=c)
        segs.append(s)
    dome = uv_sphere(P("dome"), 0.09, C, eye, mat=mats["glass"], segs=48, rings=24, half="-Y")
    # свет глаза (подсветка купола/окружения), сила и цвет — драйверами
    eld = bpy.data.lights.new(P("eye_light"), "POINT")
    eld.shadow_soft_size = 0.04
    eld.use_shadow = False
    el = bpy.data.objects.new(f"LGT_{name}_eye", eld)
    C.objects.link(el)
    el.parent = eye
    el.location = (0, -0.20, 0)  # перед куполом, чтобы не пересвечивать объектив
    V = {"mood": (root, '["mood"]'), "power": (root, '["eye_power"]'), "lit": (root, '["lit"]')}
    drive(eld, "energy", "fly_eye_light(mood, frame, power, lit) * 0.35", V)
    for c in range(3):
        drive(eld, "color", f"fly_col(mood, {c})", {"mood": (root, '["mood"]')}, index=c)

    # --- прожекторы на «щеках» ---
    for side, sx in (("L", 1), ("R", -1)):
        hp = empty(P(f"lamp_{side}"), C, root, loc=(sx * 0.140, FLY_FRONT + 0.07, -0.035))
        house = _obj(P(f"lamp_{side}_house"), lathe(P(f"lamp_{side}_house"),
                     [(-0.03, 0.0), (-0.03, 0.026), (-0.028, 0.031), (0.0, 0.033), (0.06, 0.03), (0.07, 0.0)], 32),
                     C, hp, mat=mats["hull"])
        subsurf(house, 1)
        _obj(P(f"lamp_{side}_ring"), lathe(P(f"lamp_{side}_ring"),
             [(-0.029, 0.023), (-0.032, 0.025), (-0.032, 0.0305), (-0.028, 0.0325)], 32), C, hp, mat=mats["dark"])
        lensd = _obj(P(f"lamp_{side}_lens"), lathe(P(f"lamp_{side}_lens"), [(-0.0305, 0.0), (-0.0305, 0.024)], 32),
                     C, hp, mat=mats["lamp"])
        lensd["lamp"] = 0.0
        drive(lensd, '["lamp"]', "sp * 25.0", {"sp": (root, '["spot_power"]')})
        sld = bpy.data.lights.new(P(f"spot_{side}"), "SPOT")
        sld.spot_size = math.radians(35)
        sld.spot_blend = 0.25
        sld.shadow_soft_size = 0.02
        sld.color = M.hex_lin(M.FLY_SPOT)
        sl = bpy.data.objects.new(f"LGT_{name}_spot_{side}", sld)
        C.objects.link(sl)
        sl.parent = hp
        sl.location = (0, -0.035, 0)
        sl.rotation_euler = (math.radians(90), 0, 0)  # −Z лампы → −Y
        drive(sld, "energy", "sp * 400.0", {"sp": (root, '["spot_power"]')})

    # --- 4 кольцевых движителя сзади, X-схема ---
    ty = FLY_FRONT + 0.74
    for k in range(4):
        ang = math.radians(45 + 90 * k)
        cx, cz = 0.165 * math.cos(ang), 0.165 * math.sin(ang)
        th = empty(P(f"thr{k}"), C, root, loc=(cx, ty, cz))
        duct = _obj(P(f"thr{k}_duct"), lathe(P(f"thr{k}_duct"),
                    [(-0.035, 0.050), (-0.040, 0.056), (-0.032, 0.062), (0.03, 0.060), (0.04, 0.055),
                     (0.035, 0.050), (-0.035, 0.050)], 40), C, th, mat=mats["hull"])
        subsurf(duct, 1)
        # оранжевый кант на входе
        _obj(P(f"thr{k}_rim"), lathe(P(f"thr{k}_rim"), [(-0.041, 0.051), (-0.041, 0.057), (-0.036, 0.0615)], 40),
             C, th, mat=mats["orange"])
        # пилон к корпусу
        rr = 0.07
        rbox(P(f"thr{k}_pylon"), (0.018, 0.05, rr), C, th,
             loc=(-math.cos(ang) * 0.07, 0.0, -math.sin(ang) * 0.07),
             rot=(0, -(ang - math.pi / 2), 0), mat=mats["dark"], bevel=0.004)
        # статор-крестовина и пропеллер
        hub = uv_sphere(P(f"thr{k}_hub"), 0.016, C, th, loc=(0, 0.0, 0), mat=mats["dark"], segs=16, rings=8)
        prop = empty(P(f"thr{k}_prop"), C, th)
        for b in range(3):
            bl = rbox(P(f"thr{k}_blade{b}"), (0.010, 0.004, 0.040), C, prop,
                      loc=(0.026 * math.sin(b * 2.094), 0, 0.026 * math.cos(b * 2.094)),
                      mat=mats["metal"], bevel=0.0015)
            bl.rotation_mode = "ZYX"           # сначала шаг лопасти, потом положение по кругу
            bl.rotation_euler = (0.0, b * 2.094, math.radians(30))
        V = {"speed": (root, '["prop_speed"]'), "dead": (root, '["prop_dead"]')}
        drive(prop, "rotation_euler", f"fly_prop(frame, speed, dead, {k})", V, index=1)

    # --- два манипулятора на брюхе, 3 сегмента, иерархия через Parent ---
    # сложено: вдоль корпуса назад (+Y), вытянуто: вперёд-вниз.
    FOLD = (math.radians(4), 0.0, 0.0)
    EXT = (math.radians(-130), math.radians(-35), math.radians(-15))
    lens_ = (0.15, 0.13, 0.09)
    for side, sx in (("L", 1), ("R", -1)):
        sh = empty(P(f"arm_{side}"), C, root, loc=(sx * 0.055, FLY_FRONT + 0.20, -0.168))
        parent = sh
        for j, ln in enumerate(lens_):
            jt = empty(P(f"arm_{side}_j{j}"), C, parent, loc=(0, 0 if j == 0 else lens_[j - 1], 0), size=0.03)
            jt.rotation_mode = "XYZ"
            uv_sphere(P(f"arm_{side}_knuckle{j}"), 0.016, C, jt, mat=mats["dark"], segs=16, rings=8)
            rbox(P(f"arm_{side}_seg{j}"), (0.022, ln, 0.018), C, jt, loc=(0, ln / 2, 0),
                 mat=mats["metal"], bevel=0.006)
            drive(jt, "rotation_euler", f"{FOLD[j]} + ({EXT[j]} - {FOLD[j]}) * a",
                  {"a": (root, f'["arm_{side}"]')}, index=0)
            parent = jt
        tip = empty(P(f"arm_{side}_tip"), C, parent, loc=(0, lens_[-1] + 0.01, 0), size=0.02)
        _obj(P(f"arm_{side}_probe"), tube_y(P(f"arm_{side}_probe"), 0.008, 0.03, 16), C, tip, mat=mats["dark"])
        uv_sphere(P(f"arm_{side}_probe_tip"), 0.009, C, tip, loc=(0, 0.032, 0), mat=mats["orange"], segs=12, rings=6)

    # --- табличка 12×8 см на правом (+X) боку, A-DRAW под плёнкой ---
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=12, y_segments=8, size=0.5)
    for v in bm.verts:
        v.co = Vector((0.0, v.co.x * 0.12, v.co.y * 0.08))
    uv = bm.loops.layers.uv.new()
    for f in bm.faces:
        for l in f.loops:
            l[uv].uv = (l.vert.co.y / 0.12 + 0.5, l.vert.co.z / 0.08 + 0.5)
    pm = _finish(bm, P("plate"))
    plate = _obj(P("plate"), pm, C, root, loc=(0.18, FLY_FRONT + 0.36, 0.085), mat=mats["draw"])
    plate.rotation_euler = (0, 0, 0)
    sw = plate.modifiers.new("Shrinkwrap", "SHRINKWRAP")
    sw.target = hull
    sw.wrap_method = "NEAREST_SURFACEPOINT"
    sw.offset = 0.0025
    # рамка таблички
    frame_m = M.principled("MAT_FLY_PLATEFRAME", "#3A3C40", rough=0.35, metal=0.6)
    bm = bmesh.new()
    for y0, z0, w, h in ((0, 0.043, 0.128, 0.006), (0, -0.043, 0.128, 0.006),
                         (0.062, 0, 0.006, 0.08), (-0.062, 0, 0.006, 0.08)):
        r = bmesh.ops.create_grid(bm, x_segments=6, y_segments=2, size=0.5)
        for v in r["verts"]:
            v.co = Vector((0.0, y0 + v.co.x * w, z0 + v.co.y * h))
    fr = _obj(P("plate_frame"), _finish(bm, P("plate_frame")), C, root,
              loc=(0.18, FLY_FRONT + 0.36, 0.085), mat=frame_m)
    sw = fr.modifiers.new("Shrinkwrap", "SHRINKWRAP")
    sw.target = hull
    sw.wrap_method = "NEAREST_SURFACEPOINT"
    sw.offset = 0.0035
    sol = fr.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.002

    # --- спинной плавник акустического модема: стреловидный, белый, с оранжевым огоньком ---
    bm = bmesh.new()
    pts = [(0.0, 0.0), (0.14, 0.0), (0.13, 0.012), (0.07, 0.05), (0.045, 0.052)]  # (y, z) профиль
    for xs in (-0.006, 0.006):
        for y, z in pts:
            bm.verts.new((xs, y, z))
    bm.verts.ensure_lookup_table()
    n = len(pts)
    bm.faces.new([bm.verts[i] for i in range(n)])
    bm.faces.new([bm.verts[n + i] for i in reversed(range(n))])
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bm.verts[i], bm.verts[j], bm.verts[n + j], bm.verts[n + i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    fin = _obj(P("fin"), _finish(bm, P("fin"), smooth=False), C, root,
               loc=(0, FLY_FRONT + 0.40, 0.160), mat=mats["hull"])
    bv = fin.modifiers.new("Bevel", "BEVEL"); bv.width = 0.004; bv.segments = 3
    uv_sphere(P("beacon"), 0.008, C, root, loc=(0, FLY_FRONT + 0.455, 0.214), mat=mats["orange"], segs=12, rings=6)

    root["parts_eye"] = P("eye")
    return root


def fly_set_mood(root, mood, frame):
    """Ключ настроения (постоянная интерполяция)."""
    root["mood"] = MOOD[mood] if isinstance(mood, str) else mood
    root.keyframe_insert('["mood"]', frame=frame)
    for fc in root.animation_data.action.fcurves:
        if fc.data_path == '["mood"]':
            for kp in fc.keyframe_points:
                kp.interpolation = "CONSTANT"


def fly_idle(root, deg=2.0, scale=40.0, seed=0):
    """«Актёрское» покачивание: Noise на delta_rotation (2°, масштаб 40 кадров)."""
    for i in range(3):
        root.keyframe_insert("delta_rotation_euler", index=i, frame=1)
    for fc in root.animation_data.action.fcurves:
        if fc.data_path == "delta_rotation_euler":
            m = fc.modifiers.new("NOISE")
            m.strength = math.radians(deg) * 2
            m.scale = scale
            m.phase = 7.3 * (fc.array_index + 1) + seed
