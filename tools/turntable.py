"""Студийная проверка ассета: нейтральный фон, 4 ракурса + (для A-FLY) лист настроений глаза.

blender -b -P tools/turntable.py -- --asset A-FLY [--mode preview|final]
Вывод: render/turntable/<ASSET>/view1..4.png (+ mood_*.png), и сводный лист sheet.png (ffmpeg).
"""
import math
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bpy  # noqa: E402

from lib import builders as B, camera, materials as M, render, world  # noqa: E402

ROOT = render.ROOT


def asset_arg():
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return a[a.index("--asset") + 1] if "--asset" in a else "A-FLY"


def cyclorama(coll):
    """Пол + плавный изгиб в стену (профиль по YZ, выдавлен по X)."""
    prof = [(-8, 0)] + [(1.5 + 2.0 * math.sin(math.radians(a)), 2.0 - 2.0 * math.cos(math.radians(a)))
                        for a in range(0, 91, 10)] + [(3.5, 8)]
    import bmesh
    bm = bmesh.new()
    rows = []
    for x in (-8, 8):
        rows.append([bm.verts.new((x, y, z)) for y, z in prof])
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
    me = bpy.data.meshes.new("CYC")
    bm.to_mesh(me)
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new("CYC", me)
    coll.objects.link(o)
    o.data.materials.append(M.principled("MAT_CYC", "#5A5C60", rough=0.85))
    return o


def studio_lights():
    world.studio()
    import bpy as _b
    world.light("LGT_TT_key", "AREA", 220, (-2.2, -2.4, 2.6), target=(0, 0, 0.5), size=1.6,
                color=(1.0, 0.96, 0.9))
    world.light("LGT_TT_fill", "AREA", 70, (2.6, -1.6, 1.2), target=(0, 0, 0.5), size=2.5,
                color=(0.85, 0.92, 1.0))
    world.light("LGT_TT_rim", "AREA", 260, (0.8, 2.8, 2.2), target=(0, 0, 0.5), size=1.2)
    for l in _b.data.lights:
        if l.type == "AREA":
            l.shape = "DISK"


def orbit(cam, tgt, az_deg, el_deg, dist):
    az, el = math.radians(az_deg), math.radians(el_deg)
    # az = 0 → камера спереди (на −Y от объекта)
    cam.location = (tgt[0] + dist * math.cos(el) * math.sin(az),
                    tgt[1] - dist * math.cos(el) * math.cos(az),
                    tgt[2] + dist * math.sin(el))
    camera.look_at(cam, tgt)


def run_fly(S, outd):
    C = B.collection("ASSET")
    cyclorama(C)
    studio_lights()
    fly = B.build_firefly(location=(0, 0, 0.5))
    tgt = (0, 0, 0.5)
    cam = camera.add("CAM_TT", lens=50, location=(0, -3, 1))
    sc = bpy.context.scene
    sc.frame_set(1)
    views = [
        ("view1_front34", -35, 12, 2.2, 50, dict(mood=0, spot=1.0, arms=(0, 0))),
        ("view2_side_plate", 90, 5, 2.0, 50, dict(mood=1, spot=1.0, arms=(0, 0))),
        ("view3_rear34", 145, 18, 2.2, 50, dict(mood=0, spot=1.0, arms=(1, 1))),
        ("view4_low_front", -12, -8, 1.6, 50, dict(mood=0, spot=1.0, arms=(0, 1))),
    ]
    for nm, az, el, dist, lens, st in views:
        fly["mood"] = st["mood"]; fly["spot_power"] = st["spot"]
        fly["arm_L"], fly["arm_R"] = st["arms"]
        cam.data.lens = lens
        orbit(cam, tgt, az, el, dist)
        camera.dof(cam, distance=dist, fstop=8.0)
        sc.frame_set(13)  # кадр с пиком пульсации спокойствия
        render.render_still(outd / f"{nm}.png")
    # лист настроений: крупно глаз
    cam.data.lens = 85
    orbit(cam, (0, -0.42, 0.5), -20, 6, 0.75)
    camera.dof(cam, distance=0.75, fstop=2.8)
    fly["arm_L"] = fly["arm_R"] = 0.0
    for nm, mood, lit, frame in (("mood_calm", 0, 6, 13), ("mood_curious", 1, 6, 9),
                                 ("mood_alarm", 2, 6, 3), ("mood_dying", 3, 2.5, 7)):
        fly["mood"], fly["lit"] = mood, float(lit)
        fly["spot_power"] = 0.0
        sc.frame_set(frame)
        render.render_still(outd / f"{nm}.png")


def contact_sheet(outd, names, cols, out):
    files = [outd / f"{n}.png" for n in names if (outd / f"{n}.png").exists()]
    if not files:
        return
    inputs = sum((["-i", str(f)] for f in files), [])
    rows = math.ceil(len(files) / cols)
    layout = "|".join(f"{(i % cols) * 960}_{(i // cols) * 540}" for i in range(len(files)))
    fc = "".join(f"[{i}:v]scale=960:540[v{i}];" for i in range(len(files)))
    fc += "".join(f"[v{i}]" for i in range(len(files))) + f"xstack=inputs={len(files)}:layout={layout}:fill=black"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc,
                    "-frames:v", "1", str(out)], check=False)


def main():
    name = asset_arg()
    S = render.begin(f"tt_{name}", frames=48)
    outd = ROOT / "render" / "turntable" / name
    outd.mkdir(parents=True, exist_ok=True)
    if name == "A-FLY":
        run_fly(S, outd)
        contact_sheet(outd, ["view1_front34", "view2_side_plate", "view3_rear34", "view4_low_front"], 2,
                      outd / "sheet_views.png")
        contact_sheet(outd, ["mood_calm", "mood_curious", "mood_alarm", "mood_dying"], 2,
                      outd / "sheet_moods.png")
    else:
        raise SystemExit(f"turntable для {name} ещё не реализован")
    if S.args.save:
        bpy.ops.wm.save_as_mainfile(filepath=str(outd / f"{name}.blend"))


main()
